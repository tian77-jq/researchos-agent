from ppci_research.research_objects.contracts import ComputationalOperator


def map_operators(concept, operators):
    mapped = [ComputationalOperator.model_validate(o) for o in operators]
    if len({o.operator_id for o in mapped}) != len(mapped):
        raise ValueError("Duplicate operators")
    if any(o.operator_id not in concept.candidate_operators for o in mapped):
        raise ValueError("Operator not declared by concept")
    return mapped
