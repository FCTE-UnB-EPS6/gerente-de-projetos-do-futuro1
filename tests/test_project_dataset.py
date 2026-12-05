import csv
import io
from collections import Counter
from itertools import islice

import pytest

from gpf.project_dataset import (
    PROJECT_COLUMNS,
    generate_projects,
    load_anchors,
    write_projects_csv,
)


def test_anchors_map_to_valid_source_groups() -> None:
    anchors = load_anchors()
    assert len(anchors) == 463
    assert len({a.group_id for a in anchors}) == len(anchors)
    assert len({a.sector for a in anchors}) == 11
    assert min(a.approval_date.year for a in anchors) == 2004
    assert max(a.approval_date.year for a in anchors) == 2023
    assert all(5 <= a.duration_months <= 121 and a.commitment_usd > 0 for a in anchors)


def test_dataset_has_fifty_thousand_scenarios_and_labels_use_final_values_only() -> None:
    rows = list(generate_projects())
    assert len(rows) == 50_000
    assert len({row["project_id"] for row in rows}) == 50_000
    assert len({row["group_id"] for row in rows}) == 463
    assert Counter(row["unhealthy"] for row in rows) == {0: 26_893, 1: 23_107}
    for row in rows:
        assert row["data_origin"] == "semissintetico"
        budget, plan = (float(str(row[key])) for key in ("budget_usd", "planned_months"))
        current_cost, current_delay = (
            float(str(row[key])) for key in ("cost_variance_pct", "schedule_delay_pct")
        )
        actual_cost, actual_months, defects = (
            float(str(row[key])) for key in ("actual_cost_usd", "actual_months", "final_defect_rate_pct")
        )
        assert 10_000 <= budget <= 1e10
        assert 1 <= plan <= 240
        assert 20 <= float(str(row["checkpoint_pct"])) <= 80
        assert -60 <= current_cost <= 150
        assert -60 <= current_delay <= 150
        assert row["unhealthy"] == int(
            round(actual_cost * 100) * 100 > round(budget * 100) * 110
            or round(actual_months * 100) * 100 > round(plan * 100) * 115
            or defects > 8
        )


def test_csv_and_seed_reproduce_scenarios() -> None:
    sample = list(islice(generate_projects(seed=81), 3))
    assert sample == list(generate_projects(3, seed=81))
    assert sample != list(generate_projects(3, seed=82))
    out = io.StringIO()
    write_projects_csv(out, 3, seed=81)
    readback = csv.DictReader(io.StringIO(out.getvalue()))
    assert readback.fieldnames == list(PROJECT_COLUMNS)
    assert list(readback) == [{key: str(value) for key, value in row.items()} for row in sample]
    with pytest.raises(ValueError, match="pelo menos"):
        list(generate_projects(0))
