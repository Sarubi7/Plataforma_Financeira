"""CVMProvider — dados oficiais das companhias abertas (dados.cvm.gov.br).

FONTE OFICIAL E GRATUITA. Downloads grandes (ZIP anual ~10-60MB) são cacheados em
disco (``data/raw/cvm/``). Cobre cadastro, DFP (anual) e ITR (trimestral).

Estrutura dos CSVs (delimitador ';', encoding latin-1):
  CD_CVM, DT_REFER, VERSAO, DENOM_CIA, GRUPO_DFP, ESCALA_MOEDA (MIL|UNIDADE),
  ORDEM_EXERC (ÚLTIMO|PENÚLTIMO), DT_INI_EXERC, DT_FIM_EXERC, CD_CONTA, DS_CONTA,
  VL_CONTA, ST_CONTA_FIXA
"""

from __future__ import annotations

import csv
import io
import re
import time
import unicodedata
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from app.providers._http import request
from app.providers.base import BaseProvider, DataNotFound, ProviderError

_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) PIF/0.1 (uso informacional)"
_BASE = "https://dados.cvm.gov.br/dados/CIA_ABERTA"
_CACHE_DIR = Path(__file__).resolve().parents[3] / "data" / "raw" / "cvm"
_CADASTRO_TTL = 7 * 24 * 3600  # cadastro: 1 semana
_DOC_TTL = 24 * 3600  # DFP/ITR do ano corrente: 1 dia


_STOPWORDS = re.compile(
    r"\b(S\.?A\.?|SA|LTDA|HOLDING|PARTICIPACOES|PART|CIA|COMPANHIA|"
    r"DO BRASIL|BRASIL|GRUPO|ON|PN|NM|N1|N2)\b"
)


def _norm(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().upper()
    s = _STOPWORDS.sub(" ", s)
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


@dataclass(frozen=True, slots=True)
class CVMCompany:
    cvm_code: int
    cnpj: str
    corporate_name: str
    trade_name: str
    sector: str
    situation: str


@dataclass(frozen=True, slots=True)
class CVMLine:
    cd_conta: str
    ds_conta: str
    value: float  # já em moeda cheia
    period_start: date | None
    period_end: date
    order: str  # "CURRENT" | "PREVIOUS"


@dataclass(slots=True)
class CVMStatements:
    cvm_code: int
    doc_type: str  # "DFP" | "ITR"
    dt_refer: date
    version: int
    consolidated: bool
    lines: dict[str, list[CVMLine]] = field(default_factory=dict)  # grupo -> linhas


class CVMProvider(BaseProvider):
    key = "cvm"
    name = "CVM — Comissão de Valores Mobiliários"
    official = True
    category = "fundamental"

    def __init__(self) -> None:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        self._registry: list[CVMCompany] | None = None

    # -- download com cache em disco --------------------------------
    def _cached_download(self, url: str, filename: str, ttl: float) -> bytes:
        path = _CACHE_DIR / filename
        if path.exists() and (time.time() - path.stat().st_mtime) < ttl:
            return path.read_bytes()
        resp = request("GET", url, headers={"User-Agent": _UA})
        if resp.status_code >= 400:
            raise DataNotFound(f"CVM {url} -> HTTP {resp.status_code}")
        path.write_bytes(resp.content)
        return resp.content

    def health_check(self) -> bool:
        try:
            return len(self.get_company_registry()) > 100
        except ProviderError:
            return False

    # -- cadastro -----------------------------------------------------
    def get_company_registry(self) -> list[CVMCompany]:
        if self._registry is not None:
            return self._registry
        raw = self._cached_download(
            f"{_BASE}/CAD/DADOS/cad_cia_aberta.csv", "cad_cia_aberta.csv", _CADASTRO_TTL
        )
        rows = csv.DictReader(io.StringIO(raw.decode("latin-1")), delimiter=";")
        out: list[CVMCompany] = []
        for r in rows:
            try:
                code = int(r["CD_CVM"])
            except (KeyError, ValueError):
                continue
            out.append(
                CVMCompany(
                    cvm_code=code,
                    cnpj=(r.get("CNPJ_CIA") or "").strip(),
                    corporate_name=(r.get("DENOM_SOCIAL") or "").strip(),
                    trade_name=(r.get("DENOM_COMERC") or "").strip(),
                    sector=(r.get("SETOR_ATIV") or "").strip(),
                    situation=(r.get("SIT") or "").strip(),
                )
            )
        self._registry = out
        return out

    def resolve_cvm_code(self, name: str, cnpj: str | None = None) -> int | None:
        reg = self.get_company_registry()
        if cnpj:
            digits = re.sub(r"\D", "", cnpj)
            for c in reg:
                if re.sub(r"\D", "", c.cnpj) == digits:
                    return c.cvm_code
        target = _norm(name)
        if not target:
            return None

        def dedup(items: list[CVMCompany]) -> list[CVMCompany]:
            return list({c.cvm_code: c for c in items}.values())

        exact = dedup(
            [
                c for c in reg
                if _norm(c.trade_name) == target or _norm(c.corporate_name) == target
            ]
        )
        active = [c for c in exact if c.situation.upper().startswith("ATIVO")]
        pool = active or exact
        if len(pool) == 1:
            return pool[0].cvm_code

        # prefixo, priorizando ativas
        prefixed = dedup(
            [
                c
                for c in reg
                if c.situation.upper().startswith("ATIVO")
                and (
                    _norm(c.trade_name).startswith(target)
                    or _norm(c.corporate_name).startswith(target)
                )
            ]
        )
        if len(prefixed) == 1:
            return prefixed[0].cvm_code
        return None

    # -- demonstrações ---------------------------------------------
    _GROUP_FILES = {
        "DRE": "DRE",
        "BPA": "BPA",
        "BPP": "BPP",
        "DFC_MI": "DFC_MI",
    }

    def get_statements(
        self, cvm_code: int, doc_type: str, year: int, *, prefer_consolidated: bool = True
    ) -> CVMStatements | None:
        doc_type = doc_type.upper()
        if doc_type not in ("DFP", "ITR"):
            raise DataNotFound(f"doc_type inválido: {doc_type!r}")
        ttl = _DOC_TTL if year >= date.today().year - 1 else _CADASTRO_TTL
        fname = f"{doc_type.lower()}_cia_aberta_{year}.zip"
        raw = self._cached_download(f"{_BASE}/DOC/{doc_type}/DADOS/{fname}", fname, ttl)
        try:
            zf = zipfile.ZipFile(io.BytesIO(raw))
        except zipfile.BadZipFile as exc:
            raise DataNotFound(f"CVM {fname}: zip inválido") from exc

        scales = ("con", "ind") if prefer_consolidated else ("ind", "con")
        result: CVMStatements | None = None
        for scale in scales:
            groups: dict[str, list[CVMLine]] = {}
            found_any = False
            latest_version = 0
            dt_refer: date | None = None
            for group, prefix in self._GROUP_FILES.items():
                member = f"{doc_type.lower()}_cia_aberta_{prefix}_{scale}_{year}.csv"
                if member not in zf.namelist():
                    continue
                lines, ver, ref = self._parse_member(zf, member, cvm_code)
                if lines:
                    groups[group] = lines
                    found_any = True
                    latest_version = max(latest_version, ver)
                    dt_refer = ref or dt_refer
            if found_any:
                result = CVMStatements(
                    cvm_code=cvm_code,
                    doc_type=doc_type,
                    dt_refer=dt_refer or date(year, 12, 31),
                    version=latest_version,
                    consolidated=(scale == "con"),
                    lines=groups,
                )
                break
        return result

    @staticmethod
    def _parse_member(
        zf: zipfile.ZipFile, member: str, cvm_code: int
    ) -> tuple[list[CVMLine], int, date | None]:
        reader = csv.DictReader(
            io.TextIOWrapper(zf.open(member), encoding="latin-1"), delimiter=";"
        )
        rows = []
        for r in reader:
            try:
                if int(r["CD_CVM"]) == cvm_code:  # CSV traz zero-padded ("005410")
                    rows.append(r)
            except (KeyError, ValueError):
                continue
        if not rows:
            return [], 0, None

        # usa a maior VERSAO para o DT_REFER mais recente
        max_version = max(int(r.get("VERSAO") or 0) for r in rows)
        rows = [r for r in rows if int(r.get("VERSAO") or 0) == max_version]
        dt_refer = max(
            (_parse_date(r.get("DT_REFER")) for r in rows if r.get("DT_REFER")),
            default=None,
        )
        rows = [r for r in rows if _parse_date(r.get("DT_REFER")) == dt_refer]

        out: list[CVMLine] = []
        for r in rows:
            try:
                raw_v = float(str(r["VL_CONTA"]).replace(",", "."))
            except (KeyError, ValueError):
                continue
            mult = 1000.0 if (r.get("ESCALA_MOEDA") or "").upper().startswith("MIL") else 1.0
            ordem = (r.get("ORDEM_EXERC") or "").strip().upper()
            out.append(
                CVMLine(
                    cd_conta=(r.get("CD_CONTA") or "").strip(),
                    ds_conta=(r.get("DS_CONTA") or "").strip(),
                    value=raw_v * mult,
                    period_start=_parse_date(r.get("DT_INI_EXERC")),
                    period_end=_parse_date(r.get("DT_FIM_EXERC")) or (dt_refer or date(2000, 1, 1)),
                    order="PREVIOUS" if ordem.startswith("PEN") else "CURRENT",
                )
            )
        return out, max_version, dt_refer


def _parse_date(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return datetime.strptime(s.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None
