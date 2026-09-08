import httpx
import pytest
import respx

from app.providers.base import DataNotFound
from app.providers.fundamentus import FundamentusProvider

RESULTADO_URL = "https://www.fundamentus.com.br/resultado.php"
DETALHES_URL = "https://www.fundamentus.com.br/detalhes.php"

_RESULTADO_HTML = """
<table>
<tr><th>Papel</th><th>Cotação</th><th>P/L</th><th>P/VP</th><th>PSR</th><th>Div.Yield</th>
<th>P/Ativo</th><th>P/Cap.Giro</th><th>P/EBIT</th><th>P/Ativ Circ.Liq</th><th>EV/EBIT</th>
<th>EV/EBITDA</th><th>Mrg Bruta</th><th>Mrg Ebit</th><th>Mrg. Líq.</th><th>Liq. Corr.</th>
<th>ROIC</th><th>ROE</th><th>Liq.2meses</th><th>Patrim. Líq</th><th>Dív.Líq/ Patrim.</th>
<th>Cresc. Rec.5a</th></tr>
<tr>
<td><a href="detalhes.php?papel=PETR4">PETR4</a></td><td>38,00</td><td>4,55</td><td>1,20</td>
<td>0,900</td><td>7,74%</td><td>0,50</td><td>2,00</td><td>3,00</td><td>1,00</td><td>3,50</td>
<td>3,00</td><td>50,00%</td><td>30,00%</td><td>24,39%</td><td>1,10</td><td>19,69%</td>
<td>27,73%</td><td>500.000.000,00</td><td>480.950.000.000,00</td><td>0,65</td><td>5,00%</td>
</tr>
</table>
"""

_DETALHES_HTML = """
<table>
<tr><td class="label">Papel</td><td class="data">WEGE3</td>
    <td class="label">? Valor de mercado</td><td class="data">217.169.000.000</td></tr>
<tr><td class="label">Empresa</td><td class="data">WEG SA ON</td>
    <td class="label">? Nro. Ações</td><td class="data">4.197.320.000</td></tr>
<tr><td class="label">Setor</td><td class="data">Máquinas e Equipamentos</td>
    <td class="label">? Últ balanço processado</td><td class="data">30/06/2026</td></tr>
<tr><td class="label">? P/L</td><td class="data">34,72</td>
    <td class="label">? Marg. Líquida</td><td class="data">16,6%</td></tr>
<tr><td class="label">? ROE</td><td class="data">33,2%</td>
    <td class="label">? ROIC</td><td class="data">24,3%</td></tr>
<tr><td class="label">? Receita Líquida</td><td class="data">40.130.200.000</td>
    <td class="label">? Receita Líquida</td><td class="data">10.143.600.000</td></tr>
<tr><td class="label">? Lucro Líquido</td><td class="data">6.254.050.000</td>
    <td class="label">? Lucro Líquido</td><td class="data">1.558.630.000</td></tr>
<tr><td class="label">? Patrim. Líq</td><td class="data">18.861.400.000</td>
    <td class="label">? Dív. Bruta</td><td class="data">5.066.350.000</td></tr>
</table>
"""

_RENAME_HTML = "<html><body><p>O código desse papel mudou para EMBJ3 .</p></body></html>"


@respx.mock
def test_resultado_parses_and_converts_percent_to_fraction():
    respx.get(RESULTADO_URL).mock(return_value=httpx.Response(200, text=_RESULTADO_HTML))
    snap = FundamentusProvider().get_fundamental_snapshot("PETR4")

    i = snap.indicators
    assert i["pl"] == 4.55
    assert i["roe"] == pytest.approx(0.2773)
    assert i["roic"] == pytest.approx(0.1969)
    assert i["net_margin"] == pytest.approx(0.2439)
    assert i["dividend_yield"] == pytest.approx(0.0774)
    assert i["equity"] == 480_950_000_000.0
    assert snap.source_key == "fundamentus"


@respx.mock
def test_resultado_unknown_ticker_raises():
    respx.get(RESULTADO_URL).mock(return_value=httpx.Response(200, text=_RESULTADO_HTML))
    with pytest.raises(DataNotFound):
        FundamentusProvider().get_fundamental_snapshot("XXXX9")


@respx.mock
def test_detalhes_parses_financials_and_ttm_vs_quarter():
    respx.get(DETALHES_URL, params={"papel": "WEGE3"}).mock(
        return_value=httpx.Response(200, text=_DETALHES_HTML)
    )
    d = FundamentusProvider().get_detail("WEGE3")

    assert d.company_name == "WEG SA ON"
    assert d.sector == "Máquinas e Equipamentos"
    assert d.ref_date is not None and d.ref_date.isoformat() == "2026-06-30"
    assert d.shares_outstanding == 4_197_320_000.0
    assert d.market_cap == 217_169_000_000.0
    assert d.revenue_ttm == 40_130_200_000.0
    assert d.revenue_q == 10_143_600_000.0
    assert d.net_income_ttm == 6_254_050_000.0
    assert d.net_income_q == 1_558_630_000.0
    assert d.gross_debt == 5_066_350_000.0
    assert d.indicators["roe"] == pytest.approx(0.332)


@respx.mock
def test_detalhes_follows_ticker_rename():
    respx.get(DETALHES_URL, params={"papel": "EMBR3"}).mock(
        return_value=httpx.Response(200, text=_RENAME_HTML)
    )
    respx.get(DETALHES_URL, params={"papel": "EMBJ3"}).mock(
        return_value=httpx.Response(200, text=_DETALHES_HTML.replace("WEGE3", "EMBJ3"))
    )
    d = FundamentusProvider().get_detail("EMBR3")
    assert d.symbol == "EMBJ3"


@respx.mock
def test_health_check():
    big = _RESULTADO_HTML.replace(
        "</table>",
        "".join(
            f'<tr><td><a>T{n}</a></td>{"<td>1,0</td>" * 21}</tr>' for n in range(150)
        )
        + "</table>",
    )
    respx.get(RESULTADO_URL).mock(return_value=httpx.Response(200, text=big))
    assert FundamentusProvider().health_check() is True
