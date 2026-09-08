from datetime import date

import httpx
import pytest
import respx

from app.providers.bacen import BacenProvider
from app.providers.base import DataNotFound

SGS = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{sid}/dados"


@respx.mock
def test_get_series_parses_br_dates_and_decimal_comma():
    respx.get(SGS.format(sid=432)).mock(
        return_value=httpx.Response(
            200,
            json=[
                {"data": "01/07/2026", "valor": "10,50"},
                {"data": "02/07/2026", "valor": "10.50"},
                {"data": "03/07/2026", "valor": "10,65"},
            ],
        )
    )

    series = BacenProvider().get_series("SELIC_META", start=date(2026, 7, 1), end=date(2026, 7, 3))

    assert series.code == "SELIC_META"
    assert series.unit == "% a.a."
    assert [p.value for p in series.points] == [10.50, 10.50, 10.65]
    assert series.latest.ref_date == date(2026, 7, 3)
    assert series.source_key == "bacen_sgs"


@respx.mock
def test_get_series_dedupes_overlapping_windows():
    route = respx.get(SGS.format(sid=1)).mock(
        return_value=httpx.Response(200, json=[{"data": "10/01/2020", "valor": "4,10"}])
    )
    series = BacenProvider().get_series("USDBRL", start=date(2005, 1, 1), end=date(2026, 1, 1))
    # múltiplas janelas de 9 anos, mesma resposta -> um único ponto
    assert route.call_count >= 2
    assert len(series.points) == 1


@respx.mock
def test_unknown_series_raises():
    with pytest.raises(DataNotFound):
        BacenProvider().get_series("NAO_EXISTE")


@respx.mock
def test_health_check_true_when_sgs_responds():
    respx.get(SGS.format(sid=432) + "/ultimos/1").mock(
        return_value=httpx.Response(200, json=[{"data": "03/07/2026", "valor": "10,65"}])
    )
    assert BacenProvider().health_check() is True


@respx.mock
def test_health_check_false_on_server_error():
    respx.get(SGS.format(sid=432) + "/ultimos/1").mock(return_value=httpx.Response(503))
    assert BacenProvider().health_check() is False
