from datetime import date

import httpx
import pytest
import respx

from app.providers.base import DataNotFound
from app.providers.ibge import IBGEProvider

URL_63 = "https://apisidra.ibge.gov.br/values/t/1737/n1/1/v/63/p/all"

_HEADER = {"V": "Valor", "D3C": "Mês (Código)", "D3N": "Mês"}


@respx.mock
def test_get_series_parses_sidra_periods_and_values():
    respx.get(URL_63).mock(
        return_value=httpx.Response(
            200,
            json=[
                _HEADER,
                {"V": "0.50", "D3C": "202605", "D3N": "maio 2026"},
                {"V": "...", "D3C": "202606", "D3N": "junho 2026"},  # NA -> ignorado
                {"V": "0.07", "D3C": "202607", "D3N": "julho 2026"},
            ],
        )
    )

    series = IBGEProvider().get_series("IPCA_MONTH")

    assert series.source_key == "ibge_sidra"
    assert series.category == "inflation"
    assert [(p.ref_date, p.value) for p in series.points] == [
        (date(2026, 5, 1), 0.50),
        (date(2026, 7, 1), 0.07),
    ]


@respx.mock
def test_get_series_respects_start_end():
    respx.get(URL_63).mock(
        return_value=httpx.Response(
            200,
            json=[
                _HEADER,
                {"V": "1.0", "D3C": "202601"},
                {"V": "2.0", "D3C": "202602"},
                {"V": "3.0", "D3C": "202603"},
            ],
        )
    )
    series = IBGEProvider().get_series(
        "IPCA_MONTH", start=date(2026, 2, 1), end=date(2026, 2, 28)
    )
    assert [p.value for p in series.points] == [2.0]


@respx.mock
def test_no_valid_points_raises():
    respx.get(URL_63).mock(return_value=httpx.Response(200, json=[_HEADER]))
    with pytest.raises(DataNotFound):
        IBGEProvider().get_series("IPCA_MONTH")


def test_unknown_series_raises():
    with pytest.raises(DataNotFound):
        IBGEProvider().get_series("PIB")
