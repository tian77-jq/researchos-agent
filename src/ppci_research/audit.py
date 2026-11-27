"""Structured operational audit without arbitrary text or environment contents."""

from typing import Literal

from ppci_research.evidence import Ledger
from ppci_research.schemas import Record
from ppci_research.utils import now


class AuditEvent(Record):
    event_id: str
    timestamp: str
    actor: Literal["CLI", "ResearchDirector"]
    action: Literal["DEMO", "VALIDATE", "BOOTSTRAP"]
    artifact: str
    result: Literal["DEMO_ONLY", "PASS", "FAIL"]
    status: Literal["OK", "FAILED"]


def log_event(root, identity, action, artifact, result, status="OK"):
    from ppci_research.utils import local_path

    local_path(root, artifact)
    Ledger(root / "logs/events.jsonl", AuditEvent, "event_id").append(
        AuditEvent(
            event_id=identity,
            timestamp=now(),
            actor="CLI",
            action=action,
            artifact=artifact,
            result=result,
            status=status,
        )
    )
