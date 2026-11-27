"""Reproducible vector/raster plot exports; Phase 0 permits synthetic data only."""

import os
from pathlib import Path

from ppci_research.config import load_section
from ppci_research.utils import project_root

os.environ.setdefault("MPLCONFIGDIR", str(project_root() / ".cache/matplotlib"))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

WATERMARK = "Synthetic demo — not a research result"


def _plot(data, root, name, x, y, xlabel, ylabel, kind="line", watermark=WATERMARK):
    if data.get("scientific_status") != "DEMO" or not {
        "DEMO",
        "SYNTHETIC",
        "NOT_A_RESEARCH_RESULT",
    }.issubset(data.get("labels", [])):
        raise ValueError("Phase 0 plot requires synthetic provenance")
    settings = load_section("visualization")["visualization"]
    rows = data["rows"]
    if not rows:
        raise ValueError("Empty plot data")
    with plt.rc_context(
        {
            "font.family": settings["font_family"],
            "font.size": 10,
            "pdf.fonttype": 42,
            "svg.fonttype": "none",
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    ):
        fig, ax = plt.subplots(figsize=(6.8, 4.3))
        for method in sorted({r["method"] for r in rows}):
            values = sorted([r for r in rows if r["method"] == method], key=lambda r: r[x])
            xs, ys = [r[x] for r in values], [r[y] for r in values]
            if any(isinstance(v, (float, int)) and not np.isfinite(v) for v in xs + ys):
                raise ValueError("Nonfinite plot data")
            if kind == "bar":
                ax.bar([f"{method}: {v}" for v in xs], ys, label=method, alpha=0.85)
            else:
                ax.plot(xs, ys, marker="o", linewidth=1.5, label=method)
        ax.set(xlabel=xlabel, ylabel=ylabel)
        ax.grid(axis="y", alpha=0.2)
        ax.legend(frameon=False)
        fig.text(0.5, 0.025, watermark, ha="center", fontsize=9, color="#7a3030")
        fig.tight_layout(rect=(0, 0.07, 1, 1))
        outputs = []
        for extension in settings["formats"]:
            if extension not in {"png", "svg", "pdf"}:
                raise ValueError("Unsupported figure format")
            path = Path(root) / f"figures/{extension}/{name}.{extension}"
            path.parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(
                path, dpi=settings["dpi"], metadata={"Creator": "PPCI Phase 0 synthetic demo"}
            )
            outputs.append(str(path.relative_to(root).as_posix()))
        plt.close(fig)
    return outputs


def plot_accuracy_vs_tokens(data, root):
    return _plot(
        data,
        root,
        "accuracy_vs_tokens",
        "tokens",
        "accuracy",
        "Synthetic token budget",
        "Synthetic accuracy",
    )


def plot_accuracy_vs_latency(data, root):
    return _plot(
        data,
        root,
        "accuracy_vs_latency",
        "latency",
        "accuracy",
        "Synthetic latency (ms)",
        "Synthetic accuracy",
    )


def pareto_frontier(rows):
    """Minimize tokens and maximize accuracy; preserve all nondominated rows."""
    return [
        r
        for r in rows
        if not any(
            s["tokens"] <= r["tokens"]
            and s["accuracy"] >= r["accuracy"]
            and (s["tokens"] < r["tokens"] or s["accuracy"] > r["accuracy"])
            for s in rows
        )
    ]


def plot_pareto_frontier(data, root):
    return _plot(
        {**data, "rows": pareto_frontier(data["rows"])},
        root,
        "pareto_frontier",
        "tokens",
        "accuracy",
        "Synthetic token budget (minimize)",
        "Synthetic accuracy (maximize)",
    )


def plot_ablation(data, root):
    return _plot(
        data,
        root,
        "ablation",
        "variant",
        "accuracy",
        "Synthetic variant",
        "Synthetic accuracy",
        "bar",
    )


def plot_scaling_curve(data, root):
    return _plot(
        data,
        root,
        "scaling_curve",
        "scale",
        "accuracy",
        "Synthetic compute units",
        "Synthetic accuracy",
    )


def plot_operator_usage(data, root):
    return _plot(
        data,
        root,
        "operator_usage",
        "operator",
        "usage",
        "Conceptual operator",
        "Synthetic count",
        "bar",
    )


def plot_conflict_depth_relation(data, root):
    return _plot(
        data,
        root,
        "conflict_depth_relation",
        "conflict",
        "depth",
        "Synthetic conflict signal",
        "Synthetic depth",
    )
