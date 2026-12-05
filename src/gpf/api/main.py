"""API HTTP do GPF."""

from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel, Field

from gpf import __version__
from gpf.agents.base import ProposalStatus
from gpf.agents.selective_risk import DecisionReason, DeliveryDecision, recommend_risk_response
from gpf.domain.risk import Risk

app = FastAPI(
    title="Gerente de Projetos do Futuro",
    version=__version__,
    description="Gerência de projetos AI-First — PMBOK 8, PRINCE2 7 e PM4R.",
)


class RiskIn(BaseModel):
    code: str = Field(min_length=1, pattern=r"\S")
    description: str
    probability: int = Field(ge=1, le=5)
    impact: int = Field(ge=1, le=5)
    owner: str
    response: str = ""


class RiskOut(RiskIn):
    score: int
    level: str


class RiskRecommendationIn(RiskIn):
    evidence_ref: str | None = Field(
        default=None, max_length=250, description="Identificador informado; a fonte não é consultada."
    )


class ProposalOut(BaseModel):
    agent: str
    summary: str
    rationale: str
    status: ProposalStatus


class RiskRecommendationOut(BaseModel):
    risk_code: str
    score: int
    level: str
    decision: DeliveryDecision
    reason: DecisionReason
    evidence_ref: str | None
    proposal: ProposalOut | None


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.post("/risks/assess", response_model=RiskOut)
def assess_risk(payload: RiskIn) -> RiskOut:
    risk = Risk(**payload.model_dump())
    return RiskOut(**payload.model_dump(), score=risk.score, level=risk.level.value)


@app.post("/risks/recommend", response_model=RiskRecommendationOut)
def recommend_risk(payload: RiskRecommendationIn) -> RiskRecommendationOut:
    """Avalia a entrega de uma proposta sem registrar aprovação nem alterar dados."""
    risk = Risk(**payload.model_dump(exclude={"evidence_ref"}))
    result = recommend_risk_response(risk, payload.evidence_ref)
    proposal = result.proposal
    return RiskRecommendationOut(
        risk_code=risk.code,
        score=risk.score,
        level=risk.level.value,
        decision=result.decision,
        reason=result.reason,
        evidence_ref=result.evidence_ref,
        proposal=(
            ProposalOut(
                agent=proposal.agent,
                summary=proposal.summary,
                rationale=proposal.rationale,
                status=proposal.status,
            )
            if proposal is not None
            else None
        ),
    )
