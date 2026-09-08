from app.engines.market_pulse import compute_market_pulse


def test_positive_session_reading():
    p = compute_market_pulse(ibov_change_pct=1.2, usdbrl_change_pct=0.7, vix_level=22.0)
    labels = {d.label: d.value for d in p.data}
    assert labels["Renda variável"] == "Positiva"
    assert labels["Dólar (USD/BRL)"] == "Em alta"
    assert labels["Volatilidade (VIX)"] == "Elevada"
    assert p.reading is not None
    assert "positiva" in p.reading.lower()
    assert p.methodology_version


def test_no_reading_without_equity_base():
    p = compute_market_pulse(ibov_change_pct=None, usdbrl_change_pct=1.5, vix_level=30.0)
    assert p.reading is None  # dados existem, leitura não
    assert any(d.label == "Dólar (USD/BRL)" for d in p.data)


def test_flat_market_has_data_but_muted_reading():
    p = compute_market_pulse(ibov_change_pct=0.1, usdbrl_change_pct=0.1, vix_level=16.0)
    assert any(d.label == "Renda variável" and d.value == "Estável" for d in p.data)
    assert p.reading is not None
    assert "estável" in p.reading.lower()


def test_empty_inputs_produce_nothing():
    p = compute_market_pulse(ibov_change_pct=None, usdbrl_change_pct=None, vix_level=None)
    assert p.data == []
    assert p.reading is None
