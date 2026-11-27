import csv
import json

from ppci_research.concept_compiler.concept_schema import PPCIConcept
from ppci_research.pipelines.core import CodingPipeline
from ppci_research.pipelines.reproduction import ReproductionPipeline
from ppci_research.research_objects.contracts import (
    FormalizationSpec,
    MethodTrace,
    ResearchHypothesis,
    ResearchMethodSpec,
)


def validate_concept_chain(root, require_demo=True):
    def read(path):
        return json.loads((root / path).read_text(encoding="utf-8"))

    concepts = [PPCIConcept.model_validate(c) for c in read("research/concepts/ppci_concepts.json")]
    if {c.concept_id for c in concepts} != {f"CONCEPT-C{i:02d}" for i in range(1, 8)} or len(
        concepts
    ) != 7:
        raise ValueError("Expected unique C01-C07")
    hypotheses = [
        ResearchHypothesis.model_validate(h)
        for h in read("research/hypotheses/concept_hypotheses.json")
    ]
    ids = {h.hypothesis_id for h in hypotheses}
    if len(ids) != len(hypotheses):
        raise ValueError("Duplicate hypothesis IDs")
    for c in concepts:
        if not set(c.falsifiable_hypotheses) <= ids:
            raise ValueError("Unresolved concept hypothesis")
    rows = read("research/operationalization/ppci_operationalization_matrix.json")
    with (root / "research/operationalization/ppci_operationalization_matrix.csv").open(
        encoding="utf-8"
    ) as stream:
        if list(csv.DictReader(stream)) != rows:
            raise ValueError("Operationalization CSV/JSON mismatch")
    if {r["Concept ID"] for r in rows} != {c.concept_id for c in concepts}:
        raise ValueError("Matrix coverage")
    base = "research/synthetic_spec/"
    method = ResearchMethodSpec.model_validate(read(base + "method.json"))
    formal = FormalizationSpec.model_validate(read(base + "formalization.json"))
    trace = MethodTrace.model_validate(read(base + "trace.json"))
    CodingPipeline().run(root, method, formal, [trace])
    pipeline = ReproductionPipeline(root)
    pipeline.load("EXP-E001")
    demo = pipeline.verify("EXP-E001") if require_demo else None
    return {
        "status": "PASS",
        "concepts": len(concepts),
        "hypotheses": len(hypotheses),
        "demo": demo,
        "scientific_validation": False,
    }
