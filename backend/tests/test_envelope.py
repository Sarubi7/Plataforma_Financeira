from app.schemas.envelope import Confidence, DataEnvelope, SourceRef


def test_unavailable_factory_never_invents_value():
    src = SourceRef(name="CVM", key="cvm", official=True)
    env: DataEnvelope[float] = DataEnvelope.unavailable(src, note="Sem ITR publicado.")

    assert env.value is None
    assert env.confidence is Confidence.UNAVAILABLE
    assert env.as_of is None
    assert env.fetched_at is None
    assert "ITR" in env.note


def test_envelope_carries_provenance():
    src = SourceRef(name="Banco Central (SGS)", key="bacen_sgs", official=True)
    env = DataEnvelope[float](
        value=10.65, source=src, as_of=None, fetched_at=None,
        methodology_version=None,
    )
    assert env.value == 10.65
    assert env.source.official is True
    assert env.stale is False
