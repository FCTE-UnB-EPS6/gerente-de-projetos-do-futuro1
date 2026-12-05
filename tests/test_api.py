import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from gpf.api.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_assess_risk() -> None:
    payload = {"code": "R1", "description": "x", "probability": 4, "impact": 5, "owner": "ana"}
    response = client.post("/risks/assess", json=payload)
    assert response.status_code == 200
    assert response.json()["level"] == "critico"


def test_assess_risk_validates_scale() -> None:
    payload = {"code": "R1", "description": "x", "probability": 9, "impact": 5, "owner": "ana"}
    assert client.post("/risks/assess", json=payload).status_code == 422


@pytest.fixture
def high_risk() -> dict[str, str | int]:
    return {"code": "R1", "description": "atraso", "probability": 4, "impact": 4, "owner": "ana"}


@pytest.mark.parametrize("evidence", [{}, {"evidence_ref": "  "}, {"evidence_ref": None}])
def test_recommend_withholds_high_risk_without_evidence_reference(
    high_risk: dict[str, str | int], evidence: dict[str, str | None]
) -> None:
    result = client.post("/risks/recommend", json={**high_risk, **evidence})
    assert result.status_code == 200
    assert result.json() == {
        "risk_code": "R1",
        "score": 16,
        "level": "alto",
        "decision": "retida_para_revisao",
        "reason": "referencia_de_evidencia_ausente",
        "evidence_ref": None,
        "proposal": None,
    }


def test_recommend_returns_only_pending_proposal_when_reference_is_supplied(
    high_risk: dict[str, str | int],
) -> None:
    payload = {**high_risk, "response": "  ", "evidence_ref": "  ATA-042#p3  "}
    result = client.post("/risks/recommend", json=payload)
    assert result.status_code == 200
    decision = result.json()
    assert decision["decision"] == "proposta_pendente"
    assert decision["reason"] == "referencia_informada_requer_verificacao"
    assert decision["evidence_ref"] == "ATA-042#p3"
    assert decision["proposal"]["status"] == "pendente"
    assert "R1" in decision["proposal"]["summary"]


@pytest.mark.parametrize("changes", [{"impact": 1}, {"response": "mitigar"}])
def test_recommend_does_not_make_unnecessary_proposal(
    high_risk: dict[str, str | int], changes: dict[str, str | int]
) -> None:
    result = client.post("/risks/recommend", json={**high_risk, **changes})
    assert result.status_code == 200
    assert result.json()["decision"] == "sem_proposta"
    assert result.json()["proposal"] is None


def test_recommend_rejects_blank_risk_code(high_risk: dict[str, str | int]) -> None:
    assert client.post("/risks/recommend", json={**high_risk, "code": " "}).status_code == 422
