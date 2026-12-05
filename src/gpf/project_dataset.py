"""Offline generator for reproducible, explicitly semi-synthetic GPF projects."""

from __future__ import annotations

import argparse
import csv
import math
import random
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path
from typing import TextIO

DATA_DIR = Path(__file__).resolve().parent / "insights_data"
DEFAULT_COUNT = 50_000
DEFAULT_SEED = 20261205
COST_THRESHOLD_PCT = 10
SCHEDULE_THRESHOLD_PCT = 15
DEFECT_THRESHOLD_PCT = 8
PROJECT_COLUMNS = (
    "project_id",
    "group_id",
    "sector",
    "approval_year",
    "budget_usd",
    "planned_months",
    "checkpoint_pct",
    "cost_variance_pct",
    "schedule_delay_pct",
    "defect_rate_pct",
    "rework_pct",
    "actual_cost_usd",
    "actual_months",
    "final_defect_rate_pct",
    "cost_breach",
    "schedule_breach",
    "quality_breach",
    "unhealthy",
    "data_origin",
)
type ProjectRow = dict[str, str | int | float]


@dataclass(frozen=True, slots=True)
class ProjectAnchor:
    group_id: str
    sector: str
    commitment_usd: int
    approval_date: date
    closing_date: date

    @property
    def duration_months(self) -> float:
        return (self.closing_date - self.approval_date).days / (365.2425 / 12)


@cache
def load_anchors() -> tuple[ProjectAnchor, ...]:
    with (DATA_DIR / "anchors.csv").open(encoding="utf-8", newline="") as source:
        anchors = tuple(
            ProjectAnchor(
                row["group_id"],
                row["sector"],
                int(row["commitment_usd"]),
                date.fromisoformat(row["approval_date"]),
                date.fromisoformat(row["closing_date"]),
            )
            for row in csv.DictReader(source)
        )
    if not anchors or len({anchor.group_id for anchor in anchors}) != len(anchors):
        raise ValueError("O instantâneo não contém projetos válidos e únicos.")
    return anchors


def _bounded(value: float, lower: float, upper: float) -> float:
    return round(max(lower, min(upper, value)), 2)


def generate_projects(count: int = DEFAULT_COUNT, seed: int = DEFAULT_SEED) -> Iterator[ProjectRow]:
    """Yield independent simulated units; the same source anchor defines a split group."""
    if count < 1:
        raise ValueError("A massa deve ter pelo menos um cenário.")
    anchors = load_anchors()
    rng = random.Random(seed)  # noqa: S311 — deterministic experiment, not security randomness
    group_difficulty = {anchor.group_id: rng.gauss(0, 0.35) for anchor in anchors}

    for i in range(count):
        # Cycling uniformly preserves source groups; no simulated row is an observed Bank operation.
        anchor = anchors[i % len(anchors)]
        budget = _bounded(anchor.commitment_usd * rng.lognormvariate(0, 0.18), 10_000, 1e10)
        plan = _bounded(anchor.duration_months * rng.lognormvariate(0, 0.14), 1, 240)
        checkpoint = rng.randint(20, 80)
        maturity = checkpoint / 100
        scale = 0.10 * math.log10(budget / 50_000_000) + 0.003 * (plan - 55)
        common = group_difficulty[anchor.group_id] + scale + rng.gauss(0, 0.82)
        cost = 0.79 * common + rng.gauss(0, 0.65)
        schedule = 0.78 * common + rng.gauss(0, 0.69)
        quality = 0.66 * common + rng.gauss(0, 0.75)

        visibility = 0.60 + 0.52 * maturity
        observed_cost = _bounded(2.0 + 12 * visibility * cost + rng.gauss(0, 7 - 3 * maturity), -60, 150)
        observed_delay = _bounded(3.0 + 15 * visibility * schedule + rng.gauss(0, 8 - 3 * maturity), -60, 150)
        observed_defects = _bounded(4.0 + 4.0 * visibility * quality + rng.gauss(0, 2.2 - maturity), 0, 100)
        observed_rework = _bounded(6.0 + 3.1 * quality + 1.5 * schedule + rng.gauss(0, 2.3), 0, 100)

        # Unobserved post-checkpoint events make these outcomes probabilistic, not copied labels.
        late_event = rng.random()
        shock = rng.uniform(0.7, 1.9) if late_event < 0.08 else 0.0
        correction = rng.uniform(0.4, 1.3) if 0.08 <= late_event < 0.25 else 0.0
        final_cost_pct = _bounded(
            2
            + 10.5 * cost
            + 2.4 * schedule
            + 11 * shock
            - 6 * correction
            + rng.gauss(0, 8.0 - 3.2 * maturity),
            -55,
            180,
        )
        final_delay_pct = _bounded(
            3
            + 14.0 * schedule
            + 2.0 * quality
            + 14 * shock
            - 8 * correction
            + rng.gauss(0, 9.0 - 3.5 * maturity),
            -55,
            180,
        )
        final_defects = _bounded(
            4.0
            + 4.0 * quality
            + 0.7 * schedule
            + 3.0 * shock
            - 1.5 * correction
            + rng.gauss(0, 2.5 - 0.7 * maturity),
            0,
            100,
        )
        actual_cost = round(budget * (1 + final_cost_pct / 100), 2)
        actual_months = round(plan * (1 + final_delay_pct / 100), 2)
        # Compare the stored two-decimal observations exactly, including threshold ties.
        cost_breach = int(round(actual_cost * 100) * 100 > round(budget * 100) * (100 + COST_THRESHOLD_PCT))
        schedule_breach = int(
            round(actual_months * 100) * 100 > round(plan * 100) * (100 + SCHEDULE_THRESHOLD_PCT)
        )
        quality_breach = int(final_defects > DEFECT_THRESHOLD_PCT)
        yield {
            "project_id": f"SIM-{i + 1:05d}",
            "group_id": anchor.group_id,
            "sector": anchor.sector,
            "approval_year": anchor.approval_date.year,
            "budget_usd": budget,
            "planned_months": plan,
            "checkpoint_pct": checkpoint,
            "cost_variance_pct": observed_cost,
            "schedule_delay_pct": observed_delay,
            "defect_rate_pct": observed_defects,
            "rework_pct": observed_rework,
            "actual_cost_usd": actual_cost,
            "actual_months": actual_months,
            "final_defect_rate_pct": final_defects,
            "cost_breach": cost_breach,
            "schedule_breach": schedule_breach,
            "quality_breach": quality_breach,
            "unhealthy": max(cost_breach, schedule_breach, quality_breach),
            "data_origin": "semissintetico",
        }


def write_projects_csv(output: TextIO, count: int = DEFAULT_COUNT, seed: int = DEFAULT_SEED) -> None:
    writer = csv.DictWriter(output, PROJECT_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(generate_projects(count, seed))


def main() -> None:
    parser = argparse.ArgumentParser(description="Exporta o conjunto semi-sintético do GPF em CSV.")
    parser.add_argument(
        "--output", type=Path, required=True, help="Caminho de um novo CSV (não sobrescreve)."
    )
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("--count deve ser positivo")
    with args.output.open("x", encoding="utf-8", newline="") as output:
        write_projects_csv(output, args.count, args.seed)


if __name__ == "__main__":
    main()
