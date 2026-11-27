import argparse
import importlib.util
import json
import os
import platform
import shutil
import sys
from uuid import uuid4

from ppci_research.utils import project_root


def doctor(root):
    checks = []

    def add(name, status, detail):
        checks.append({"name": name, "status": status, "detail": detail})

    add("Python", "OK" if sys.version_info >= (3, 11) else "BLOCKER", platform.python_version())
    add("project_root", "OK", str(root))
    try:
        probe = root / (".write-probe-" + str(uuid4()))
        probe.write_text("probe", encoding="utf-8")
        probe.unlink()
        add("write_permission", "OK", "Project-local write verified")
    except OSError:
        add("write_permission", "BLOCKER", "Cannot write project")
    for package in [
        "ppci_research",
        "pydantic",
        "numpy",
        "scipy",
        "matplotlib",
        "pytest",
        "mlflow",
    ]:
        available = importlib.util.find_spec(package) is not None
        add(
            package,
            "OK" if available else "OPTIONAL_MISSING" if package == "mlflow" else "BLOCKER",
            "Import discoverable" if available else "Not installed",
        )
    for command in ["dot", "pdflatex", "xelatex", "latexmk", "git"]:
        path = shutil.which(command)
        add(command, "OK" if path else "OPTIONAL_MISSING", path or "Not on process PATH")
    for directory in [
        "src",
        "tests",
        "docs",
        "research_state",
        "evidence",
        "novelty",
        "experiments",
        "benchmarks",
        "figures",
        "paper",
    ]:
        add("directory:" + directory, "OK" if (root / directory).is_dir() else "BLOCKER", directory)
    add(
        "environment",
        "OK",
        {
            "OPENAI_API_KEY": "SET_NOT_READ" if "OPENAI_API_KEY" in os.environ else "UNSET",
            "network_mode": "OFFLINE",
        },
    )
    return {
        "status": "BLOCKER" if any(c["status"] == "BLOCKER" for c in checks) else "OK",
        "checks": checks,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="PPCI Research OS — offline Phase 0")
    parser.add_argument(
        "command",
        choices=[
            "doctor",
            "validate",
            "state",
            "demo",
            "novelty",
            "evidence",
            "formalization",
            "concept",
            "experiment",
            "artifact",
        ],
    )
    parser.add_argument(
        "action", nargs="?", choices=["validate", "run", "reproduce", "verify", "trace"]
    )
    parser.add_argument("object_id", nargs="?")
    args = parser.parse_args(argv)
    root = project_root()
    try:
        if args.command == "doctor":
            output = doctor(root)
        elif args.command == "concept":
            if args.action != "validate":
                parser.error("Expected concept validate")
            from ppci_research.concept_compiler.validation import validate_concept_chain

            output = validate_concept_chain(root)
        elif args.command == "experiment":
            from ppci_research.pipelines import ReproductionPipeline

            pipeline = ReproductionPipeline(root)
            if args.action == "verify":
                output = pipeline.verify(args.object_id)
            elif args.action in {"run", "reproduce"}:
                result = pipeline.run(args.object_id, reproduce=args.action == "reproduce")
                output = {
                    k: result[k]
                    for k in ["status", "area", "run_id", "raw_result_hash", "paper_eligible"]
                }
            else:
                parser.error("Expected experiment run/reproduce/verify <id>")
        elif args.command == "artifact":
            if args.action != "trace" or not args.object_id:
                parser.error("Expected artifact trace <id>")
            from ppci_research.research_objects.registry import ArtifactRegistry

            pointer = json.loads(
                (root / "research/experiments/EXP-E001.latest.json").read_text(encoding="utf-8")
            )
            registry = ArtifactRegistry(root, pointer["area"] + "/artifacts.jsonl")
            output = {"status": "PASS", "trace": registry.trace(args.object_id)}
        elif args.command == "formalization":
            if args.action != "validate":
                parser.error("Expected validate subcommand")
            from ppci_research.formalization.validation import validate_phase05

            output = validate_phase05(root)
        elif args.command == "state":
            from ppci_research.state import StateStore

            output = StateStore(root).load().model_dump(mode="json")
        elif args.command == "demo":
            from ppci_research.demo import run_demo
            from ppci_research.validation import validate_project

            result = run_demo(root)
            validation = validate_project(root, require_demo=True)
            output = {
                "status": validation["status"],
                "area": result["area"],
                "tracking": result["tracking"],
                "validation": validation,
            }
        else:
            from ppci_research.validation import validate_project

            output = validate_project(root)
            if args.command in {"novelty", "evidence"}:
                if args.action != "validate":
                    parser.error("Expected validate subcommand")
                name = "novelty_matrix" if args.command == "novelty" else "evidence_ledger"
                selected = [c for c in output["checks"] if c["check"] == name]
                output = {"status": selected[0]["status"], "checks": selected}
        print(json.dumps(output, indent=2, ensure_ascii=True))
        return 1 if output.get("status") in {"FAIL", "BLOCKER"} else 0
    except Exception as error:
        print(
            json.dumps({"status": "FAIL", "error_type": type(error).__name__, "reason": str(error)})
        )
        return 1
