"""Mapeia o setor granular do Fundamentus (campo "Setor" de detalhes.php, ~43
valores da classificação B3) para a taxonomia de 20 setores da plataforma
(data/seeds/sectors.csv).

O subsetor do Fundamentus é preservado como está (texto livre).
"""

from __future__ import annotations

import unicodedata


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return " ".join(s.lower().split())


# Fundamentus (normalizado) -> setor PIF
_MAP: dict[str, str] = {
    "agropecuaria": "Agronegócio",
    "agua e saneamento": "Saneamento",
    "alimentos processados": "Consumo não Cíclico",
    "automoveis e motocicletas": "Bens Industriais",
    "bebidas": "Consumo não Cíclico",
    "comercio": "Consumo Cíclico",
    "comercio e distribuicao": "Consumo não Cíclico",
    "computadores e equipamentos": "Tecnologia",
    "construcao civil": "Consumo Cíclico",
    "construcao e engenharia": "Bens Industriais",
    "diversos": "Diversificado",
    "embalagens": "Bens Industriais",
    "energia eletrica": "Energia Elétrica",
    "equipamentos": "Bens Industriais",
    "exploracao de imoveis": "Consumo Cíclico",
    "gas": "Petróleo e Gás",
    "holdings diversificadas": "Diversificado",
    "hoteis e restaurantes": "Consumo Cíclico",
    "intermediarios financeiros": "Bancos",
    "madeira e papel": "Papel e Celulose",
    "maquinas e equipamentos": "Bens Industriais",
    "materiais diversos": "Bens Industriais",
    "material de transporte": "Bens Industriais",
    "medicamentos e outros produtos": "Saúde",
    "midia": "Consumo Cíclico",
    "mineracao": "Mineração",
    "outros": "Diversificado",
    "outros titulos": "Diversificado",
    "petroleo, gas e biocombustiveis": "Petróleo e Gás",
    "previdencia e seguros": "Serviços Financeiros",
    "produtos de uso pessoal e de limpeza": "Consumo não Cíclico",
    "programas e servicos": "Tecnologia",
    "quimicos": "Química",
    "securitizadoras de recebiveis": "Serviços Financeiros",
    "serv.med.hospit. analises e diagnosticos": "Saúde",
    "servicos diversos": "Diversificado",
    "servicos financeiros diversos": "Serviços Financeiros",
    "siderurgia e metalurgia": "Siderurgia e Metalurgia",
    "tecidos, vestuario e calcados": "Consumo Cíclico",
    "telecomunicacoes": "Telecomunicações",
    "transporte": "Transporte e Logística",
    "utilidades domesticas": "Consumo Cíclico",
    "viagens e lazer": "Consumo Cíclico",
}


def map_fundamentus_sector(raw: str | None) -> str | None:
    """Setor granular do Fundamentus -> setor PIF. Retorna None se não reconhecer."""
    if not raw:
        return None
    return _MAP.get(_norm(raw))
