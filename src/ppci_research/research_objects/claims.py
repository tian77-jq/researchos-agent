"""An additional claim lifecycle wraps, rather than replaces, the legacy evidence gate."""

from uuid import uuid4

from ppci_research.evidence import Ledger, claim_gate
from ppci_research.research_objects.contracts import ClaimStage, ClaimTransition, ResearchClaim
from ppci_research.utils import canonical_hash

ORDER = list(ClaimStage)[:6]


class ClaimStateMachine:
    def __init__(self, path):
        self.events = Ledger(path, ClaimTransition, "event_id")

    def advance(self, claim, target, *, legacy=None, evidence=None, experiments=None, reason):
        claim = ResearchClaim.model_validate(claim)
        target = ClaimStage(target)
        prior = [e for e in self.events.read() if e.claim_id == claim.claim_id]
        if prior and any(e.statement_hash != canonical_hash(claim.statement) for e in prior):
            raise ValueError("Claim text changed; use a new claim ID")
        expected = prior[-1].target if prior else ClaimStage.PROPOSED
        if claim.stage != expected:
            raise ValueError("Claim snapshot/history mismatch")
        legal = (
            target in {ClaimStage.REFUTED, ClaimStage.INCONCLUSIVE} and claim.stage in ORDER[:-1]
        )
        legal = legal or (
            claim.stage in ORDER[:-1] and target == ORDER[ORDER.index(claim.stage) + 1]
        )
        if not legal:
            raise ValueError("Illegal claim transition")
        if target in ORDER[2:]:
            if (
                claim.scientific_status != "SCIENTIFIC_RESULT"
                or legacy is None
                or legacy.claim_type != "RESULT"
            ):
                raise ValueError("Synthetic or missing scientific support")
            if legacy.claim_id != claim.legacy_claim_id or set(legacy.evidence_ids) != set(
                claim.evidence_ids
            ):
                raise ValueError("Legacy claim mapping mismatch")
            if not claim_gate(legacy, evidence or {}, experiments or {}):
                raise ValueError("Legacy scientific evidence gate failed")
            if canonical_hash(legacy.claim_text) != canonical_hash(claim.statement):
                raise ValueError("Claim text differs from reviewed support")
        updated = claim.model_dump(mode="json")
        updated["stage"] = target
        if target == ClaimStage.PAPER_ELIGIBLE:
            updated["truth_type"] = "SCIENTIFIC_CLAIM"
        self.events.append(
            ClaimTransition(
                event_id="CLAIM-EVENT-" + str(uuid4()),
                claim_id=claim.claim_id,
                statement_hash=canonical_hash(claim.statement),
                source=claim.stage,
                target=target,
                evidence_ids=claim.evidence_ids,
                reason=reason,
            )
        )
        return ResearchClaim.model_validate(updated)

    def paper_eligible(self, claim, legacy, evidence, experiments):
        history = [e for e in self.events.read() if e.claim_id == claim.claim_id]
        return bool(
            claim.stage == ClaimStage.PAPER_ELIGIBLE
            and history
            and history[-1].target == claim.stage
            and all(e.statement_hash == canonical_hash(claim.statement) for e in history)
            and claim.scientific_status == "SCIENTIFIC_RESULT"
            and claim.legacy_claim_id == legacy.claim_id
            and claim.statement == legacy.claim_text
            and set(claim.evidence_ids) == set(legacy.evidence_ids)
            and claim_gate(legacy, evidence, experiments)
        )
