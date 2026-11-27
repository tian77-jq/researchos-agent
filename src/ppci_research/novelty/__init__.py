from pathlib import Path

from pydantic import Field, model_validator

from ppci_research.schemas import NoveltyEntry, Record
from ppci_research.utils import write_json


class NoveltyMatrix(Record):
    entries: list[NoveltyEntry] = Field(default_factory=list)

    @model_validator(mode="after")
    def unique_ids(self):
        ids = [e.method_id for e in self.entries]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate method ID")
        return self

    @classmethod
    def load(cls, path):
        return cls.model_validate_json(Path(path).read_text(encoding="utf-8"))

    def save(self, path):
        write_json(path, self.model_dump(mode="json"))

    def validate(self):
        return self.model_validate(self.model_dump(mode="json"))

    def compare(self, left, right):
        entries = {e.method_id: e for e in self.entries}
        a, b = entries[left], entries[right]
        features = [
            "dynamic_routing",
            "latent_reasoning",
            "conflict_signal",
            "cognitive_operators",
            "adaptive_depth",
            "memory",
            "verifier",
            "rl_training",
            "test_time_compute",
            "reasoning_efficiency",
        ]
        return {
            key: (
                "UNKNOWN"
                if getattr(a, key) is None or getattr(b, key) is None
                else "MATCH"
                if getattr(a, key) == getattr(b, key)
                else "DIFFERENT"
            )
            for key in features
        }


def novelty_gate(audit, evidence):
    if not audit.coverage_reviewed or not audit.evidence_ids:
        return "INSUFFICIENT_EVIDENCE"
    for identity in audit.evidence_ids:
        item = evidence.get(identity)
        if (
            item is None
            or item.verification_status != "VERIFIED"
            or item.scientific_status != "SCIENTIFIC_RESULT"
            or item.source_type not in {"PRIMARY_PAPER", "OFFICIAL_CODE", "OFFICIAL_MODEL_CARD"}
        ):
            return "INSUFFICIENT_EVIDENCE"
    return "REVISE" if audit.status == "THREATENED" else audit.status
