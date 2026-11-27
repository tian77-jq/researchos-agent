"""Entirely offline synthetic fixture pipeline. No model or research claim is produced."""

import json
import shutil
from pathlib import Path
from uuid import uuid4

from ppci_research import __version__
from ppci_research.agents import AgentInput, MockResearchAgent, ResearchDirector
from ppci_research.audit import log_event
from ppci_research.benchmarks import SyntheticBenchmark
from ppci_research.evidence import claim_ledger, evidence_ledger
from ppci_research.experiments.tracking import log_demo
from ppci_research.literature import MockLiteratureProvider
from ppci_research.novelty import NoveltyMatrix
from ppci_research.orchestration import TaskDAG
from ppci_research.schemas import (
    DEMO,
    AcceptanceCriterion,
    ClaimRecord,
    EvidenceRecord,
    ExperimentConfig,
    ExperimentManifest,
    ExperimentResult,
    FigureRecord,
    ModelPrediction,
    NoveltyEntry,
    ResearchTask,
    TaskRubric,
)
from ppci_research.state import StateStore
from ppci_research.utils import file_hash, now, project_root, write_json


def run_demo(root=None, tracking=True):
    root = Path(root or project_root())
    session = "DEMO-" + str(uuid4())
    area = root / "data/demo" / session
    area.mkdir(parents=True)
    formal_before = (root / "research_state/research_state.json").read_bytes()
    paper = MockLiteratureProvider().paper
    write_json(area / "paper.json", paper.model_dump(mode="json"))
    evidence = EvidenceRecord(
        evidence_id="DEMO-E1",
        source_type="OTHER",
        source_id=paper.paper_id,
        source_location="paper.json",
        paper_id=paper.paper_id,
        content_summary="Synthetic plumbing fixture; not literature evidence",
        **DEMO,
    )
    evidence_ledger(area).append(evidence)
    claim = ClaimRecord(
        claim_id="DEMO-C1",
        claim_text="DEMO plumbing only; no scientific claim",
        claim_type="HYPOTHESIS",
        evidence_ids=[evidence.evidence_id],
        **DEMO,
    )
    claim_ledger(area).append(claim)
    NoveltyMatrix(
        entries=[
            NoveltyEntry(
                method_id="DEMO-METHOD_A",
                method_name="SYNTHETIC METHOD_A",
                evidence_ids=[evidence.evidence_id],
                **DEMO,
            )
        ]
    ).save(area / "novelty.json")
    benchmark = SyntheticBenchmark()
    write_json(
        area / "benchmark.json",
        {**DEMO, "examples": [e.model_dump(mode="json") for e in benchmark.examples()]},
    )
    predictions = [
        ModelPrediction(example_id=e.example_id, output=e.reference, **DEMO)
        for e in benchmark.examples()
    ]
    evaluation = benchmark.evaluate(predictions)
    write_json(area / "evaluation.json", evaluation.model_dump(mode="json"))
    rows = []
    for method, offset in [("METHOD_A", 0), ("METHOD_B", 0.05)]:
        for index, tokens in enumerate([32, 64, 128]):
            rows.append(
                {
                    "method": method,
                    "tokens": tokens,
                    "accuracy": 0.45 + index * 0.15 + offset,
                    "latency": tokens * 0.4,
                    "variant": str(index + 1),
                    "scale": index + 1,
                    "operator": ["Evidence", "Contradiction", "Synthesis"][index],
                    "usage": index + 2,
                    "conflict": index / 2,
                    "depth": index + 1,
                    "provenance": "DEMO / SYNTHETIC / NOT_A_RESEARCH_RESULT",
                }
            )
    measurements = {**DEMO, "rows": rows}
    write_json(area / "measurements.json", measurements)
    config = ExperimentConfig(
        experiment_id=session,
        method="SYNTHETIC_METHOD_A_AND_B",
        model="NONE",
        dataset="DEMO_SYNTHETIC",
        seed=0,
        code_version=__version__,
    )
    config.config_hash = config.digest()
    source = area / "source/demo.py"
    source.parent.mkdir(parents=True)
    shutil.copyfile(Path(__file__).resolve(), source)
    artifacts = {
        str((area / name).relative_to(root).as_posix()): file_hash(area / name)
        for name in ("measurements.json", "benchmark.json", "evaluation.json", "paper.json")
    }
    manifest = ExperimentManifest(
        config=config,
        result=ExperimentResult(status="COMPLETED", **DEMO),
        data_path=(area / "measurements.json").relative_to(root).as_posix(),
        code_path=source.relative_to(root).as_posix(),
        data_hash=file_hash(area / "measurements.json"),
        code_hash=file_hash(source),
        artifact_hashes=artifacts,
        **DEMO,
    )
    write_json(area / "manifest.json", manifest.model_dump(mode="json"))
    if tracking:
        try:
            tracking_result = log_demo(root, area / "manifest.json")
        except (ImportError, ModuleNotFoundError) as error:
            tracking_result = {"status": "OPTIONAL_MISSING", "reason": type(error).__name__}
        except Exception as error:
            tracking_result = {
                "status": "OPTIONAL_MISSING",
                "reason": type(error).__name__,
                "detail": "Local tracking failed; inspect optional smoke test.",
            }
    else:
        tracking_result = {"status": "NOT_REQUESTED"}
    write_json(area / "tracking.json", tracking_result)
    from ppci_research import visualization as plots
    from ppci_research.visualization.architecture import render_architecture
    from ppci_research.visualization.tables import export_table

    figures = []
    for name in [
        "accuracy_vs_tokens",
        "accuracy_vs_latency",
        "pareto_frontier",
        "ablation",
        "scaling_curve",
        "operator_usage",
        "conflict_depth_relation",
    ]:
        # Export into this run first so later demos cannot overwrite earlier run artifacts.
        outputs = getattr(plots, "plot_" + name)(measurements, area)
        permanent = [(area / p).relative_to(root).as_posix() for p in outputs]
        figures.append(
            FigureRecord(
                figure_id="DEMO-" + name,
                title="Synthetic demo: " + name,
                source_script="src/ppci_research/visualization/__init__.py",
                input_data=[(area / "measurements.json").relative_to(root).as_posix()],
                output_files=permanent,
                status="GENERATED",
                **DEMO,
            )
        )
        for relative in outputs:
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(area / relative, target)
    architecture = render_architecture(root)
    for item in architecture:
        figures.append(
            FigureRecord(
                figure_id=item["name"],
                title=item["name"] + " / CONCEPTUAL",
                source_script=item["source"],
                input_data=[],
                output_files=item["outputs"],
                status="GENERATED" if item["status"] == "OK" else "OPTIONAL_MISSING",
                scientific_status="CONCEPTUAL",
            )
        )
    registry_path = root / "figures/registry.json"
    previous = (
        json.loads(registry_path.read_text(encoding="utf-8")) if registry_path.exists() else []
    )
    ids = {f.figure_id for f in figures}
    retained = [
        f for f in previous if f["figure_id"] not in ids and f.get("scientific_status") != "DEMO"
    ]
    write_json(registry_path, retained + [f.model_dump(mode="json") for f in figures])
    write_json(area / "figure_registry.json", [f.model_dump(mode="json") for f in figures])
    export_table(
        [
            {
                "method": r["method"],
                "tokens": r["tokens"],
                "synthetic_accuracy": r["accuracy"],
                "provenance": r["provenance"],
            }
            for r in rows
        ],
        area / "tables/demo_measurements",
    )
    for ext in ("csv", "md", "tex"):
        shutil.copyfile(
            area / f"tables/demo_measurements.{ext}", root / f"tables/demo_measurements.{ext}"
        )
    tasks = []
    roles = ["A01", "A02", "A03", "A04", "A05", "A06"]
    for index, role in enumerate(roles):
        tasks.append(
            ResearchTask(
                task_id=role,
                task_type=role,
                dependencies=[roles[index - 1]] if index else [],
                inputs={"mode": "DEMO"},
                acceptance_criteria=TaskRubric(
                    criteria=[
                        AcceptanceCriterion(
                            criterion_id="schema",
                            description="Validated mock output is persisted; not a scientific gate",
                        )
                    ]
                ),
            )
        )
    dag = TaskDAG(tasks)

    def execute(task):
        output = MockResearchAgent().run(AgentInput(task_id=task.task_id, role=task.task_type))
        path = area / "agents" / (task.task_id + ".json")
        write_json(path, output.model_dump(mode="json"))
        task.outputs = output.model_dump(mode="json")
        task.artifact_paths = [path.relative_to(root).as_posix()]
        task.acceptance_criteria.criteria[0].passed = True

    statuses = ResearchDirector().execute(dag, execute, root)
    write_json(area / "dag.json", [t.model_dump(mode="json") for t in dag.tasks.values()])
    StateStore(root).record_demo_event()
    if (root / "research_state/research_state.json").read_bytes() != formal_before:
        raise RuntimeError("Demo contaminated formal research state")
    summary = {
        **DEMO,
        "session": session,
        "created_at": now(),
        "area": area.relative_to(root).as_posix(),
        "tracking": tracking_result,
        "architecture": architecture,
        "task_statuses": statuses,
        "formal_state_unchanged": True,
        "artifact_hashes": {
            p.relative_to(root).as_posix(): file_hash(p)
            for p in sorted(area.rglob("*"))
            if p.is_file()
        },
    }
    write_json(area / "summary.json", summary)
    write_json(
        root / "data/demo/latest.json",
        {"area": summary["area"], "summary_hash": file_hash(area / "summary.json")},
    )
    log_event(root, session, "DEMO", summary["area"], "DEMO_ONLY")
    return summary
