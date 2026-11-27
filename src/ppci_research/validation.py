"""Read-only machine-readable validation. Missing required files fail closed."""

import json
from pathlib import Path

from ppci_research.config import load_config
from ppci_research.evidence import claim_gate, claim_ledger, evidence_ledger
from ppci_research.experiments import load_manifest
from ppci_research.novelty import NoveltyMatrix
from ppci_research.orchestration import TaskDAG
from ppci_research.schemas import FigureRecord, HypothesisState, PaperRecord, ResearchTask
from ppci_research.skills import SkillRegistry, SkillSpec
from ppci_research.state import StateStore
from ppci_research.utils import file_hash, local_path


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_project(root, require_demo=False):
    root = Path(root)
    checks = []

    def check(name, function):
        try:
            function()
            checks.append({"check": name, "status": "PASS"})
        except Exception as error:
            checks.append({"check": name, "status": "FAIL", "reason": str(error)})

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    check("configuration", lambda: load_config(root))

    def schemas():
        expected = root / "schemas/PaperRecord.schema.json"
        require(read_json(expected) == PaperRecord.model_json_schema(), "Exported schema drift")
        PaperRecord(paper_id="SCHEMA-CHECK")

    check("schemas", schemas)

    def state():
        current = StateStore(root).load()
        require(
            current.phase == 0 and current.state == "INFRASTRUCTURE",
            "Phase 0 must remain INFRASTRUCTURE",
        )
        require(
            not current.confirmed_results
            and not current.paper_claims
            and not current.active_experiments,
            "Unexpected formal research results",
        )

    check("research_state", state)
    check(
        "dag",
        lambda: TaskDAG(
            [ResearchTask.model_validate(t) for t in read_json(root / "configs/task_dag.json")]
        ),
    )

    def evidence_validation():
        for relative in ["evidence/evidence.jsonl", "evidence/claims.jsonl"]:
            require((root / relative).is_file(), "Required ledger missing: " + relative)
        evidence = {e.evidence_id: e for e in evidence_ledger(root).read()}
        claims = claim_ledger(root).read()
        for e in evidence.values():
            require(e.scientific_status != "DEMO", "Demo found in formal ledger")
        for claim in claims:
            require(claim.scientific_status != "DEMO", "Demo claim in formal ledger")
            require(set(claim.evidence_ids).issubset(evidence), "Unresolved claim evidence")
            if claim.status == "SUPPORTED":
                require(claim_gate(claim, evidence, {}), "Unsupported formal claim")

    check("evidence_ledger", evidence_validation)

    def novelty():
        matrix = NoveltyMatrix.load(root / "novelty/novelty_matrix.json")
        ids = {e.evidence_id for e in evidence_ledger(root).read()}
        for entry in matrix.entries:
            require(entry.scientific_status != "DEMO", "Demo entry in formal matrix")
            require(set(entry.evidence_ids).issubset(ids), "Unresolved novelty evidence")

    check("novelty_matrix", novelty)

    def hypotheses():
        items = [
            HypothesisState.model_validate(h)
            for h in read_json(root / "research_state/hypotheses.json")
        ]
        require(
            {h.hypothesis_id for h in items} == {"H-A", "H-B", "H-C"} and len(items) == 3,
            "Hypothesis family mismatch",
        )
        require(
            all(h.status == "UNVALIDATED" and h.novelty_status == "UNKNOWN" for h in items),
            "Hypothesis validation was not authorized",
        )
        require(
            set(StateStore(root).load().active_hypotheses) == {h.hypothesis_id for h in items},
            "Active hypothesis mismatch",
        )

    check("hypotheses", hypotheses)

    def registry(path):
        figures = [FigureRecord.model_validate(f) for f in read_json(path)]
        require(len({f.figure_id for f in figures}) == len(figures), "Duplicate figure IDs")
        for f in figures:
            require(
                f.scientific_status != "SCIENTIFIC_RESULT", "Phase 0 forbids scientific figures"
            )
            require(local_path(root, f.source_script).is_file(), "Figure source missing")
            for input_path in f.input_data:
                require(local_path(root, input_path).is_file(), "Figure input missing")
            if f.status == "GENERATED":
                require(bool(f.output_files), "Generated figure lacks files")
                for output in f.output_files:
                    require(local_path(root, output).is_file(), "Figure output missing")

    check("figure_registry", lambda: registry(root / "figures/registry.json"))

    def manifests():
        for path in (root / "experiments/manifests").glob("*.json"):
            manifest = load_manifest(path, root)
            require(
                manifest.scientific_status != "DEMO", "Demo manifest in formal experiment directory"
            )
            require(manifest.result.status != "COMPLETED", "Phase 0 forbids completed formal runs")

    check("experiment_manifests", manifests)
    check(
        "skills",
        lambda: SkillRegistry(
            [SkillSpec.model_validate(s) for s in read_json(root / "configs/skills_registry.json")]
        ),
    )

    def demo():
        pointer = root / "data/demo/latest.json"
        if not pointer.exists():
            require(not require_demo, "Demo has not run")
            return
        latest = read_json(pointer)
        area = local_path(root, latest["area"])
        require(
            area.is_relative_to(root.resolve() / "data/demo"), "Demo path outside isolation area"
        )
        summary = read_json(area / "summary.json")
        require(file_hash(area / "summary.json") == latest["summary_hash"], "Demo summary modified")
        require(
            summary["formal_state_unchanged"]
            and set(summary["task_statuses"].values()) == {"PASSED"},
            "Demo execution failed",
        )
        for relative, digest in summary["artifact_hashes"].items():
            require(
                file_hash(local_path(root, relative)) == digest,
                "Demo artifact modified: " + relative,
            )
        paper = PaperRecord.model_validate(read_json(area / "paper.json"))
        require(paper.scientific_status == "DEMO" and paper.doi is None, "Invalid synthetic paper")
        evidence = evidence_ledger(area).read()
        claims = claim_ledger(area).read()
        require(all(e.scientific_status == "DEMO" for e in evidence), "Demo provenance missing")
        require(
            all(not claim_gate(c, {e.evidence_id: e for e in evidence}, {}) for c in claims),
            "Demo claim passed gate",
        )
        NoveltyMatrix.load(area / "novelty.json")
        load_manifest(area / "manifest.json", root)
        TaskDAG([ResearchTask.model_validate(t) for t in read_json(area / "dag.json")])
        registry(area / "figure_registry.json")

    check("demo_artifacts", demo)
    if (root / "research/concepts/ppci_concepts.json").exists():
        from ppci_research.concept_compiler.validation import validate_concept_chain

        check("concept_to_research", lambda: validate_concept_chain(root))
    if (root / "formalization/registry/formalization.json").exists():
        from ppci_research.formalization.validation import validate_phase05

        check("phase05_formalization", lambda: validate_phase05(root))
    return {
        "status": "PASS" if all(c["status"] == "PASS" for c in checks) else "FAIL",
        "checks": checks,
    }
