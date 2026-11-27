"""Known toy difficulty, work units and deterministic outcomes; no model reasoning."""

import math
import random


def allocate(difficulty, budget, threshold):
    if (
        not 0 <= difficulty <= 1
        or not 0 <= threshold <= 1
        or not isinstance(budget, int)
        or budget < 2
    ):
        raise ValueError("Invalid toy allocation input")
    return budget if difficulty > threshold else max(1, budget // 2)


def generate_dataset(seed, count):
    rng = random.Random(seed)
    return [{"item_id": i, "difficulty": rng.random()} for i in range(count)]


def execute(dataset, config):
    rows = []
    if not dataset or len({r["item_id"] for r in dataset}) != len(dataset):
        raise ValueError("Invalid dataset IDs")
    for item in dataset:
        d = item["difficulty"]
        if not math.isfinite(d) or not 0 <= d <= 1:
            raise ValueError("Invalid difficulty")
        required = 1 + math.floor(d * config["difficulty_scale"])
        for budget in config["budgets"]:
            for method in ["fixed", "adaptive"]:
                tokens = budget if method == "fixed" else allocate(d, budget, config["threshold"])
                rows.append(
                    {
                        "item_id": item["item_id"],
                        "difficulty": d,
                        "budget": budget,
                        "method": method,
                        "tokens": tokens,
                        "correct": int(tokens >= required),
                    }
                )
    return {
        "scientific_status": "DEMO",
        "labels": [
            "DEMO",
            "SYNTHETIC",
            "NOT_A_RESEARCH_RESULT",
            "SYNTHETIC DEMO",
            "NOT SCIENTIFIC EVIDENCE",
        ],
        "equation": "correct = I[work_units >= 1+floor(difficulty*scale)]",
        "scope": "Outcomes defined by toy law; no evidence about LLM reasoning",
        "rows": rows,
    }
