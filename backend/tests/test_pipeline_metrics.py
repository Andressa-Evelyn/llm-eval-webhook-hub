"""Teste da métrica de negócio custom (etapa 8.2): Counter rotulado por status,
incrementado dentro de run_pipeline. Reaproveita a amostra fixa da etapa 4.4
(tests/fixtures/dolly_sample.json) pra exercitar os três status possíveis."""

import json
from pathlib import Path

import pytest
from prometheus_client import REGISTRY

from app.evaluation.pipeline import run_pipeline
from app.schemas.evaluation import EvaluationWebhookPayload

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "dolly_sample.json"


def _load_samples() -> list[dict]:
    with FIXTURE_PATH.open(encoding="utf-8") as f:
        return json.load(f)["samples"]


def _sample_for_status(status: str) -> dict:
    return next(sample for sample in _load_samples() if sample["expected_status"] == status)


def _counter_value(status: str) -> float:
    return REGISTRY.get_sample_value("evaluation_status_total", {"status": status}) or 0.0


@pytest.mark.parametrize("status", ["aprovado", "revisar", "reprovado"])
def test_run_pipeline_increments_counter_for_its_own_status(status: str):
    sample = _sample_for_status(status)
    payload = EvaluationWebhookPayload(
        prompt=sample["prompt"],
        reference=sample["reference"],
        model_response=sample["model_response"],
        model_name="dolly-sample-fixture",
        latency_ms=500,
    )

    before = _counter_value(status)
    result = run_pipeline(payload)
    after = _counter_value(status)

    assert result.classification.status == status
    assert after == before + 1
