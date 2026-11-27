"""Append-only, hash-chained JSONL ledgers. Edits require a new record ID."""

import json
import os
from pathlib import Path

from ppci_research.schemas import ClaimRecord, EvidenceRecord
from ppci_research.utils import LocalLock, canonical_hash


class Ledger:
    def __init__(self, path, schema, id_field):
        self.path = Path(path)
        self.schema = schema
        self.id_field = id_field

    def envelopes(self):
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        records, ids, previous = [], set(), None
        for line in lines:
            envelope = json.loads(line)
            if set(envelope) != {"record", "previous_hash", "hash"}:
                raise ValueError("Invalid ledger envelope")
            record = self.schema.model_validate(envelope["record"])
            identity = getattr(record, self.id_field)
            if identity in ids or envelope["previous_hash"] != previous:
                raise ValueError("Duplicate ID or broken ledger chain")
            if envelope["hash"] != canonical_hash(
                {"record": envelope["record"], "previous_hash": previous}
            ):
                raise ValueError("Ledger content was modified")
            ids.add(identity)
            records.append(envelope)
            previous = envelope["hash"]
        return records

    def read(self):
        return [self.schema.model_validate(e["record"]) for e in self.envelopes()]

    def append(self, record):
        record = self.schema.model_validate(record.model_dump(mode="json"))
        with LocalLock(self.path.with_suffix(".lock")):
            existing = self.envelopes()
            identity = getattr(record, self.id_field)
            if any(e["record"][self.id_field] == identity for e in existing):
                raise ValueError("Ledger IDs are immutable; append a new ID")
            body = {
                "record": record.model_dump(mode="json"),
                "previous_hash": existing[-1]["hash"] if existing else None,
            }
            envelope = {**body, "hash": canonical_hash(body)}
            with self.path.open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(envelope, allow_nan=False) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
        return envelope["hash"]


def evidence_ledger(root):
    return Ledger(Path(root) / "evidence/evidence.jsonl", EvidenceRecord, "evidence_id")


def claim_ledger(root):
    return Ledger(Path(root) / "evidence/claims.jsonl", ClaimRecord, "claim_id")


def claim_gate(claim, evidence, experiments):
    """Resolve IDs and provenance; never trust the claim's status alone."""
    if claim.status != "SUPPORTED" or claim.scientific_status != "SCIENTIFIC_RESULT":
        return False
    if not claim.evidence_ids or len(set(claim.evidence_ids)) != len(claim.evidence_ids):
        return False
    selected = [evidence.get(key) for key in claim.evidence_ids]
    if any(
        e is None
        or e.verification_status != "VERIFIED"
        or e.scientific_status != "SCIENTIFIC_RESULT"
        for e in selected
    ):
        return False
    if claim.claim_type == "HYPOTHESIS":
        return False
    if claim.claim_type == "RESULT":
        support = claim.statistical_support
        if not support or not support.reviewed or not claim.experiment_ids:
            return False
        if support.analysis_evidence_id not in claim.evidence_ids:
            return False
        analysis = evidence[support.analysis_evidence_id]
        if analysis.source_type != "DERIVED_ANALYSIS":
            return False
        for key in claim.experiment_ids:
            run = experiments.get(key)
            if (
                run is None
                or run.config.experiment_id != key
                or run.scientific_status != "SCIENTIFIC_RESULT"
                or run.result.status != "COMPLETED"
                or not run.reviewed
                or not run.baseline_reproduced
            ):
                return False
            if not any(
                e.experiment_id == key and e.source_type == "EXPERIMENT_RUN" for e in selected
            ):
                return False
    return True
