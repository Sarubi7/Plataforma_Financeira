from datetime import date

from app.engines.fundamental_data import (
    PeriodValues,
    _extract,
    compute_indicators,
)
from app.providers.cvm import CVMLine, CVMStatements


def _line(cd, ds, value, order="CURRENT"):
    return CVMLine(cd_conta=cd, ds_conta=ds, value=value, period_start=None,
                   period_end=date(2025, 12, 31), order=order)


def _wege_2025() -> CVMStatements:
    return CVMStatements(
        cvm_code=5410, doc_type="DFP", dt_refer=date(2025, 12, 31), version=1,
        consolidated=True,
        lines={
            "DRE": [
                _line("3.01", "Receita", 40_804_110_000),
                _line("3.02", "Custo", -27_122_477_000),
                _line("3.03", "Resultado Bruto", 13_681_633_000),
                _line("3.05", "Resultado Antes do Financeiro", 7_998_741_000),
                _line("3.06", "Resultado Financeiro", 148_936_000),
                _line("3.07", "LAIR", 8_147_677_000),
                _line("3.08", "IR/CS", -1_371_719_000),
                _line("3.11", "Lucro Líquido", 6_775_958_000),
                _line("3.01", "Receita", 37_986_941_000, order="PREVIOUS"),
            ],
            "BPA": [
                _line("1", "Ativo Total", 42_645_030_000),
                _line("1.01.01", "Caixa e Equivalentes", 6_296_498_000),
                _line("1.01.02", "Aplicações Financeiras", 983_367_000),
            ],
            "BPP": [
                _line("2.01.04", "Empréstimos (circ.)", 3_549_314_000),
                _line("2.02.01", "Empréstimos (não circ.)", 1_041_508_000),
                _line("2.03", "Patrimônio Líquido", 18_553_364_000),
            ],
            "DFC_MI": [
                _line("6.01.01.02", "Depreciação, Amortização e Exaustão", 1_001_296_000),
            ],
        },
    )


def test_extract_maps_canonical_lines_with_full_currency():
    v = _extract(_wege_2025())
    assert v["revenue"] == 40_804_110_000
    assert v["ebit"] == 7_998_741_000
    assert v["net_income"] == 6_775_958_000
    assert v["equity"] == 18_553_364_000
    assert v["gross_debt"] == 3_549_314_000 + 1_041_508_000
    assert v["d_a"] == 1_001_296_000
    assert v["ebitda"] == 7_998_741_000 + 1_001_296_000
    # net debt = dívida bruta - caixa - aplicações
    assert v["net_debt"] == v["gross_debt"] - 6_296_498_000 - 983_367_000


def test_compute_indicators_matches_manual_math():
    st = _wege_2025()
    v = _extract(st)
    prev = dict(v)
    prev["equity"] = 15_000_000_000
    prev["revenue"] = 37_986_941_000
    prev["net_income"] = 6_000_000_000
    periods = [
        PeriodValues(2024, date(2024, 12, 31), True, 1, prev),
        PeriodValues(2025, date(2025, 12, 31), True, 1, v),
    ]
    ind = compute_indicators(periods)

    equity_avg = (18_553_364_000 + 15_000_000_000) / 2
    assert ind["roe"] == 6_775_958_000 / equity_avg
    assert abs(ind["net_margin"] - 6_775_958_000 / 40_804_110_000) < 1e-9
    assert abs(ind["gross_margin"] - 13_681_633_000 / 40_804_110_000) < 1e-9
    # net cash -> DL/EBITDA negativo
    assert ind["net_debt_ebitda"] < 0
    # ROIC positivo e plausível
    assert 0.2 < ind["roic"] < 0.8
    assert ind["revenue_growth_yoy"] > 0


def test_bank_like_statement_is_skipped_by_missing_revenue():
    st = CVMStatements(
        cvm_code=1, doc_type="DFP", dt_refer=date(2025, 12, 31), version=1,
        consolidated=True,
        lines={"DRE": [_line("3.99", "Lucro por Ação", 1.0)]},
    )
    v = _extract(st)
    assert v["revenue"] is None and v["net_income"] is None
