"""Local read-only project health laboratory and synthetic CSV export."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterator
from typing import Any

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from gpf.project_dataset import generate_projects
from gpf.project_health import ROWS, SEED, benchmark, estimate

router = APIRouter(prefix="/insights", tags=["Laboratório de saúde"])


class ProjectSignals(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    budget_usd: float = Field(ge=10_000, le=10_000_000_000)
    planned_months: float = Field(ge=1, le=240)
    checkpoint_pct: float = Field(ge=20, le=80)
    cost_variance_pct: float = Field(ge=-60, le=150)
    schedule_delay_pct: float = Field(ge=-60, le=150)
    defect_rate_pct: float = Field(ge=0, le=100)
    rework_pct: float = Field(ge=0, le=100)


@router.get("/summary")
def project_health_summary() -> dict[str, Any]:
    """Offline benchmark and breakdowns, not operational portfolio statistics."""
    return dict(benchmark()["summary"])


@router.post("/predict")
def predict_project_health(payload: ProjectSignals) -> dict[str, Any]:
    """Score one scenario without persisting it or recalibrating the model."""
    return estimate(payload.model_dump())


def project_export(count: int, seed: int) -> Iterator[str]:
    records = iter(generate_projects(count=count, seed=seed))
    first = next(records)
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(first), lineterminator="\n")
    writer.writeheader()
    writer.writerow(first)
    for i, row in enumerate(records, 2):
        writer.writerow(row)
        if i % 512 == 0:
            yield buffer.getvalue()
            buffer.seek(0)
            buffer.truncate(0)
    if buffer.tell():
        yield buffer.getvalue()


@router.get("/dataset.csv")
def download_project_dataset() -> StreamingResponse:
    """Download the full reproducible dataset; no network source is queried by this request."""
    return StreamingResponse(
        project_export(ROWS, SEED),
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="gpf-50000-projetos-semissinteticos.csv"',
            "X-Content-Type-Options": "nosniff",
        },
    )
