"""Research state progression is independent of task execution."""

from pathlib import Path
from uuid import uuid4

from ppci_research.evidence import Ledger, claim_gate
from ppci_research.novelty import novelty_gate
from ppci_research.schemas import ResearchEvent, ResearchState
from ppci_research.schemas import ResearchStage as S
from ppci_research.utils import LocalLock, canonical_hash, now, write_json

ORDER = list(S)[:-1]
EDGES = {(a, b) for a, b in zip(ORDER, ORDER[1:])}
EDGES -= {(S.INTERNAL_REVIEW, S.REVISION), (S.REVISION, S.SUBMISSION_READY)}
EDGES |= {
    (S.INTERNAL_REVIEW, S.REVISION),
    (S.INTERNAL_REVIEW, S.SUBMISSION_READY),
    (S.REVISION, S.INTERNAL_REVIEW),
    (S.NOVELTY_AUDIT, S.LITERATURE_MAPPING),
    (S.NOVELTY_AUDIT, S.REJECTED_DIRECTION),
}


def reproduction_gate(manifest):
    return (
        "PASS"
        if (
            manifest
            and manifest.baseline_reproduced
            and manifest.reviewed
            and manifest.scientific_status == "SCIENTIFIC_RESULT"
            and manifest.result.status == "COMPLETED"
        )
        else "STOP"
    )


class StateStore:
    def __init__(self, root):
        self.root = Path(root)
        self.path = self.root / "research_state/research_state.json"
        self.events = Ledger(
            self.root / "research_state/state_events.jsonl", ResearchEvent, "event_id"
        )

    def initialize(self, state):
        with LocalLock(self.path.with_suffix(".lock")):
            if self.path.exists() or self.events.read():
                raise ValueError("State already initialized")
            self._commit(None, state, "INITIALIZE")

    def _commit(self, before, after, action):
        event = ResearchEvent(
            event_id=str(uuid4()),
            actor="ResearchDirector",
            action=action,
            before_hash=canonical_hash(before.model_dump(mode="json")) if before else None,
            after=after,
        )
        self.events.append(event)
        write_json(self.path, after.model_dump(mode="json"))

    def load(self):
        state = ResearchState.model_validate_json(self.path.read_text(encoding="utf-8"))
        events = self.events.read()
        previous = None
        for event in events:
            if event.before_hash != previous:
                raise ValueError("State history discontinuity")
            previous = canonical_hash(event.after.model_dump(mode="json"))
        if not events or previous != canonical_hash(state.model_dump(mode="json")):
            raise ValueError("State snapshot does not match journal; recover explicitly")
        return state

    def recover_snapshot(self):
        """Explicit journal replay after interrupted snapshot write, preserving the journal."""
        with LocalLock(self.path.with_suffix(".lock")):
            events = self.events.read()
            previous = None
            for event in events:
                if event.before_hash != previous:
                    raise ValueError("State history discontinuity")
                previous = canonical_hash(event.after.model_dump(mode="json"))
            if not events:
                raise ValueError("No state history")
            write_json(self.path, events[-1].after.model_dump(mode="json"))

    def transition(
        self,
        target,
        *,
        audit=None,
        evidence=None,
        baseline=None,
        claims=None,
        experiments=None,
        review=None,
        phase1_authorized=False,
    ):
        target = S(target)
        with LocalLock(self.path.with_suffix(".lock")):
            before = self.load()
            if (before.state, target) not in EDGES:
                raise ValueError("Illegal research transition")
            if before.state == S.INFRASTRUCTURE and not phase1_authorized:
                raise ValueError("Phase 1 requires explicit authorization")
            if before.state == S.NOVELTY_AUDIT:
                decision = novelty_gate(audit, evidence or {}) if audit else "INSUFFICIENT_EVIDENCE"
                allowed = {
                    "PASS": S.HYPOTHESIS_FORMULATION,
                    "KILL": S.REJECTED_DIRECTION,
                    "REVISE": S.LITERATURE_MAPPING,
                    "INSUFFICIENT_EVIDENCE": S.LITERATURE_MAPPING,
                }
                if allowed[decision] != target:
                    raise ValueError("Novelty gate denied")
            if target in {S.METHOD_DEVELOPMENT, S.PILOT_EXPERIMENT, S.MAIN_EXPERIMENT}:
                if reproduction_gate(baseline) != "PASS":
                    raise ValueError("Reproduction gate STOP")
            if target in {S.PAPER_DRAFT, S.SUBMISSION_READY}:
                if not claims or not all(
                    claim_gate(c, evidence or {}, experiments or {}) for c in claims
                ):
                    raise ValueError("Claim gate denied")
            if before.state == S.INTERNAL_REVIEW:
                if not review:
                    raise ValueError("Reviewer output required")
                accepted = review.recommendation == "ACCEPT_INTERNAL" and not review.blocking_issues
                if (target == S.SUBMISSION_READY) != accepted:
                    raise ValueError("Reviewer gate denied")
            after = before.model_copy(deep=True)
            after.state = target
            after.last_updated = now()
            if before.state == S.INFRASTRUCTURE:
                after.phase = 1
            if before.state == S.NOVELTY_AUDIT:
                after.novelty_status = decision
            self._commit(before, after, "TRANSITION")
            return after

    def record_demo_event(self):
        with LocalLock(self.path.with_suffix(".lock")):
            state = self.load()
            self._commit(state, state, "DEMO / SYNTHETIC / NOT_A_RESEARCH_RESULT")
