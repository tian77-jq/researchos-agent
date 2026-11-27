import csv

from ppci_research.utils import write_json


def compile_matrix(concepts, hypotheses, directory):
    directory.mkdir(parents=True, exist_ok=True)
    known = {h.hypothesis_id: h for h in hypotheses}
    rows = []
    for c in concepts:
        for h in c.falsifiable_hypotheses:
            if h not in known or c.concept_id not in known[h].concept_ids:
                raise ValueError("Unresolved concept/hypothesis mapping")
        rows.append(
            {
                "Concept ID": c.concept_id,
                "Philosophical Concept": c.name_cn,
                "AI Concept": " | ".join(c.ai_interpretation),
                "Observable Variable": " | ".join(c.observable_variables),
                "Mechanism": " | ".join(c.candidate_computational_mechanisms),
                "Metric": " | ".join(c.possible_metrics),
                "Hypothesis": " | ".join(c.falsifiable_hypotheses),
                "Evidence": " | ".join(c.evidence_ids) or "UNKNOWN",
                "Status": "UNVALIDATED",
                "Mapping Status": c.mapping_status,
            }
        )
    write_json(directory / "ppci_operationalization_matrix.json", rows)
    with (directory / "ppci_operationalization_matrix.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows
