"""Política de entrega de propostas do monitor de riscos, sem efeitos no projeto."""

from dataclasses import dataclass
from enum import StrEnum

from gpf.agents.base import AgentProposal
from gpf.agents.risk_monitor import RiskMonitorAgent
from gpf.domain.risk import Risk


class DeliveryDecision(StrEnum):
    NO_PROPOSAL = "sem_proposta"
    WITHHOLD = "retida_para_revisao"
    PENDING = "proposta_pendente"


class DecisionReason(StrEnum):
    NO_ACTIONABLE_RISK = "risco_sem_proposta_de_resposta"
    MISSING_REFERENCE = "referencia_de_evidencia_ausente"
    REFERENCE_REQUIRES_CHECK = "referencia_informada_requer_verificacao"


@dataclass(frozen=True, slots=True)
class RiskRecommendation:
    decision: DeliveryDecision
    reason: DecisionReason
    evidence_ref: str | None
    proposal: AgentProposal | None = None


def recommend_risk_response(risk: Risk, evidence_ref: str | None) -> RiskRecommendation:
    reference = (evidence_ref or "").strip() or None
    candidate = RiskMonitorAgent().propose_risk_response(risk)
    if candidate is None:
        return RiskRecommendation(DeliveryDecision.NO_PROPOSAL, DecisionReason.NO_ACTIONABLE_RISK, reference)
    if reference is None:
        return RiskRecommendation(DeliveryDecision.WITHHOLD, DecisionReason.MISSING_REFERENCE, None)
    return RiskRecommendation(
        DeliveryDecision.PENDING, DecisionReason.REFERENCE_REQUIRES_CHECK, reference, candidate
    )
