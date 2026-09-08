"""Market Pulse — leitura resumida do mercado a partir de regras transparentes.

Princípio (docs/00-visao-geral.md §36): DADOS e LEITURA são retornados
SEPARADAMENTE. A leitura é gerada por regras determinísticas e explícitas; se
nenhuma regra tem base suficiente, não há leitura (só os dados). Nunca "prevê".
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.config import METHODOLOGY_VERSION

# Limiares (documentados em docs/01-metodologia.md quando estabilizarem).
_EQUITY_MOVE = 0.5  # % — acima disso o dia é "positivo"/"negativo"
_FX_MOVE = 0.5  # %
_VIX_HIGH = 20.0
_VIX_LOW = 15.0


@dataclass(slots=True)
class PulseDatum:
    label: str
    value: str
    basis: str  # de onde saiu (indicador + variação)


@dataclass(slots=True)
class MarketPulse:
    data: list[PulseDatum] = field(default_factory=list)
    reading: str | None = None
    methodology_version: str = METHODOLOGY_VERSION
    rules_applied: list[str] = field(default_factory=list)


def _fmt_pct(v: float) -> str:
    return f"{v:+.2f}%"


def compute_market_pulse(
    *,
    ibov_change_pct: float | None,
    usdbrl_change_pct: float | None,
    vix_level: float | None,
) -> MarketPulse:
    pulse = MarketPulse()
    reading_parts: list[str] = []

    # --- Renda variável -------------------------------------------------
    if ibov_change_pct is not None:
        if ibov_change_pct >= _EQUITY_MOVE:
            rv = "positiva"
        elif ibov_change_pct <= -_EQUITY_MOVE:
            rv = "negativa"
        else:
            rv = "estável"
        pulse.data.append(
            PulseDatum("Renda variável", rv.capitalize(), f"Ibovespa {_fmt_pct(ibov_change_pct)}")
        )
        pulse.rules_applied.append(f"ibov_move>=|{_EQUITY_MOVE}%|")
        reading_parts.append(
            {
                "positiva": "sessão positiva para a renda variável",
                "negativa": "sessão negativa para a renda variável",
                "estável": "renda variável praticamente estável",
            }[rv]
        )

    # --- Câmbio -------------------------------------------------------
    if usdbrl_change_pct is not None:
        if usdbrl_change_pct >= _FX_MOVE:
            fx = "em alta"
        elif usdbrl_change_pct <= -_FX_MOVE:
            fx = "em queda"
        else:
            fx = "estável"
        pulse.data.append(
            PulseDatum(
                "Dólar (USD/BRL)",
                fx.capitalize(),
                f"Variação {_fmt_pct(usdbrl_change_pct)}",
            )
        )
        pulse.rules_applied.append(f"usdbrl_move>=|{_FX_MOVE}%|")
        if fx != "estável":
            reading_parts.append(f"dólar {fx}")

    # --- Volatilidade (VIX) ----------------------------------------
    if vix_level is not None:
        if vix_level >= _VIX_HIGH:
            vol = "elevada"
        elif vix_level <= _VIX_LOW:
            vol = "baixa"
        else:
            vol = "moderada"
        pulse.data.append(
            PulseDatum("Volatilidade (VIX)", vol.capitalize(), f"VIX em {vix_level:.1f}")
        )
        pulse.rules_applied.append(f"vix_bands({_VIX_LOW},{_VIX_HIGH})")
        reading_parts.append(f"volatilidade {vol} no exterior")

    # Só há leitura se ao menos a renda variável teve base.
    if ibov_change_pct is not None and reading_parts:
        pulse.reading = "; ".join(reading_parts).capitalize() + "."

    return pulse
