from ppci_research.research_objects.contracts import ObservableVariable


def map_variables(concept, definitions):
    mapped = [ObservableVariable.model_validate(v) for v in definitions]
    if len({v.variable_id for v in mapped}) != len(mapped):
        raise ValueError("Duplicate variables")
    if not set(v.name for v in mapped) <= set(concept.observable_variables):
        raise ValueError("Observable variable not declared by concept")
    return mapped
