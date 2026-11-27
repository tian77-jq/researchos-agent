import shutil
import subprocess
from pathlib import Path

SOURCES = {
    "research_os_architecture": """digraph ResearchOS {
graph [rankdir=TB, bgcolor="white", label="PPCI Research OS — Phase 0 infrastructure", labelloc=t];
node [shape=box, style="rounded", fontname="Arial", color="#384454"];
edge [color="#64748b"];
Director [label="Research Director / Manager"];
DAG [label="Deterministic Task DAG"];
Agents [label="Specialist Agents / Offline Mocks"];
Gates [label="Novelty / Reproduction / Claim Gates"];
State [label="Research State Machine"];
Artifacts [label="Artifacts / Evidence Ledger / Manifests"];
Reviewer [label="Adversarial Reviewer"];
Director -> DAG -> Agents -> Gates -> State -> Artifacts;
State -> Reviewer [label="review"];
Reviewer -> Director [label="new iteration / new DAG", style=dashed];
}""",
    "ppci_concept": """digraph Concept {
graph [rankdir=LR, bgcolor="white", label="PPCI — CONCEPTUAL / UNVALIDATED", labelloc=t];
node [shape=box, fontname="Arial", color="#384454"];
Input -> Encoder -> ConflictEstimator -> CognitiveOperatorRouter -> ReasoningState -> AdaptiveHaltGate -> Decoder;
ConflictEstimator [label="Conflict Estimator"];
CognitiveOperatorRouter [label="Cognitive Operator Router"];
ReasoningState [label="Reasoning State"];
AdaptiveHaltGate [label="Adaptive Halt Gate"];
}""",
}


def render_architecture(root):
    root = Path(root)
    dot = shutil.which("dot")
    results = []
    for name, source in SOURCES.items():
        path = root / f"figures/source/{name}.dot"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
        outputs = []
        if dot:
            for extension in ("svg", "pdf", "png"):
                target = root / f"figures/{extension}/{name}.{extension}"
                target.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run(
                    [dot, f"-T{extension}", str(path), "-o", str(target)], check=True, timeout=60
                )
                outputs.append(target.relative_to(root).as_posix())
        results.append(
            {
                "name": name,
                "source": path.relative_to(root).as_posix(),
                "outputs": outputs,
                "status": "OK" if dot else "OPTIONAL_MISSING",
            }
        )
    return results
