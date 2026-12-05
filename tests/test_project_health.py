import csv
import io
from collections import Counter

import pytest
from fastapi.testclient import TestClient

from gpf.api.main import app
from gpf.project_health import (
    EXAMPLE,
    auc,
    benchmark,
    calibrate,
    confusion,
    fit_logistic,
    fit_tree,
    tree_score,
)

client = TestClient(app)


def test_auc_ties_and_empty_classes() -> None:
    assert auc([0, 1], [0.3, 0.7]) == 1
    assert auc([0, 1], [0.7, 0.3]) == 0
    assert auc([0, 1], [0.7, 0.7]) == 0.5
    assert auc([1, 1], [0.7, 0.9]) is None
    assert confusion([0, 0, 1, 1], [0.2, 0.5, 0.3, 0.6], 0.5) == {"tn": 1, "tp": 1, "fn": 1, "fp": 1}
    assert calibrate([0, 1], [0.52, 0.54]) == [{"count": 2, "observed": 0.5, "predicted": 0.53}]


def test_benchmark_route_has_a_complete_holdout() -> None:
    response = client.get("/insights/summary")
    assert response.status_code == 200
    report = response.json()
    dataset = report["dataset"]
    split = dataset["split"]
    assert dataset["rows"] == split["train"] + split["validation"] + split["test"] == 50_000
    assert dataset["anchors"] == split["train_groups"] + split["validation_groups"] + split["test_groups"]
    assert split["train_through"] < split["validation_through"] < split["test_from"]
    assert sum(s["count"] for s in report["segments"]) == split["test"]
    assert sum(s["count"] for s in report["calibration"]) == split["test"]
    assert {m["id"] for m in report["metrics"]} == {"logistic", "tree", "rule"}
    for model in report["metrics"]:
        assert sum(model["confusion"].values()) == split["test"]
        assert 0 <= model["auc"] <= 1
    assert "model" not in report


def test_experiment_cannot_change_data_and_rejects_future_outcomes() -> None:
    base_result = client.post("/insights/predict", json=EXAMPLE).json()
    scenario = {**EXAMPLE, "cost_variance_pct": 30, "schedule_delay_pct": 35, "defect_rate_pct": 12}
    adverse = client.post("/insights/predict", json=scenario).json()
    assert base_result["probability"] < adverse["probability"] <= 1
    assert len(base_result["contributions"]) == len(EXAMPLE)
    assert any("Não validada" in message for message in adverse["warnings"])
    outside = client.post("/insights/predict", json={**EXAMPLE, "defect_rate_pct": 99}).json()
    assert any("Fora da faixa" in message for message in outside["warnings"])
    assert client.post("/insights/predict", json={**EXAMPLE, "final_defect_rate_pct": 3}).status_code == 422
    assert client.post("/insights/predict", json={**EXAMPLE, "probability": 20}).status_code == 422
    assert client.post("/insights/predict", json={**EXAMPLE, "checkpoint_pct": 99}).status_code == 422


def test_full_download_is_the_same_corpus_as_the_benchmark() -> None:
    response = client.get("/insights/dataset.csv")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"].startswith("attachment;")
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == len({r["project_id"] for r in rows}) == 50_000
    assert set(Counter(r["unhealthy"] for r in rows)) == {"0", "1"}
    assert len({r["group_id"] for r in rows}) == benchmark()["summary"]["dataset"]["anchors"]


def test_dashboard_and_static_assets() -> None:
    page = client.get("/saude")
    assert page.status_code == 200
    assert "Saúde dos projetos" in page.text
    assert "script-src 'self'" in page.headers["content-security-policy"]
    for name in ("insights.js", "insights.css"):
        assert client.get(f"/assets/{name}").status_code == 200


def test_both_learning_algorithms_fit_a_separable_sample() -> None:
    rows = [((float(i), 0.0, 0.0, 0.0, 0.0, 0.0, 0.0), int(i >= 10)) for i in range(20)]
    log = fit_logistic(rows)
    assert log["weight"][0] > 0
    assert log["weight"][1:] == pytest.approx([0] * 6)
    tree = fit_tree(rows, depth=3, min_leaf=2)
    assert tree_score(rows[-1][0], tree) > tree_score(rows[0][0], tree)


def test_benchmark_is_reproducible_from_the_packaged_snapshot() -> None:
    from gpf.project_health import build_benchmark

    calculated = build_benchmark()
    assert calculated["summary"] == benchmark()["summary"]
    assert calculated["model"]["logistic"]["weight"] == pytest.approx(
        benchmark()["model"]["logistic"]["weight"]
    )
