"""Comparação lado a lado de carteiras do usuário: resultado, risco e composição.

Tudo reaproveita os engines existentes (`compute_summary`, `compute_performance`,
`compute_risk`) — nenhuma fórmula nova de risco. O que esta camada acrescenta é o
ALINHAMENTO para a comparação ser justa:

- séries de performance rebaseadas para 100 numa data inicial COMUM (a mais recente
  entre as datas de início de cada carteira) e restritas às datas que todas têm;
- métricas de risco calculadas sobre a mesma janela pedida, mas cada carteira usa o
  maior trecho em comum entre os seus próprios ativos — por isso `window_days` e
  `as_of` voltam por carteira, e `windows_differ` avisa quando não são iguais.

Desempenho é HIPOTÉTICO (mantém as posições atuais; ignora aportes/retiradas).
"""

from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy.orm import Session

from app.engines.portfolio import compute_performance, compute_summary
from app.engines.risk import TRADING_DAYS, compute_risk
from app.models import Portfolio

_MAX_PORTFOLIOS = 6
_MIN_CORR_POINTS = 20

# janela de risco (pregões) -> período da série de performance
_WINDOW_TO_PERIOD = {63: "3M", 126: "6M", 252: "1Y", 504: "2Y"}


def period_for_window(window: int) -> str:
    return _WINDOW_TO_PERIOD.get(window, "1Y")


def _rebase(points: list[dict], key: str, dates: list[str]) -> list[float | None]:
    by_date = {p["date"]: p.get(key) for p in points}
    base = by_date.get(dates[0])
    if not base:
        return [None] * len(dates)
    return [
        round(by_date[d] / base * 100, 2) if by_date.get(d) is not None else None
        for d in dates
    ]


def _ret(series: list[float | None]) -> float | None:
    vals = [v for v in series if v is not None]
    return round(vals[-1] / vals[0] * 100 - 100, 2) if len(vals) >= 2 and vals[0] else None


def compare_portfolios(db: Session, portfolios: list[Portfolio], window: int) -> dict:
    portfolios = portfolios[:_MAX_PORTFOLIOS]
    period = period_for_window(window)

    # ---- por carteira: resumo, risco, performance ---------------------------
    perfs: dict[int, dict] = {}
    summaries: dict[int, object] = {}
    items: list[dict] = []
    for p in portfolios:
        summary = compute_summary(db, p)
        summaries[p.id] = summary
        risk = compute_risk(db, p, window_days=window)
        perf = compute_performance(db, p, period)
        perfs[p.id] = perf

        conc = risk.concentration or {}
        div = risk.diversification or {}
        rscore = risk.risk_score or {}
        corr = risk.correlation or {}
        items.append(
            {
                "id": p.id,
                "name": p.name,
                "n_assets": summary.n_assets,
                "total_value": summary.total_value,
                "result_pct": summary.result_pct,
                "data_sufficient": risk.data_sufficient,
                "note": risk.note,
                "window_days": risk.window_days if risk.data_sufficient else None,
                "as_of": risk.as_of,
                "volatility_annual_pct": risk.volatility_annual_pct,
                "return_annual_pct": risk.return_annual_pct,
                "risk_free_annual_pct": risk.risk_free_annual_pct,
                "sharpe": risk.sharpe,
                "beta": risk.beta,
                "max_drawdown_pct": risk.max_drawdown_pct,
                "top3_concentration_pct": conc.get("top3"),
                "hhi": conc.get("hhi"),
                "n_sectors": len(conc.get("by_sector", [])) or None,
                "avg_correlation": corr.get("avg"),
                "diversification_score": div.get("score"),
                "risk_score": rscore.get("value"),
                "risk_band": rscore.get("band"),
                "period_return_pct": None,  # preenchido após o alinhamento
                "top_holdings": [
                    {"ticker": x.ticker, "weight_pct": round(x.weight, 1)}
                    for x in summary.positions[:5]
                    if x.weight
                ],
            }
        )

    # ---- séries alinhadas (data inicial comum, só datas que todas têm) -------
    usable = [p for p in portfolios if perfs[p.id].get("points")]
    series: list[dict] = []
    common_start: str | None = None
    benchmarks: dict = {"ibov_pct": None, "cdi_pct": None}
    correlation: dict = {"ids": [], "matrix": []}

    if usable:
        date_sets = [{pt["date"] for pt in perfs[p.id]["points"]} for p in usable]
        common = sorted(set.intersection(*date_sets))
        if len(common) >= 2:
            common_start = common[0]
            cols: dict[str, list[float | None]] = {}
            for p in usable:
                cols[f"p{p.id}"] = _rebase(perfs[p.id]["points"], "portfolio", common)
            ref_points = perfs[usable[0].id]["points"]
            cols["ibov"] = _rebase(ref_points, "ibov", common)
            cols["cdi"] = _rebase(ref_points, "cdi", common)

            for i, d in enumerate(common):
                row: dict = {"date": d}
                for k, v in cols.items():
                    if v[i] is not None:
                        row[k] = v[i]
                series.append(row)

            for it in items:
                key = f"p{it['id']}"
                if key in cols:
                    it["period_return_pct"] = _ret(cols[key])
            benchmarks = {"ibov_pct": _ret(cols["ibov"]), "cdi_pct": _ret(cols["cdi"])}

            # correlação entre os retornos diários das carteiras
            if len(usable) >= 2 and len(common) > _MIN_CORR_POINTS:
                df = pd.DataFrame({k: v for k, v in cols.items() if k.startswith("p")})
                rets = df.astype(float).pct_change().dropna()
                if len(rets) >= _MIN_CORR_POINTS:
                    c = rets.corr().to_numpy()
                    correlation = {
                        "ids": [p.id for p in usable],
                        "matrix": [[round(float(x), 2) for x in row] for row in c],
                    }

    # ---- sobreposição de composição: Σ min(w_a, w_b) -----------------------
    weights: dict[int, dict[str, float]] = {}
    for p in portfolios:
        weights[p.id] = {x.ticker: x.weight for x in summaries[p.id].positions if x.weight}
    ids = [p.id for p in portfolios]
    overlap = {
        "ids": ids,
        "matrix": [
            [
                round(
                    sum(min(wa, weights[b].get(t, 0.0)) for t, wa in weights[a].items()), 1
                )
                for b in ids
            ]
            for a in ids
        ],
    }

    windows = {it["window_days"] for it in items if it["window_days"] is not None}
    as_ofs: list[date] = [it["as_of"] for it in items if it["as_of"] is not None]
    return {
        "window": window,
        "period": period,
        "common_start": common_start,
        "as_of": max(as_ofs) if as_ofs else None,
        # diferença de poucos pregões é ruído; só avisa quando é material (> 5% da janela)
        "windows_differ": bool(windows) and (max(windows) - min(windows)) > max(5, 0.05 * window),
        "items": items,
        "benchmarks": benchmarks,
        "series": series,
        "correlation": correlation,
        "overlap": overlap,
        "trading_days_year": TRADING_DAYS,
        "methodology": (
            "Risco: volatilidade, Sharpe (vs CDI), beta (vs IBOV) e drawdown dos retornos "
            "diários da carteira com os PESOS ATUAIS. Desempenho: hipotético, mantém as "
            "posições atuais na janela, base 100 na data inicial comum; ignora aportes e "
            "retiradas, custos e impostos."
        ),
    }

