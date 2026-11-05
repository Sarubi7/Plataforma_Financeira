"""Extrai carteiras recomendadas de corretoras/consultores a partir de matérias
públicas de agregadores (Mais Retorno, Suno Notícias etc.).

NÃO é uma fonte estruturada: é texto jornalístico. O parser é BEST-EFFORT —
procura nomes de casas conhecidas (`KNOWN_HOUSES`) parágrafo a parágrafo e, dentro
de cada parágrafo, tickers da B3 (regex `[A-Z]{4}\\d{1,2}`) validados contra o
nosso próprio universo de ativos. Nomes de empresa citados sem o ticker explícito
(comum no texto corrido) NÃO são capturados — ver docs/known-issues.md.

Por isso a importação NUNCA salva direto: sempre volta como pré-visualização
editável (`parse_article`) para o usuário confirmar/corrigir antes de persistir
(`app/services/external_portfolios.py`). Alinhado ao princípio "nunca inventar
dados" do projeto.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup

from app.providers._http import get_text

_TICKER_RE = re.compile(r"\b[A-Z]{4}\d{1,2}\b")

# Nome canônico -> variantes/apelidos como costumam aparecer no texto.
KNOWN_HOUSES: dict[str, list[str]] = {
    "XP Investimentos": ["XP Investimentos", "XP Inv.", " XP "],
    "BTG Pactual": ["BTG Pactual", "BTG"],
    "Itaú BBA": ["Itaú BBA", "Itau BBA"],
    "Itaú Corretora": ["Itaú Corretora", "Itaú Unibanco"],
    "Bradesco Corretora": ["Bradesco Corretora", "Bradesco BBI"],
    "Ágora Investimentos": ["Ágora Investimentos", "Agora Investimentos", "Ágora", "Agora"],
    "Santander": ["Santander"],
    "Safra": ["Safra"],
    "Genial Investimentos": ["Genial Investimentos", "Genial"],
    "Andbank": ["Andbank"],
    "Ativa Investimentos": ["Ativa Investimentos", "Ativa Inv.", "Ativa"],
    "Guide Investimentos": ["Guide Investimentos", "Guide"],
    "Warren Investimentos": ["Warren Investimentos", "Warren"],
    "Toro Investimentos": ["Toro Investimentos", "Toro"],
    "Órama Investimentos": ["Órama Investimentos", "Orama Investimentos", "Órama", "Orama"],
    "Mirae Asset": ["Mirae Asset", "Mirae"],
    "Nova Futura": ["Nova Futura"],
    "Rico": ["Rico Investimentos", "Rico"],
    "Clear": ["Clear Corretora", "Clear"],
    "Inter": ["Banco Inter", "Inter Invest"],
    "Empiricus / Dica de Hoje": ["Dica de Hoje", "Empiricus"],
    "BB Investimentos": ["BB Investimentos", "Banco do Brasil Investimentos"],
}


@dataclass(slots=True)
class ParsedHouse:
    house: str
    tickers: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ParsedArticle:
    title: str
    source_name: str
    houses: list[ParsedHouse]
    paragraphs_scanned: int


def _source_name(url: str) -> str:
    if "maisretorno.com" in url:
        return "Mais Retorno"
    if "suno.com.br" in url:
        return "Suno Notícias"
    if "moneytimes.com.br" in url:
        return "Money Times"
    if "acionista.com.br" in url:
        return "Acionista"
    return "Fonte externa"


def _paragraphs(html: str) -> tuple[str, list[str]]:
    soup = BeautifulSoup(html, "lxml")
    title = (soup.title.string or "").strip() if soup.title else ""
    article = soup.find("article") or soup.find("main") or soup.body
    if article is None:
        return title, []
    blocks = article.find_all(["p", "li", "td", "h2", "h3"])
    paragraphs = [b.get_text(" ", strip=True) for b in blocks]
    return title, [p for p in paragraphs if p]


def parse_article(url: str, known_tickers: set[str]) -> ParsedArticle:
    """Busca a página e extrai (casa -> tickers) parágrafo a parágrafo.

    Heurística: se exatamente UMA casa conhecida aparece num parágrafo, todo
    ticker válido (presente em ``known_tickers``) encontrado NESSE parágrafo é
    atribuído a ela. Parágrafos com zero ou mais de uma casa são ignorados (para
    não "advinhar" atribuição errada) — exceto o padrão de tabela "ticker ...
    Quem indicou? Casa A, Casa B", tratado à parte."""
    html = get_text(url)
    title, paragraphs = _paragraphs(html)

    by_house: dict[str, set[str]] = {}

    for p in paragraphs:
        tickers_here = [t for t in _TICKER_RE.findall(p) if t in known_tickers]
        houses_here = [
            canon for canon, aliases in KNOWN_HOUSES.items() if any(alias in p for alias in aliases)
        ]
        if not tickers_here:
            continue
        if len(houses_here) == 1:
            by_house.setdefault(houses_here[0], set()).update(tickers_here)
        elif len(houses_here) > 1:
            # padrão de tabela: "Empresa  Ticker  Setor  Quem indicou? Casa A, Casa B"
            # — todas as casas citadas no mesmo parágrafo recebem os tickers dele
            # (normalmente 1 só, vindo de uma linha de tabela).
            for h in houses_here:
                by_house.setdefault(h, set()).update(tickers_here)

    houses = [ParsedHouse(house=h, tickers=sorted(ts)) for h, ts in sorted(by_house.items())]
    return ParsedArticle(
        title=title,
        source_name=_source_name(url),
        houses=houses,
        paragraphs_scanned=len(paragraphs),
    )
