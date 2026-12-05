"""Reproducible health benchmark. Training is offline; serving never fits a model."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from statistics import fmean
from typing import Any, TypedDict

from gpf.project_dataset import (
    COST_THRESHOLD_PCT,
    DEFAULT_COUNT,
    DEFAULT_SEED,
    DEFECT_THRESHOLD_PCT,
    SCHEDULE_THRESHOLD_PCT,
    generate_projects,
)

DATA_DIR = Path(__file__).resolve().parent / "insights_data"
BENCHMARK = DATA_DIR / "benchmark.json"
SEED = DEFAULT_SEED
ROWS = DEFAULT_COUNT
FEATURES = {
    "budget_usd": "Orçamento de referência (escala logarítmica)",
    "planned_months": "Duração planejada",
    "checkpoint_pct": "Avanço no ponto de controle",
    "cost_variance_pct": "Desvio de custo",
    "schedule_delay_pct": "Atraso no cronograma",
    "defect_rate_pct": "Entregas com defeitos",
    "rework_pct": "Retrabalho",
}
EXAMPLE = dict(
    budget_usd=10_000_000,
    planned_months=36,
    checkpoint_pct=50,
    cost_variance_pct=4,
    schedule_delay_pct=7,
    defect_rate_pct=4,
    rework_pct=9,
)
LIMITS = dict(
    cost_overrun_pct=COST_THRESHOLD_PCT,
    schedule_overrun_pct=SCHEDULE_THRESHOLD_PCT,
    final_defect_rate_pct=DEFECT_THRESHOLD_PCT,
)
SOURCE = "Banco Mundial · Projects & Operations"
SOURCE_URL = "https://datacatalog.worldbank.org/search/dataset/0037800/world-bank-projects-operations"
Row = dict[str, str | int | float]
Vector = tuple[float, ...]
Sample = tuple[Vector, int]


class Contribution(TypedDict):
    feature: str
    label: str
    effect: float


def vector(row: Row | dict[str, float]) -> Vector:
    return tuple(math.log10(float(row[key])) if key == "budget_usd" else float(row[key]) for key in FEATURES)


def sigmoid(value: float) -> float:
    return 1 / (1 + math.exp(-max(-40, min(40, value))))


def dot(left: Vector | list[float], right: Vector | list[float]) -> float:
    return sum(x * y for x, y in zip(left, right, strict=True))


def scale(raw: Vector, mean: list[float], deviation: list[float]) -> Vector:
    return tuple((x - m) / s for x, m, s in zip(raw, mean, deviation, strict=True))


def split_time(rows: list[Row]) -> tuple[list[Row], list[Row], list[Row], int, int]:
    """Assign whole years before observing labels; all clones stay with their anchor."""
    counts = Counter(int(row["approval_year"]) for row in rows)
    years = sorted(counts)
    if len(years) < 3:
        raise ValueError("A divisão temporal exige três ou mais anos distintos.")
    cumulative = []
    total = 0
    for year in years:
        total += counts[year]
        cumulative.append(total)
    first, second = min(
        ((i, j) for i in range(len(years) - 2) for j in range(i + 1, len(years) - 1)),
        key=lambda cut: abs(cumulative[cut[0]] / total - 0.6) + abs(cumulative[cut[1]] / total - 0.8),
    )
    train_year, validation_year = years[first], years[second]
    buckets: tuple[list[Row], list[Row], list[Row]] = ([], [], [])
    for row in rows:
        year = int(row["approval_year"])
        buckets[0 if year <= train_year else 1 if year <= validation_year else 2].append(row)
    groups = [{r["group_id"] for r in bucket} for bucket in buckets]
    if any(groups[i] & groups[j] for i, j in ((0, 1), (0, 2), (1, 2))):
        raise ValueError("Um grupo de origem foi compartilhado entre partições.")
    return (*buckets, train_year, validation_year)


def fit_logistic(samples: list[Sample]) -> dict[str, Any]:
    columns = list(zip(*(x for x, _ in samples), strict=True))
    mean = [fmean(column) for column in columns]
    deviation = [
        math.sqrt(fmean((x - m) ** 2 for x in col)) or 1 for col, m in zip(columns, mean, strict=True)
    ]
    data = [(scale(x, mean, deviation), label) for x, label in samples]
    size = len(data)
    weight = [0.0] * len(mean)
    pos = (sum(label for _, label in data) + 0.5) / (size + 1)
    bias = math.log(pos / (1 - pos))
    for _ in range(36):
        gradient = [0.0] * len(weight)
        db = 0.0
        for x, y in data:
            err = sigmoid(bias + dot(weight, x)) - y
            db += err
            for i, val in enumerate(x):
                gradient[i] += err * val
        bias -= 0.32 * db / size
        for i, grad in enumerate(gradient):
            weight[i] -= 0.32 * (grad / size + 0.016 * weight[i])
    return {"bias": bias, "weight": weight, "mean": mean, "deviation": deviation}


def fit_tree(data: list[Sample], depth: int = 4, min_leaf: int = 100) -> dict[str, Any]:
    n = len(data)
    positives = sum(y for _, y in data)
    leaf = {"probability": (positives + 1) / (n + 2)}
    if depth == 0 or n < 2 * min_leaf or positives in (0, n):
        return leaf
    best_loss = positives * (n - positives) / n
    best: tuple[int, float, list[Sample], int] | None = None
    for feature in range(len(FEATURES)):
        ordered = sorted(data, key=lambda row: row[0][feature])
        left_pos = 0
        for i, (x, y) in enumerate(ordered, 1):
            left_pos += y
            if i < min_leaf or n - i < min_leaf or x[feature] == ordered[i][0][feature]:
                continue
            right_pos = positives - left_pos
            loss = left_pos * (i - left_pos) / i + right_pos * (n - i - right_pos) / (n - i)
            if best_loss - loss > 1e-9:
                best_loss = loss
                best = (feature, (x[feature] + ordered[i][0][feature]) / 2, ordered, i)
    if best is None:
        return leaf
    feature, threshold, ordered, i = best
    return {
        "feature": feature,
        "threshold": threshold,
        "left": fit_tree(ordered[:i], depth - 1, min_leaf),
        "right": fit_tree(ordered[i:], depth - 1, min_leaf),
    }


def tree_score(x: Vector, model: dict[str, Any]) -> float:
    while "probability" not in model:
        model = model["left"] if x[model["feature"]] <= model["threshold"] else model["right"]
    return float(model["probability"])


def linear_effects(x: Vector, model: dict[str, Any]) -> list[float]:
    scaled = scale(x, model["mean"], model["deviation"])
    return [w * v for w, v in zip(model["weight"], scaled, strict=True)]


def rule(x: Vector) -> float:
    """Simple untrained comparison score, not a calibrated probability."""
    return (sum((x[3] > 8, x[4] > 10, x[5] > 6, x[6] > 16)) + 0.5) / 5


def confusion(labels: list[int], scores: list[float], threshold: float) -> dict[str, int]:
    c = {"tp": 0, "tn": 0, "fp": 0, "fn": 0}
    for y, s in zip(labels, scores, strict=True):
        c[("t" if y == (s >= threshold) else "f") + ("p" if s >= threshold else "n")] += 1
    return c


def ratio(a: int, b: int) -> float:
    return a / b if b else 0.0


def rates(c: dict[str, int]) -> tuple[float, float, float]:
    recall = ratio(c["tp"], c["tp"] + c["fn"])
    specificity = ratio(c["tn"], c["tn"] + c["fp"])
    return (recall + specificity) / 2, ratio(c["tp"], c["tp"] + c["fp"]), recall


def auc(labels: list[int], scores: list[float]) -> float | None:
    """Mann-Whitney statistic; a tied pair contributes one half."""
    pos, neg = sum(labels), len(labels) - sum(labels)
    if not pos or not neg:
        return None
    groups: dict[float, list[int]] = {}
    for y, s in zip(labels, scores, strict=True):
        groups.setdefault(s, [0, 0])[y] += 1
    lower_neg, wins = 0, 0.0
    for s in sorted(groups):
        n, p = groups[s]
        wins += p * (lower_neg + n / 2)
        lower_neg += n
    return wins / (pos * neg)


def calibrate(labels: list[int], scores: list[float]) -> list[dict[str, int | float]]:
    bins: list[list[tuple[int, float]]] = [[] for _ in range(8)]
    for y, s in zip(labels, scores, strict=True):
        bins[min(7, int(8 * s))].append((y, s))
    return [
        {
            "count": len(b),
            "predicted": round(fmean(s for _, s in b), 5),
            "observed": round(fmean(y for y, _ in b), 5),
        }
        for b in bins
        if b
    ]


def compare(
    identifier: str,
    label: str,
    validation: list[Sample],
    test: list[Sample],
    score: Callable[[Vector], float],
) -> tuple[dict[str, Any], list[dict[str, int | float]]]:
    val_labels = [y for _, y in validation]
    val_scores = [float(score(x)) for x, _ in validation]
    # Threshold selection is fully separated from the held-out test.
    threshold = max(
        (i / 40 for i in range(2, 39)),
        key=lambda t: (rates(confusion(val_labels, val_scores, t))[0], -abs(t - 0.5)),
    )
    labels = [y for _, y in test]
    scores = [float(score(x)) for x, _ in test]
    c = confusion(labels, scores, threshold)
    balanced, precision, recall = rates(c)
    roc = auc(labels, scores)
    metrics = {
        "id": identifier,
        "label": label,
        "auc": round(roc, 5) if roc is not None else None,
        "balanced_accuracy": round(balanced, 5),
        "precision": round(precision, 5),
        "recall": round(recall, 5),
        "f1": round(2 * precision * recall / (precision + recall), 5) if precision + recall else 0.0,
        # The rule produces a ranking score, not a probability. Comparing its Brier would mislead.
        "brier": None
        if identifier == "rule"
        else round(fmean((y - s) ** 2 for y, s in zip(labels, scores, strict=True)), 5),
        "threshold": threshold,
        "confusion": c,
    }
    return metrics, calibrate(labels, scores)


def summaries(rows: list[Row]) -> list[dict[str, str | int | float]]:
    sectors: dict[str, list[Row]] = {}
    for row in rows:
        sectors.setdefault(str(row["sector"]), []).append(row)
    return [
        {
            "sector": sector,
            "count": len(group),
            "unhealthy_rate": round(fmean(int(r["unhealthy"]) for r in group), 5),
            "cost_rate": round(fmean(int(r["cost_breach"]) for r in group), 5),
            "schedule_rate": round(fmean(int(r["schedule_breach"]) for r in group), 5),
            "quality_rate": round(fmean(int(r["quality_breach"]) for r in group), 5),
        }
        for sector, group in sorted(sectors.items())
    ]


def build_benchmark(count: int = ROWS, seed: int = SEED) -> dict[str, Any]:
    rows = list(generate_projects(count=count, seed=seed))
    train, validating, testing, train_year, val_year = split_time(rows)
    tr, val, te = ([(vector(r), int(r["unhealthy"])) for r in part] for part in (train, validating, testing))
    log = fit_logistic(tr)
    tree = fit_tree(tr)
    log_m, calibration = compare(
        "logistic",
        "Regressão logística",
        val,
        te,
        lambda x: sigmoid(log["bias"] + sum(linear_effects(x, log))),
    )
    tree_m, _ = compare("tree", "Árvore de decisão", val, te, lambda x: tree_score(x, tree))
    rule_m, _ = compare("rule", "Regra de referência", val, te, rule)
    limits = {}
    for key in FEATURES:
        ordered = sorted(float(row[key]) for row in train)
        limits[key] = [ordered[int(0.01 * (len(ordered) - 1))], ordered[int(0.99 * (len(ordered) - 1))]]
    dataset = {
        "rows": len(rows),
        "anchors": len({r["group_id"] for r in rows}),
        "source_name": SOURCE,
        "source_url": SOURCE_URL,
        "seed": seed,
        "split": {
            "train": len(train),
            "validation": len(validating),
            "test": len(testing),
            "train_through": train_year,
            "validation_through": val_year,
            "test_from": min(int(r["approval_year"]) for r in testing),
            "train_groups": len({r["group_id"] for r in train}),
            "validation_groups": len({r["group_id"] for r in validating}),
            "test_groups": len({r["group_id"] for r in testing}),
        },
        "thresholds": LIMITS,
    }
    return {
        "summary": {
            "dataset": dataset,
            "metrics": [log_m, tree_m, rule_m],
            "segments": summaries(testing),
            "calibration": calibration,
            "recommended_model": "logistic",
            "example": EXAMPLE,
        },
        "model": {"logistic": log, "tree": tree, "ranges": limits, "threshold": log_m["threshold"]},
    }


@lru_cache(maxsize=1)
def benchmark() -> dict[str, Any]:
    with BENCHMARK.open(encoding="utf-8") as file:
        return dict(json.load(file))


def estimate(row: dict[str, float]) -> dict[str, Any]:
    model = benchmark()["model"]
    contributions = linear_effects(vector(row), model["logistic"])
    probability = sigmoid(model["logistic"]["bias"] + sum(contributions))
    effects: list[Contribution] = [
        {"feature": key, "label": label, "effect": round(effect, 5)}
        for (key, label), effect in zip(FEATURES.items(), contributions, strict=True)
    ]
    effects.sort(key=lambda row: abs(row["effect"]), reverse=True)
    warnings = [
        "Estimativa experimental em dados semissintéticos. "
        "Não validada em projetos reais; exige julgamento humano."
    ]
    outside = [
        label
        for key, label in FEATURES.items()
        if not model["ranges"][key][0] <= row[key] <= model["ranges"][key][1]
    ]
    if outside:
        warnings.append(
            "Fora da faixa central de treino: " + ", ".join(outside) + ". Interprete com cautela."
        )
    return {
        "probability": round(probability, 5),
        "threshold": model["threshold"],
        "elevated": probability >= model["threshold"],
        "contributions": effects,
        "warnings": warnings,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=BENCHMARK)
    output = parser.parse_args().output
    output.write_text(json.dumps(build_benchmark(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
