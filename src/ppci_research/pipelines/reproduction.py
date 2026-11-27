"""Registered synthetic runner only. No shell command or model is read from a manifest."""

import json
from pathlib import Path
from uuid import uuid4

from ppci_research.evidence import Ledger, claim_ledger, evidence_ledger
from ppci_research.research_objects.claims import ClaimStateMachine
from ppci_research.research_objects.contracts import (
    ArtifactRecord,
    FailureRecord,
    ReproductionManifest,
    ResearchClaim,
    VisualArtifact,
)
from ppci_research.research_objects.registry import ArtifactRegistry
from ppci_research.schemas import DEMO, ClaimRecord, EvidenceRecord
from ppci_research.statistics import bootstrap, mean
from ppci_research.utils import canonical_hash, file_hash, local_path, write_json

from .core import EvaluationPipeline, PublicationPipeline
from .synthetic_kernel import execute

LABELS = {**DEMO, "labels": DEMO["labels"] + ["SYNTHETIC DEMO", "NOT SCIENTIFIC EVIDENCE"]}


class ReproductionPipeline:
    def __init__(self, root):
        self.root = Path(root)

    def load(self, experiment_id):
        if experiment_id != "EXP-E001":
            raise ValueError("Only registered synthetic EXP-E001 is executable")
        path = self.root / "research/experiments" / (experiment_id + ".json")
        m = ReproductionManifest.model_validate_json(path.read_text(encoding="utf-8"))
        if (
            m.experiment_id != experiment_id
            or m.scientific_status != "DEMO"
            or canonical_hash(m.config) != m.config_hash
        ):
            raise ValueError("Manifest identity/provenance/config mismatch")
        if m.seed != m.config["seed"]:
            raise ValueError("Seed mismatch")
        for k, v in {**m.code_hashes, **m.input_hashes}.items():
            if file_hash(local_path(self.root, k)) != v:
                raise ValueError("Reproduction input/code changed: " + k)
        return m

    def verify(self, experiment_id, area=None):
        m = self.load(experiment_id)
        if area is None:
            area = json.loads(
                (self.root / "research/experiments" / (experiment_id + ".latest.json")).read_text(
                    encoding="utf-8"
                )
            )["area"]
        run = local_path(self.root, area)
        if not run.is_relative_to((self.root / "data/demo/concept_chain").resolve()):
            raise ValueError("Run outside synthetic isolation")
        manifest = ReproductionManifest.model_validate_json(
            (run / "manifest.json").read_text(encoding="utf-8")
        )
        if manifest.model_dump() != m.model_dump():
            raise ValueError("Run/registered manifest mismatch")
        registry = ArtifactRegistry(
            self.root, (run / "artifacts.jsonl").relative_to(self.root).as_posix()
        )
        registry.validate()
        raw = json.loads((run / "raw_results.json").read_text(encoding="utf-8"))
        if canonical_hash(raw) != m.expected_result_hash:
            raise ValueError("Raw result changed")
        summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
        for k, v in summary["hashes"].items():
            if file_hash(local_path(self.root, k)) != v:
                raise ValueError("Run output changed: " + k)
        graph = json.loads((run / "object_graph.json").read_text(encoding="utf-8"))
        if graph["nodes"] != [a.model_dump(mode="json") for a in registry.validate()]:
            raise ValueError("Object graph registry drift")
        if not {"CONCEPT-C04", "HYP-H004", "METHOD-M001", "EXP-E001"} <= set(
            registry.trace("CLAIM-CL001")
        ):
            raise ValueError("Claim cannot trace to concept")
        if summary["paper_eligible"] or summary["scientific_status"] != "DEMO":
            raise ValueError("Synthetic promotion detected")
        return {
            "status": "PASS",
            "experiment_id": experiment_id,
            "area": area,
            "artifact_count": len(registry.validate()),
            "trace": registry.trace("CLAIM-CL001"),
            "paper_eligible": False,
        }

    def run(self, experiment_id, reproduce=False):
        m = self.load(experiment_id)
        previous = None
        if reproduce:
            old = self.verify(experiment_id)
            previous = old["area"]
        run_id = "RUN-R" + uuid4().hex
        area = self.root / "data/demo/concept_chain" / run_id
        area.mkdir(parents=True, exist_ok=False)
        try:
            result = self._execute(m, area, run_id, previous)
            write_json(
                self.root / "research/experiments" / (experiment_id + ".latest.json"),
                {"area": result["area"], "run_id": run_id},
            )
            self.verify(experiment_id, result["area"])
            return result
        except Exception as error:
            failure = FailureRecord(
                failure_id="FAIL-" + uuid4().hex,
                hypothesis_id="HYP-H004",
                method_id=m.method_id,
                experiment_id=experiment_id,
                failure_type="IMPLEMENTATION_FAILURE",
                observation=str(error),
                suspected_reason="Inspect retained partial run: "
                + area.relative_to(self.root).as_posix(),
                evidence_ids=[],
                decision="REPAIR_AND_RETEST; preserve failed artifacts",
                **LABELS,
            )
            Ledger(
                self.root / "research/failures/failures.jsonl", FailureRecord, "failure_id"
            ).append(failure)
            raise

    def _execute(self, m, area, run_id, previous):
        registry = ArtifactRegistry(
            self.root, (area / "artifacts.jsonl").relative_to(self.root).as_posix()
        )

        def add(identity, kind, filename, value, deps, truth=None):
            path = area / filename
            if value is not None:
                write_json(path, value)
            registry.add(
                ArtifactRecord(
                    artifact_id=identity,
                    artifact_type=kind,
                    version="1",
                    status="SYNTHETIC_DEMO",
                    path=path.relative_to(self.root).as_posix(),
                    hash=file_hash(path),
                    dependencies=deps,
                    truth_type=truth,
                    **LABELS,
                )
            )

        spec = self.root / "research/synthetic_spec"
        specs = {
            name: json.loads((spec / (name + ".json")).read_text(encoding="utf-8"))
            for name in ["concept", "hypothesis", "formalization", "method", "trace", "dataset"]
        }
        add("CONCEPT-C04", "Concept", "concept.json", {**specs["concept"], **LABELS}, [], "IDEA")
        add(
            "OPER-O001",
            "Operationalization",
            "operationalization.json",
            {
                **LABELS,
                "concept_id": "CONCEPT-C04",
                "ai_concept": "adaptive computation",
                "observable": "oracle synthetic difficulty",
                "status": "CANDIDATE_OPERATIONALIZATION",
            },
            ["CONCEPT-C04"],
        )
        add(
            "HYP-H004",
            "Hypothesis",
            "hypothesis.json",
            specs["hypothesis"],
            ["OPER-O001", "CONCEPT-C04"],
            "HYPOTHESIS",
        )
        add(
            "FORM-F001", "Formalization", "formalization.json", specs["formalization"], ["HYP-H004"]
        )
        add("METHOD-M001", "Method", "method.json", specs["method"], ["FORM-F001", "HYP-H004"])
        source = local_path(self.root, "src/ppci_research/pipelines/synthetic_kernel.py")
        (area / "kernel.py").write_bytes(source.read_bytes())
        add("CODE-K001", "Code", "kernel.py", None, ["METHOD-M001"])
        add("TRACE-T001", "Trace", "trace.json", specs["trace"], ["CODE-K001", "FORM-F001"])
        dataset = json.loads(
            local_path(self.root, specs["dataset"]["path"]).read_text(encoding="utf-8")
        )
        add("DATA-D001", "Dataset", "dataset.json", dataset, [])
        add(
            "BENCH-B001",
            "Benchmark",
            "benchmark.json",
            {
                **LABELS,
                "domain": "reasoning_efficiency",
                "response_law": "work >= 1+floor(d*10)",
                "not_real_reasoning": True,
            },
            ["DATA-D001"],
        )
        add(
            "EXP-E001",
            "Experiment",
            "manifest.json",
            m.model_dump(mode="json"),
            ["METHOD-M001", "TRACE-T001", "DATA-D001", "BENCH-B001"],
        )
        add(
            run_id,
            "Run",
            "run.json",
            {
                **LABELS,
                "run_id": run_id,
                "experiment_id": m.experiment_id,
                "seed": m.seed,
                "model": "NONE",
            },
            ["EXP-E001"],
        )
        raw = execute(dataset["rows"], m.config)
        if canonical_hash(raw) != m.expected_result_hash:
            raise ValueError("Deterministic result mismatch")
        add("RESULT-R001", "Result", "raw_results.json", raw, [run_id], "EXPERIMENTAL_RESULT")
        evaluation = EvaluationPipeline().run(
            self.root,
            (area / "raw_results.json").relative_to(self.root).as_posix(),
            run_id,
            "BENCH-B001",
        )
        add(
            "EVAL-E001",
            "Result",
            "evaluation.json",
            evaluation,
            ["RESULT-R001", "BENCH-B001"],
            "DERIVED_RESULT",
        )
        stats = []
        for budget in m.config["budgets"]:
            left = {
                r["item_id"]: r
                for r in raw["rows"]
                if r["method"] == "adaptive" and r["budget"] == budget
            }
            right = {
                r["item_id"]: r
                for r in raw["rows"]
                if r["method"] == "fixed" and r["budget"] == budget
            }
            delta = [left[k]["correct"] - right[k]["correct"] for k in sorted(left)]
            savings = [right[k]["tokens"] - left[k]["tokens"] for k in sorted(left)]
            stats.append(
                {
                    "budget": budget,
                    "paired_accuracy_delta": mean(delta),
                    "paired_bootstrap_95": bootstrap(delta, seed=m.seed, resamples=500),
                    "mean_work_saved": mean(savings),
                    "n": len(delta),
                }
            )
        add(
            "STAT-S001",
            "Statistics",
            "statistics.json",
            {
                **LABELS,
                "rows": stats,
                "assumption": "Paired resampling of toy items, not seeds or real tasks; intervals describe toy law only",
            },
            ["EVAL-E001", "RESULT-R001"],
            "DERIVED_RESULT",
        )
        toy_failed = any(
            r["paired_accuracy_delta"] < -0.05 or r["mean_work_saved"] <= 0 for r in stats
        )
        write_json(
            area / "hypothesis_verdict.json",
            {
                **LABELS,
                "hypothesis_id": "HYP-H004",
                "toy_verdict": "REFUTED" if toy_failed else "SUPPORTED_IN_TOY_LAW_ONLY",
                "scientific_verdict": "INCONCLUSIVE",
                "rule": "Any budget accuracy delta < -0.05 or no work saving refutes the toy hypothesis",
            },
        )
        evidence = EvidenceRecord(
            evidence_id="EVID-E001",
            source_type="DERIVED_ANALYSIS",
            source_id="STAT-S001",
            source_location=(area / "statistics.json").relative_to(self.root).as_posix(),
            experiment_id=m.experiment_id,
            content_summary="Synthetic arithmetic and provenance validation only",
            verification_status="VERIFIED",
            **LABELS,
        )
        evidence_ledger(area).append(evidence)
        add(
            "EVID-E001",
            "Evidence",
            "evidence_record.json",
            evidence.model_dump(mode="json"),
            ["STAT-S001", run_id],
        )
        if toy_failed:
            failure = FailureRecord(
                failure_id="FAIL-" + uuid4().hex,
                hypothesis_id="HYP-H004",
                method_id=m.method_id,
                experiment_id=m.experiment_id,
                failure_type="NO_GAIN",
                observation="Predeclared toy criterion failed at one or more budgets; see statistics.json",
                suspected_reason="Threshold allocation underspends on some items under the declared toy response law",
                evidence_ids=["EVID-E001"],
                decision="Retain failure; no inference about real PPCI",
                **LABELS,
            )
            Ledger(
                self.root / "research/failures/failures.jsonl", FailureRecord, "failure_id"
            ).append(failure)
            add(
                failure.failure_id,
                "Failure",
                "failure_record.json",
                failure.model_dump(mode="json"),
                ["EVID-E001", "HYP-H004"],
            )
        legacy = ClaimRecord(
            claim_id="CLAIM-CL001",
            claim_text="Synthetic C04 chain executes; no conclusion about LLM reasoning.",
            claim_type="HYPOTHESIS",
            status="UNSUPPORTED",
            evidence_ids=["EVID-E001"],
            experiment_ids=[m.experiment_id],
            **LABELS,
        )
        claim_ledger(area).append(legacy)
        claim = ResearchClaim(
            claim_id=legacy.claim_id,
            statement=legacy.claim_text,
            evidence_ids=legacy.evidence_ids,
            legacy_claim_id=legacy.claim_id,
            **LABELS,
        )
        machine = ClaimStateMachine(area / "claim_events.jsonl")
        claim = machine.advance(claim, "EVIDENCE_PENDING", reason="Toy evidence attached")
        claim = machine.advance(
            claim, "INCONCLUSIVE", reason="Synthetic chain cannot support a scientific claim"
        )
        add(
            "CLAIM-CL001",
            "Claim",
            "claim.json",
            claim.model_dump(mode="json"),
            ["EVID-E001"],
            "HYPOTHESIS",
        )
        figures, tables, paper = PublicationPipeline().render_demo(area, evaluation, claim.claim_id)
        visual_inputs = {
            (area / "evaluation.json").relative_to(self.root).as_posix(): file_hash(
                area / "evaluation.json"
            ),
            "src/ppci_research/visualization/__init__.py": file_hash(
                self.root / "src/ppci_research/visualization/__init__.py"
            ),
            (area / "figure_config.json").relative_to(self.root).as_posix(): file_hash(
                area / "figure_config.json"
            ),
        }
        for identity, kind, outputs in [
            ("FIG-F001", "Figure", figures),
            ("TABLE-T001", "Table", tables),
        ]:
            record = VisualArtifact(
                artifact_id=identity,
                source_data=(area / "evaluation.json").relative_to(self.root).as_posix(),
                source_script="src/ppci_research/visualization/"
                + ("__init__.py" if kind == "Figure" else "tables.py"),
                figure_config=(area / "figure_config.json").relative_to(self.root).as_posix(),
                input_hashes={
                    **visual_inputs,
                    "src/ppci_research/visualization/tables.py": file_hash(
                        self.root / "src/ppci_research/visualization/tables.py"
                    ),
                },
                output_hashes={
                    (area / p).relative_to(self.root).as_posix(): file_hash(area / p)
                    for p in outputs
                },
                claim_ids=[claim.claim_id],
                **LABELS,
            )
            add(
                identity,
                kind,
                kind.lower() + "_record.json",
                record.model_dump(mode="json"),
                ["EVAL-E001", "CLAIM-CL001"],
            )
        add("PAPER-P001", "Paper", paper, None, ["FIG-F001", "TABLE-T001", "CLAIM-CL001"])
        registry.export_graph(area / "object_graph.json")
        summary = {
            **LABELS,
            "status": "PASS",
            "area": area.relative_to(self.root).as_posix(),
            "experiment_id": m.experiment_id,
            "run_id": run_id,
            "reproduced_from": previous,
            "raw_result_hash": canonical_hash(raw),
            "paper_eligible": False,
            "hashes": {
                p.relative_to(self.root).as_posix(): file_hash(p)
                for p in area.rglob("*")
                if p.is_file()
            },
        }
        write_json(area / "summary.json", summary)
        return summary
