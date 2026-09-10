"""FundamentusProvider — indicadores fundamentalistas já calculados.

FONTE NÃO-OFICIAL (fundamentus.com.br). Sem SLA, sem API, termos indefinidos.
Uso: bootstrap do universo, cross-check contra o cálculo próprio da CVM e
fundamentos de FII. Os indicadores seguem a METODOLOGIA DA FONTE — a UI deixa
isso explícito até o cálculo interno (CVM) cobrir a empresa.

Percentuais são convertidos para fração (16,37% -> 0.1637) para bater com
docs/01-metodologia.md.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import datetime

from bs4 import BeautifulSoup

from app.models.base import utcnow
from app.providers._http import request
from app.providers.base import (
    DataNotFound,
    FundamentalDataProvider,
    FundamentalDetail,
    FundamentalSnapshot,
    ProviderError,
)

_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) PIF/0.1 (uso informacional)"
_RESULTADO = "https://www.fundamentus.com.br/resultado.php"
_FII_RESULTADO = "https://www.fundamentus.com.br/fii_resultado.php"
_DETALHES = "https://www.fundamentus.com.br/detalhes.php"
_CACHE_TTL = 6 * 3600  # 6h

# Cabeçalho da tabela resultado.php -> chave canônica. % vira fração.
_RESULTADO_COLS: list[tuple[str, str, bool]] = [
    ("papel", "ticker", False),
    ("cotacao", "price", False),
    ("pl", "pl", False),
    ("pvp", "pvp", False),
    ("psr", "psr", False),
    ("dividend_yield", "dividend_yield", True),
    ("p_ativo", "p_ativo", False),
    ("p_capgiro", "p_working_capital", False),
    ("p_ebit", "p_ebit", False),
    ("p_acl", "p_net_current_assets", False),
    ("ev_ebit", "ev_ebit", False),
    ("ev_ebitda", "ev_ebitda", False),
    ("mrg_bruta", "gross_margin", True),
    ("mrg_ebit", "ebit_margin", True),
    ("mrg_liq", "net_margin", True),
    ("liq_corr", "current_ratio", False),
    ("roic", "roic", True),
    ("roe", "roe", True),
    ("liq_2meses", "liquidity_2m", False),
    ("patrim_liq", "equity", False),
    ("div_liq_patrim", "net_debt_equity", False),
    ("cresc_rec_5a", "revenue_cagr_5y", True),
]


@dataclass(slots=True)
class _Cache:
    fetched_at: float
    rows: dict[str, dict[str, float | None]]


def _num(text: str) -> float | None:
    """'1.234,56' -> 1234.56 ; '16,37%' -> 16.37 ; '' -> None."""
    t = text.strip().replace("%", "").replace(".", "").replace(",", ".").strip()
    if not t or t in ("-", "N/A"):
        return None
    try:
        return float(t)
    except ValueError:
        return None


class FundamentusProvider(FundamentalDataProvider):
    key = "fundamentus"
    name = "Fundamentus"
    official = False
    provides_computed_indicators = True

    def __init__(self) -> None:
        self._cache: _Cache | None = None

    # -- resultado.php (todas as ações) --------------------------------
    def _fetch_resultado(self, force: bool = False) -> dict[str, dict[str, float | None]]:
        if not force and self._cache and time.time() - self._cache.fetched_at < _CACHE_TTL:
            return self._cache.rows
        html = request("GET", _RESULTADO, headers={"User-Agent": _UA}).text
        rows = self._parse_resultado(html)
        self._cache = _Cache(fetched_at=time.time(), rows=rows)
        return rows

    def _parse_resultado(self, html: str) -> dict[str, dict[str, float | None]]:
        soup = BeautifulSoup(html, "lxml")
        table = soup.find("table")
        if table is None:
            raise DataNotFound("Fundamentus: tabela de resultados não encontrada.")
        out: dict[str, dict[str, float | None]] = {}
        for tr in table.find_all("tr")[1:]:
            cells = [td.get_text(strip=True) for td in tr.find_all("td")]
            if len(cells) < len(_RESULTADO_COLS):
                continue
            ticker = cells[0].upper()
            rec: dict[str, float | None] = {}
            for (_, key, is_pct), raw in zip(_RESULTADO_COLS[1:], cells[1:], strict=False):
                v = _num(raw)
                rec[key] = (v / 100.0) if (is_pct and v is not None) else v
            out[ticker] = rec
        if not out:
            raise DataNotFound("Fundamentus: nenhuma linha parseada.")
        return out

    # -- interface -----------------------------------------------------
    def health_check(self) -> bool:
        try:
            return len(self._fetch_resultado(force=True)) > 100
        except ProviderError:
            return False

    def list_available(self) -> set[str]:
        return set(self._fetch_resultado())

    def get_fundamental_snapshot(self, symbol: str) -> FundamentalSnapshot:
        rows = self._fetch_resultado()
        rec = rows.get(symbol.upper())
        if rec is None:
            raise DataNotFound(f"Fundamentus não lista {symbol!r}.")
        return FundamentalSnapshot(
            symbol=symbol.upper(),
            ref_date=None,  # Fundamentus não expõe a data-base na tabela
            indicators=rec,
            source_key=self.key,
            fetched_at=utcnow(),
        )

    # -- detalhes.php (ficha completa de uma empresa) ------------------
    _RENAME_RE = re.compile(r"c[oó]digo desse papel mudou para\s+([A-Z0-9]{4,6})", re.I)

    def get_detail(self, symbol: str, _redirects: int = 1) -> FundamentalDetail:
        symbol = symbol.upper()
        html = request(
            "GET", _DETALHES, params={"papel": symbol}, headers={"User-Agent": _UA}
        ).text
        soup = BeautifulSoup(html, "lxml")

        pairs: list[tuple[str, str]] = []
        for lab in soup.find_all("td", class_="label"):
            data = lab.find_next_sibling("td", class_="data")
            if data is None:
                continue
            key = lab.get_text(" ", strip=True).lstrip("?").strip()
            pairs.append((key, data.get_text(" ", strip=True)))

        if not pairs:
            m = self._RENAME_RE.search(soup.get_text(" ", strip=True))
            if m and _redirects > 0 and m.group(1).upper() != symbol:
                return self.get_detail(m.group(1), _redirects - 1)
            raise DataNotFound(f"Fundamentus: detalhes de {symbol!r} sem dados.")

        # rótulos duplicados: 1ª ocorrência = 12 meses, 2ª = trimestre
        seen: dict[str, int] = {}
        by_key: dict[str, list[str]] = {}
        for k, v in pairs:
            by_key.setdefault(k, []).append(v)
            seen[k] = seen.get(k, 0) + 1

        def one(label: str, idx: int = 0) -> str | None:
            vals = by_key.get(label)
            return vals[idx] if vals and idx < len(vals) else None

        def num(label: str, idx: int = 0) -> float | None:
            return _num(one(label, idx) or "")

        def frac(label: str, idx: int = 0) -> float | None:
            v = _num(one(label, idx) or "")
            return v / 100.0 if v is not None else None

        ref_raw = one("Últ balanço processado") or one("Data últ cot")
        ref_date = None
        if ref_raw:
            try:
                ref_date = datetime.strptime(ref_raw.strip(), "%d/%m/%Y").date()
            except ValueError:
                ref_date = None

        indicators = {
            "pl": num("P/L"),
            "lpa": num("LPA"),
            "pvp": num("P/VP"),
            "vpa": num("VPA"),
            "p_ebit": num("P/EBIT"),
            "psr": num("PSR"),
            "ev_ebitda": num("EV / EBITDA"),
            "ev_ebit": num("EV / EBIT"),
            "gross_margin": frac("Marg. Bruta"),
            "ebit_margin": frac("Marg. EBIT"),
            "net_margin": frac("Marg. Líquida"),
            "roic": frac("ROIC"),
            "roe": frac("ROE"),
            "dividend_yield": frac("Div. Yield"),
            "current_ratio": num("Liquidez Corr"),
            "net_debt_equity": num("Dív Líq / Patrim"),
            "revenue_cagr_5y": frac("Cres. Rec (5a)"),
            "asset_turnover": num("Giro Ativos"),
        }

        return FundamentalDetail(
            symbol=symbol,
            source_key=self.key,
            fetched_at=utcnow(),
            ref_date=ref_date,
            company_name=one("Empresa"),
            sector=one("Setor"),
            subsector=one("Subsetor"),
            market_cap=num("Valor de mercado"),
            enterprise_value=num("Valor da firma"),
            shares_outstanding=num("Nro. Ações"),
            indicators={k: v for k, v in indicators.items() if v is not None},
            revenue_ttm=num("Receita Líquida", 0),
            revenue_q=num("Receita Líquida", 1),
            ebit_ttm=num("EBIT", 0),
            ebit_q=num("EBIT", 1),
            net_income_ttm=num("Lucro Líquido", 0),
            net_income_q=num("Lucro Líquido", 1),
            total_assets=num("Ativo"),
            equity=num("Patrim. Líq"),
            gross_debt=num("Dív. Bruta"),
            cash=num("Disponibilidades"),
            net_debt=num("Dív. Líquida"),
        )

    # -- fii_resultado.php (universo de FIIs) ------------------------------
    # Colunas: Papel, Segmento, Cotação, FFO Yield, Dividend Yield, P/VP,
    #          Valor de Mercado, Liquidez, Qtd imóveis, Preço m2, Aluguel m2,
    #          Cap Rate, Vacância Média, Endereço
    def _parse_fii_table(self) -> list[list[str]]:
        html = request("GET", _FII_RESULTADO, headers={"User-Agent": _UA}).text
        soup = BeautifulSoup(html, "lxml")
        table = soup.find("table")
        if table is None:
            raise DataNotFound("Fundamentus: tabela de FIIs não encontrada.")
        rows = [
            [td.get_text(strip=True) for td in tr.find_all("td")]
            for tr in table.find_all("tr")[1:]
        ]
        rows = [r for r in rows if len(r) >= 8]
        if not rows:
            raise DataNotFound("Fundamentus: nenhum FII parseado.")
        return rows

    def list_fiis(self) -> list[tuple[str, str | None, float]]:
        """(ticker, segmento, liquidez_diaria_R$) de todos os FIIs listados."""
        return [(r[0].upper(), r[1] or None, _num(r[7]) or 0.0) for r in self._parse_fii_table()]

    def get_fii_snapshots(self) -> dict[str, dict[str, float | None]]:
        """ticker -> indicadores do FII (dividend_yield, pvp, price, ffo_yield, cap_rate...)."""
        out: dict[str, dict[str, float | None]] = {}
        for r in self._parse_fii_table():
            fy = _num(r[3])
            dy = _num(r[4])
            cap = _num(r[11]) if len(r) > 11 else None
            vac = _num(r[12]) if len(r) > 12 else None
            out[r[0].upper()] = {
                "price": _num(r[2]),
                "ffo_yield": fy / 100.0 if fy is not None else None,
                "dividend_yield": dy / 100.0 if dy is not None else None,
                "pvp": _num(r[5]),
                "market_cap": _num(r[6]),
                "cap_rate": cap / 100.0 if cap is not None else None,
                "vacancy": vac / 100.0 if vac is not None else None,
            }
        return out

    def get_all_snapshots(self, force: bool = False) -> dict[str, FundamentalSnapshot]:
        fetched = utcnow()
        return {
            ticker: FundamentalSnapshot(
                symbol=ticker,
                ref_date=None,
                indicators=rec,
                source_key=self.key,
                fetched_at=fetched,
            )
            for ticker, rec in self._fetch_resultado(force=force).items()
        }
