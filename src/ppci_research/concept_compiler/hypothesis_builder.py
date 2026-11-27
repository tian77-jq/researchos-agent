from ppci_research.research_objects.contracts import ResearchHypothesis


def build_hypothesis(concept, **fields):
    hypothesis = ResearchHypothesis(concept_ids=[concept.concept_id], **fields)
    if hypothesis.hypothesis_id not in concept.falsifiable_hypotheses:
        raise ValueError("Hypothesis must be registered with concept")
    if any(
        not getattr(hypothesis, k).strip()
        for k in [
            "statement",
            "intervention",
            "comparator",
            "outcome",
            "falsification_rule",
            "scope",
        ]
    ):
        raise ValueError("Falsification contract incomplete")
    return hypothesis
