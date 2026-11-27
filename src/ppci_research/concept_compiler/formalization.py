from ppci_research.research_objects.contracts import FormalizationSpec


def formalize(concept, hypothesis, **fields):
    spec = FormalizationSpec(
        concept_ids=[concept.concept_id], hypothesis_id=hypothesis.hypothesis_id, **fields
    )
    if concept.concept_id not in hypothesis.concept_ids:
        raise ValueError("Concept/hypothesis mismatch")
    if set(spec.symbols.values()) != {v.variable_id for v in spec.variables}:
        raise ValueError("Symbols must map exactly to defined variables")
    return spec
