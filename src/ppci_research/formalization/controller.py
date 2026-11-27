"""Executable equation reference on supplied scores. Never claims to solve natural-language NLI."""

from dataclasses import dataclass

import numpy as np


def distribution(value):
    p = np.asarray(value, dtype=float)
    if (
        p.ndim != 1
        or len(p) < 2
        or not np.isfinite(p).all()
        or (p < 0).any()
        or not np.isclose(p.sum(), 1, atol=1e-8, rtol=0)
    ):
        raise ValueError("Expected normalized finite distribution over shared answer labels")
    return p


def entropy(p):
    p = distribution(p)
    positive = p[p > 0]
    return float(-np.sum(positive * np.log2(positive)))


def prediction_conflict(p, q):
    """EQ-JS: base-2 Jensen-Shannon divergence; disagreement, not semantic contradiction."""
    p, q = distribution(p), distribution(q)
    if p.shape != q.shape:
        raise ValueError("Shared answer label space required")
    return float(np.clip(entropy((p + q) / 2) - (entropy(p) + entropy(q)) / 2, 0, 1))


def individual_uncertainty(probabilities):
    rows = np.asarray(probabilities, dtype=float)
    if rows.ndim != 2 or rows.shape[0] < 2:
        raise ValueError("At least two hypothesis predictions required")
    return float(np.mean([entropy(p) for p in rows]) / np.log2(rows.shape[1]))


def representation_disagreement(left, right):
    a, b = np.asarray(left, dtype=float), np.asarray(right, dtype=float)
    if (
        a.ndim != 1
        or a.shape != b.shape
        or not np.isfinite(a).all()
        or not np.isfinite(b).all()
        or np.linalg.norm(a) == 0
        or np.linalg.norm(b) == 0
    ):
        raise ValueError("Finite nonzero vectors with equal shape required")
    return float(np.clip((1 - np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))) / 2, 0, 1))


def evidence_conflict(directional_nli):
    """EQ-C: symmetric mean of frozen calibrated directional NLI contradiction probabilities."""
    scores = np.asarray(directional_nli, dtype=float)
    if (
        scores.ndim != 2
        or scores.shape[0] != scores.shape[1]
        or len(scores) < 2
        or not np.isfinite(scores).all()
        or ((scores < 0) | (scores > 1)).any()
    ):
        raise ValueError("Expected K x K calibrated NLI scores in [0,1], K>=2")
    conflict = (scores + scores.T) / 2
    np.fill_diagonal(conflict, 0)
    return conflict


def residual_conflict(initial_conflict, certificates):
    """EQ-RESIDUAL: fixed edge bank; score reduction cannot erase an unresolved edge."""
    conflict = evidence_conflict(initial_conflict)
    certificates = np.asarray(certificates)
    if (
        certificates.dtype != bool
        or certificates.shape != conflict.shape
        or not np.array_equal(certificates, certificates.T)
    ):
        raise ValueError("Symmetric Boolean certificate mask required")
    return conflict * (~certificates)


def resolution_proxy(support_winner, refute_loser, evidence_ids, checker_valid, threshold=0.8):
    values = [support_winner, refute_loser, threshold]
    if not all(np.isfinite(v) and 0 <= v <= 1 for v in values):
        raise ValueError("Invalid certificate probabilities")
    return bool(checker_valid and evidence_ids and min(support_winner, refute_loser) >= threshold)


def select_principal(residuals, gain, costs, budget, token_price=0.001, epsilon=0.2):
    """EQ-SELECT: maximize predicted net task-quality gain over eligible edge/operator pairs."""
    residuals, gain, costs = map(lambda x: np.asarray(x, dtype=float), (residuals, gain, costs))
    if (
        residuals.ndim != 1
        or gain.ndim != 2
        or gain.shape[0] != len(residuals)
        or costs.shape != gain.shape
    ):
        raise ValueError("Expected residuals [P], gain/cost [P,O]")
    if (
        not all(np.isfinite(a).all() for a in [residuals, gain, costs])
        or ((residuals < 0) | (residuals > 1)).any()
        or (costs <= 0).any()
        or (costs != np.floor(costs)).any()
        or (np.abs(gain) > 1).any()
    ):
        raise ValueError("Invalid finite scores or positive costs")
    if (
        not np.isfinite(budget)
        or budget < 0
        or token_price < 0
        or not np.isfinite(token_price)
        or not 0 <= epsilon <= 1
    ):
        raise ValueError("Invalid budget or threshold")
    valid = (residuals[:, None] > epsilon) & (costs <= budget)
    net = gain - token_price * costs
    if not valid.any():
        return None
    scores = np.where(valid, net, -np.inf)
    # Stable tie: row-major pair ID followed by operator index.
    flat = int(np.argmax(scores))
    edge, operator = np.unravel_index(flat, scores.shape)
    if scores[edge, operator] <= 0:
        return None
    return {"edge": int(edge), "operator": int(operator), "net_gain": float(scores[edge, operator])}


def route_operator(logits, allowed):
    logits = np.asarray(logits, dtype=float)
    allowed = np.asarray(allowed, dtype=bool)
    if (
        logits.ndim != 1
        or logits.shape != allowed.shape
        or not np.isfinite(logits).all()
        or not allowed.any()
    ):
        raise ValueError("Finite masked operator logits required")
    return int(np.argmax(np.where(allowed, logits, -np.inf)))


def halt(
    residuals, verifier, best_net_gain, budget, coverage=True, epsilon=0.2, verifier_threshold=0.8
):
    residuals = np.asarray(residuals, dtype=float)
    if (
        residuals.ndim != 1
        or not np.isfinite(residuals).all()
        or ((residuals < 0) | (residuals > 1)).any()
    ):
        raise ValueError("Invalid residuals")
    if (
        not np.isfinite([verifier, best_net_gain, budget, epsilon, verifier_threshold]).all()
        or not 0 <= verifier <= 1
        or budget < 0
        or not 0 <= epsilon <= 1
        or not 0 <= verifier_threshold <= 1
    ):
        raise ValueError("Invalid stopping inputs")
    if not coverage:
        return "ABSTAIN_INSUFFICIENT_HYPOTHESES"
    resolved = float(residuals.max(initial=0)) <= epsilon
    if resolved and verifier >= verifier_threshold and best_net_gain <= 0:
        return "ANSWER_PROXY_VERIFIED"
    if budget <= 0:
        return "ABSTAIN_BUDGET"
    if best_net_gain <= 0:
        return "ABSTAIN_STALLED"
    return "CONTINUE"


def resolution_evaluation(proxy_resolved, answer_correct, evidence_consistent, calibrated):
    """EQ-EVAL: evaluation-only correctness; forbidden as an inference input."""
    return bool(proxy_resolved and answer_correct and evidence_consistent and calibrated)


def debit_budget(budget, actual_tokens):
    if (
        not isinstance(budget, int)
        or not isinstance(actual_tokens, int)
        or budget < 0
        or actual_tokens <= 0
        or actual_tokens > budget
    ):
        raise ValueError("Positive integer cost must fit remaining reserved budget")
    return budget - actual_tokens


@dataclass(frozen=True)
class OperatorRequest:
    operator: str
    hypothesis_ids: tuple[str, str]
    evidence_ids: tuple[str, ...]
    max_total_tokens: int


class OperatorAdapter:
    def execute(self, request: OperatorRequest) -> dict:
        raise NotImplementedError("Future local model adapter; no model is loaded in Phase 0.5")
