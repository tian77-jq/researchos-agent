"""Small-sample utilities; assumptions and zero-variance cases are explicit."""

import numpy as np
from scipy import stats


def _array(values, minimum=1):
    array = np.asarray(values, dtype=float)
    if array.ndim != 1 or len(array) < minimum or not np.isfinite(array).all():
        raise ValueError("Expected a finite one-dimensional sample")
    return array


def mean(values):
    return float(np.mean(_array(values)))


def std(values):
    return float(np.std(_array(values, 2), ddof=1))


def confidence_interval(values, confidence=0.95):
    a = _array(values, 2)
    if not 0 < confidence < 1:
        raise ValueError("Confidence must be between 0 and 1")
    center = mean(a)
    margin = float(stats.t.ppf((1 + confidence) / 2, len(a) - 1) * stats.sem(a))
    return (center - margin, center + margin)


def bootstrap(values, seed=0, resamples=2000, confidence=0.95):
    a = _array(values, 2)
    if resamples < 2 or not 0 < confidence < 1:
        raise ValueError("Invalid bootstrap parameters")
    rng = np.random.default_rng(seed)
    means = np.array([rng.choice(a, size=len(a), replace=True).mean() for _ in range(resamples)])
    tail = (1 - confidence) / 2
    return tuple(float(x) for x in np.quantile(means, [tail, 1 - tail]))


def paired_test(left, right):
    a, b = _array(left, 2), _array(right, 2)
    if len(a) != len(b):
        raise ValueError("Paired samples must have equal length")
    delta = a - b
    if np.std(delta, ddof=1) == 0:
        return {
            "statistic": None,
            "p_value": 1.0 if np.all(delta == 0) else None,
            "status": "DEGENERATE",
        }
    test = stats.ttest_rel(a, b)
    return {"statistic": float(test.statistic), "p_value": float(test.pvalue), "status": "OK"}


def effect_size(left, right):
    a, b = _array(left, 2), _array(right, 2)
    if len(a) != len(b):
        raise ValueError("Paired samples must have equal length")
    delta = a - b
    scale = std(delta)
    return mean(delta) / scale if scale else None  # paired Cohen's dz


def aggregate_seeds(measurements):
    if len(measurements) < 2:
        raise ValueError("At least two distinct seeds required")
    values = list(measurements.values())
    return {
        "seed_count": len(measurements),
        "mean": mean(values),
        "std": std(values),
        "confidence_interval": confidence_interval(values),
    }
