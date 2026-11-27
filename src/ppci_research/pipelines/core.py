import json
from typing import Literal

from pydantic import Field

from ppci_research.concept_compiler.formalization import formalize
from ppci_research.literature import MockLiteratureProvider, SearchQuery
from ppci_research.research_objects.contracts import (
    EvaluationReport,
    ResearchMethodSpec,
    TrainingRun,
)
from ppci_research.research_objects.registry import validate_trace
from ppci_research.schemas import DEMO, Record
from ppci_research.utils import file_hash, local_path, write_json
from ppci_research.visualization import _plot, pareto_frontier
from ppci_research.visualization.tables import export_table

SEARCH_MODES = {"keyword", "semantic", "citation", "reference", "author", "closest"}
DIMENSIONS = {
    "problem",
    "signal",
    "representation",
    "architecture",
    "operator",
    "routing",
    "training",
    "inference",
    "objective",
    "benchmark",
    "claimed_contribution",
}


class LiteratureRequest(Record):
    idea: str
    mode: Literal["keyword", "semantic", "citation", "reference", "author", "closest"] = "keyword"
    expansion_terms: list[str] = Field(default_factory=list)
    venue: str | None = None
    year_min: int | None = None
    year_max: int | None = None
    limit: int = Field(default=20, gt=0, le=100)


class LiteraturePipeline:
    def __init__(self, provider=None):
        self.provider = provider or MockLiteratureProvider()

    def run(self, request):
        request = LiteratureRequest.model_validate(request)
        queries = list(dict.fromkeys([request.idea, *request.expansion_terms]))
        papers = {}
        mock = isinstance(self.provider, MockLiteratureProvider)
        if request.mode != "keyword" and not mock and not hasattr(self.provider, "search_mode"):
            raise NotImplementedError("Provider does not support requested expansion/search mode")
        for q in queries:
            result = (
                self.provider.search(SearchQuery(text=q, limit=request.limit))
                if request.mode == "keyword" or mock
                else self.provider.search_mode(request.mode, q, request.limit)
            )
            for p in result.papers:
                if request.venue and p.venue != request.venue:
                    continue
                if request.year_min is not None and (p.year is None or p.year < request.year_min):
                    continue
                if request.year_max is not None and (p.year is None or p.year > request.year_max):
                    continue
                key = (p.doi or p.arxiv_id or p.paper_id).lower()
                papers[key] = p.model_dump(mode="json")
        return {
            "mode": request.mode,
            "queries": queries,
            "execution": "MOCK_INTERFACE" if mock else "PROVIDER",
            "papers": list(papers.values())[: request.limit],
            "citation_graph": {
                "nodes": [p["paper_id"] for p in papers.values()],
                "edges": [],
                "status": "UNKNOWN",
            },
            "literature_map": {"grouping": "venue", "status": "METADATA_ONLY"},
            "unsupported_real_backends": [
                "OpenAlex",
                "arXiv",
                "Semantic Scholar",
                "Crossref",
                "ACL Anthology",
                "OpenReview",
            ]
            if mock
            else [],
        }


class NoveltyPipeline:
    decisions = [
        "NOVEL",
        "PARTIALLY_NOVEL",
        "INCREMENTAL",
        "THREATENED",
        "NOT_NOVEL",
        "INSUFFICIENT_EVIDENCE",
    ]

    def run(self, hypothesis, comparisons, evidence):
        result = {
            "hypothesis_id": hypothesis.hypothesis_id,
            "status": "INSUFFICIENT_EVIDENCE",
            "threat_score": None,
            "comparisons": comparisons,
            "dimensions": sorted(DIMENSIONS),
        }
        if not comparisons:
            return result
        scores = []
        for row in comparisons:
            cells = row.get("dimensions", {})
            if set(cells) != DIMENSIONS:
                return result
            for cell in cells.values():
                ids = cell.get("evidence_ids", [])
                if cell.get("relation") not in {"SAME", "PARTIAL", "DIFFERENT"} or not ids:
                    return result
                if any(
                    k not in evidence
                    or evidence[k].verification_status != "VERIFIED"
                    or evidence[k].scientific_status == "DEMO"
                    for k in ids
                ):
                    return result
            scores.append(
                sum(
                    {"SAME": 1, "PARTIAL": 0.5, "DIFFERENT": 0}[c["relation"]]
                    for c in cells.values()
                )
                / len(DIMENSIONS)
            )
        result["threat_score"] = max(scores)
        result["score_scope"] = "Heuristic overlap score, not a novelty probability"
        result["status"] = (
            "NOT_NOVEL"
            if max(scores) == 1
            else "THREATENED"
            if max(scores) >= 0.5
            else "INSUFFICIENT_EVIDENCE"
        )
        # A bounded comparison never establishes an exhaustive negative literature claim.
        return result


class FormalizationPipeline:
    def run(self, concept, hypothesis, **fields):
        return formalize(concept, hypothesis, **fields)


class CodingPipeline:
    def run(self, root, spec, formalization, traces):
        spec = ResearchMethodSpec.model_validate(spec)
        if spec.formalization_id != formalization.formalization_id:
            raise ValueError("Formalization reference mismatch")
        if {t.equation_id for t in traces} != set(formalization.equations):
            raise ValueError("Each equation must have a code trace")
        for trace in traces:
            validate_trace(root, trace, formalization, spec)
        return spec


class TrainingPipeline:
    def plan(self, config, provenance=None):
        return TrainingRun(
            run_id="TRAIN-PLANNED-" + config.training_id, config=config, **(provenance or {})
        )

    def run(self, *args, **kwargs):
        raise PermissionError(
            "Real training backend not connected; this phase authorizes schemas and synthetic inference only"
        )


class EvaluationPipeline:
    def run(self, root, raw_path, run_id, benchmark_id):
        raw = json.loads(local_path(root, raw_path).read_text(encoding="utf-8"))
        if raw.get("scientific_status") != "DEMO":
            raise ValueError("Only synthetic evaluator adapter connected")
        rows = raw["rows"]
        if not rows:
            raise ValueError("Empty evaluation")
        summaries = []
        for method in sorted({r["method"] for r in rows}):
            for budget in sorted({r["budget"] for r in rows}):
                group = [r for r in rows if r["method"] == method and r["budget"] == budget]
                if not group:
                    raise ValueError("Incomplete method/budget matrix")
                summaries.append(
                    {
                        "method": method,
                        "budget": budget,
                        "accuracy": sum(r["correct"] for r in group) / len(group),
                        "tokens": sum(r["tokens"] for r in group) / len(group),
                        "count": len(group),
                    }
                )
        reports = []
        for i, s in enumerate(summaries):
            metrics = {
                k: None
                for k in [
                    "latency",
                    "throughput",
                    "peak_vram",
                    "flops_estimate",
                    "energy",
                    "calibration",
                    "robustness",
                ]
            }
            metrics.update(
                accuracy=s["accuracy"], reasoning_tokens=s["tokens"], total_tokens=s["tokens"]
            )
            reports.append(
                EvaluationReport(
                    evaluation_id=f"EVAL-{i}",
                    run_id=run_id,
                    benchmark_id=benchmark_id,
                    domain="reasoning_efficiency",
                    metrics=metrics,
                    units={"accuracy": "fraction", "total_tokens": "synthetic work units"},
                    raw_data_path=raw_path,
                    raw_data_hash=file_hash(local_path(root, raw_path)),
                    measurement_notes={
                        "method": s["method"],
                        "budget": str(s["budget"]),
                        "unmeasured": "Physical hardware and calibration metrics remain null; token count is a toy work-unit proxy",
                    },
                    **DEMO,
                ).model_dump(mode="json")
            )
        return {**DEMO, "reports": reports, "rows": summaries, "pareto": pareto_frontier(summaries)}


class PublicationPipeline:
    def render_demo(self, area, evaluation, claim_id):
        if evaluation.get("scientific_status") != "DEMO":
            raise ValueError("Demo renderer needs explicit provenance")
        source = area / "evaluation.json"
        if json.loads(source.read_text(encoding="utf-8")) != evaluation:
            raise ValueError("Figure input must equal saved evaluation data")
        figures = _plot(
            evaluation,
            area,
            "accuracy_vs_tokens",
            "tokens",
            "accuracy",
            "Mean synthetic work units per item",
            "Synthetic accuracy",
            watermark="SYNTHETIC DEMO / NOT SCIENTIFIC EVIDENCE",
        )
        table_rows = [
            {"label": "SYNTHETIC DEMO / NOT SCIENTIFIC EVIDENCE", **r} for r in evaluation["rows"]
        ]
        tables = export_table(table_rows, area / "tables/summary")
        placeholder = area / "paper/placeholder.md"
        placeholder.parent.mkdir(parents=True, exist_ok=True)
        placeholder.write_text(
            "# SYNTHETIC DEMO — NOT SCIENTIFIC EVIDENCE\n\n"
            "Pipeline wiring artifact only. Claim "
            + claim_id
            + " is INCONCLUSIVE and not paper eligible.\n"
            "No scientific Results section has been generated.\n",
            encoding="utf-8",
        )
        write_json(
            area / "figure_config.json",
            {
                "x": "tokens",
                "y": "accuracy",
                "formats": ["svg", "pdf", "png"],
                "label": "SYNTHETIC DEMO / NOT SCIENTIFIC EVIDENCE",
            },
        )
        return (
            figures,
            [p.relative_to(area).as_posix() for p in tables],
            placeholder.relative_to(area).as_posix(),
        )

    def scientific_text(
        self, machine, claim, legacy, evidence, experiments, citations, visuals, *, registry=None
    ):
        if not machine.paper_eligible(claim, legacy, evidence, experiments):
            raise ValueError("Claim is not PAPER_ELIGIBLE")
        if not citations or any(
            c.verification_status != "VERIFIED" or c.scientific_status == "DEMO" for c in citations
        ):
            raise ValueError("Verified citations required")
        if not visuals or any(v.scientific_status != "SCIENTIFIC_RESULT" for v in visuals):
            raise ValueError("Scientific figures/tables required")
        if registry is None:
            raise ValueError("Scientific claim needs an artifact graph")
        records = {r.artifact_id: r for r in registry.validate()}
        trace = registry.trace(claim.claim_id)
        types = {records[k].artifact_type for k in trace}
        if (
            not {"Concept", "Hypothesis", "Method", "Experiment", "Run", "Evidence", "Claim"}
            <= types
        ):
            raise ValueError("Incomplete scientific provenance chain")
        for visual in visuals:
            for path, digest in {**visual.input_hashes, **visual.output_hashes}.items():
                if file_hash(local_path(registry.root, path)) != digest:
                    raise ValueError("Scientific visual changed")
        return claim.statement
