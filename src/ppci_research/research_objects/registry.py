"""Dependency edges point from a derived object to its inputs."""

import ast
import json
from pathlib import Path

from ppci_research.evidence import Ledger
from ppci_research.research_objects.contracts import ArtifactRecord, MethodTrace
from ppci_research.utils import file_hash, local_path, write_json


class ArtifactRegistry:
    def __init__(self, root, path):
        self.root = Path(root)
        self.ledger = Ledger(local_path(root, path), ArtifactRecord, "artifact_id")

    def add(self, record):
        record = ArtifactRecord.model_validate(record)
        known = {a.artifact_id: a for a in self.ledger.read()}
        if not set(record.dependencies) <= known.keys():
            raise ValueError("Unresolved artifact dependencies")
        if record.scientific_status == "SCIENTIFIC_RESULT" and any(
            known[k].scientific_status == "DEMO" for k in record.dependencies
        ):
            raise ValueError("Synthetic dependency cannot become scientific")
        if file_hash(local_path(self.root, record.path)) != record.hash:
            raise ValueError("Artifact hash mismatch")
        self.ledger.append(record)

    def validate(self):
        records = self.ledger.read()
        seen = set()
        for a in records:
            if not set(a.dependencies) <= seen:
                raise ValueError("Missing or cyclic artifact dependencies")
            if file_hash(local_path(self.root, a.path)) != a.hash:
                raise ValueError("Artifact changed: " + a.artifact_id)
            seen.add(a.artifact_id)
        return records

    def trace(self, artifact_id):
        records = {a.artifact_id: a for a in self.validate()}
        if artifact_id not in records:
            raise ValueError("Unknown artifact ID")
        found = []

        def visit(key):
            if key in found:
                return
            found.append(key)
            for parent in records[key].dependencies:
                visit(parent)

        visit(artifact_id)
        return found

    def export_graph(self, path):
        records = self.validate()
        write_json(
            path,
            {
                "edge_direction": "derived_object -> dependency",
                "nodes": [r.model_dump(mode="json") for r in records],
                "edges": [
                    {"source": r.artifact_id, "target": k, "type": "depends_on"}
                    for r in records
                    for k in r.dependencies
                ],
            },
        )


def validate_trace(root, trace, formalization, method):
    trace = MethodTrace.model_validate(trace)
    if trace.method_id != method.method_id or trace.equation_id not in formalization.equations:
        raise ValueError("Equation/method trace mismatch")
    module = ast.parse(local_path(root, trace.module).read_text(encoding="utf-8"))
    if trace.callable_name not in {
        n.name for n in ast.walk(module) if isinstance(n, ast.FunctionDef)
    }:
        raise ValueError("Trace callable missing")
    test_path, test_name = trace.unit_test.split("::", 1)
    tests = ast.parse(local_path(root, test_path).read_text(encoding="utf-8"))
    if test_name not in {n.name for n in ast.walk(tests) if isinstance(n, ast.FunctionDef)}:
        raise ValueError("Trace test missing")
    config = json.loads(local_path(root, trace.config_path).read_text(encoding="utf-8"))
    if not set(trace.config_keys) <= config.keys():
        raise ValueError("Trace config keys missing")
    if not set(trace.ablation_ids) <= {a.ablation_id for a in method.ablation_dimensions}:
        raise ValueError("Unknown ablation")
    return True
