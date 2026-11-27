"""Read-only Phase 0.5 validation integrated with the Research OS."""

import csv
import json
from pathlib import Path

from ppci_research.formalization.contracts import (
    FormalizationRecord,
    FormalizationReview,
    MethodSpec,
)
from ppci_research.formalization.reviewers import ImplementationReviewer, MathematicalReviewer
from ppci_research.utils import file_hash, local_path


def validate_phase05(root):
    root = Path(root)
    registry = FormalizationRecord.model_validate_json(
        (root / "formalization/registry/formalization.json").read_text(encoding="utf-8")
    )
    spec = MethodSpec.model_validate_json(
        (root / "methods/ppci_v01/methodspec.json").read_text(encoding="utf-8")
    )
    accepted = {e.equation_id for e in registry.equations if e.status == "ACCEPTED_FOR_V01"}
    if not set(spec.core_equation_ids) <= accepted:
        raise ValueError("MethodSpec references unaccepted equations")
    if (
        MathematicalReviewer().review(registry)["issues"]
        or ImplementationReviewer().review(registry, root)["issues"]
    ):
        raise ValueError("Equation review/implementation trace failed")
    anchors = [
        json.loads(line)
        for line in (root / "lineage/ANCHOR_PAPERS.jsonl").read_text(encoding="utf8").splitlines()
    ]
    if not 30 <= len(anchors) <= 50 or len({a["paper_id"] for a in anchors}) != len(anchors):
        raise ValueError("Anchor count/uniqueness failed")
    evidence = {a["evidence_id"] for a in anchors}
    methods = {a["method_id"] for a in anchors}
    for anchor in anchors:
        if anchor["verification_status"] != "VERIFIED_METADATA":
            raise ValueError("Unverified anchor")
        for source in anchor["verified_sources"]:
            if file_hash(local_path(root, source["local_path"])) != source["sha256"]:
                raise ValueError("Primary source snapshot changed")
    for equation in registry.equations:
        if (
            not set(equation.evidence_ids) <= evidence
            or not set(equation.inherited_from_methods) <= methods
        ):
            raise ValueError("Equation lineage reference unresolved")
    graph = json.loads((root / "lineage/LINEAGE_GRAPH.json").read_text(encoding="utf-8"))
    node_ids = {n["id"] for n in graph["nodes"]}
    for edge in graph["edges"]:
        if (
            edge["source"] not in node_ids
            or edge["target"] not in node_ids
            or not set(edge["evidence_ids"]) <= evidence
        ):
            raise ValueError("Invalid lineage edge")
    with (root / "lineage/METHOD_FEATURE_MATRIX.csv").open(encoding="utf8") as stream:
        features = list(csv.DictReader(stream))
    if {r["Method"] for r in features} != methods:
        raise ValueError("Feature matrix coverage mismatch")
    md = (root / "methods/ppci_v01/METHODSPEC.md").read_text(encoding="utf8")
    alg = (root / "methods/ppci_v01/algorithm1.md").read_text(encoding="utf8")
    tex = (root / "methods/ppci_v01/algorithm1.tex").read_text(encoding="utf8")

    def escape(text):
        for c in "_%&#":
            text = text.replace(c, "\\" + c)
        return text

    if any(value not in md for value in spec.sections.values()):
        raise ValueError("MethodSpec prose/JSON drift")
    if any(s not in alg or s not in md or escape(s) not in tex for s in spec.algorithm_steps):
        raise ValueError("Algorithm drift")
    for number in (1, 2, 3):
        directory = root / f"reviews/phase05/round_{number:02d}"
        digest = file_hash(directory / "input_snapshot.json")
        for persona in ["mathematical", "novelty", "implementation"]:
            value = json.loads((directory / (persona + ".json")).read_text(encoding="utf-8"))
            FormalizationReview.model_validate(value["review"])
            if value["snapshot_sha256"] != digest:
                raise ValueError("Review snapshot mismatch")
    return {
        "status": "PASS",
        "anchor_count": len(anchors),
        "equation_count": len(registry.equations),
        "methodspec_status": spec.status,
        "novelty_pass": False,
    }
