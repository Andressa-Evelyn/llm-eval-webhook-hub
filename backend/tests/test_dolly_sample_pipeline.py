"""Testes de métricas (etapa 4.4): roda a pipeline de avaliação contra uma
amostra fixa de pares instruction/response do dataset público Dolly 15k (ver
tests/fixtures/dolly_sample.json), com model_response escrito à mão pra cobrir
os três status. Serve de guarda-chuva contra regressão silenciosa nos
thresholds/heurísticas da etapa 2 — se um ajuste futuro mudar o comportamento
nesses casos razoavelmente realistas, o teste aponta exatamente qual."""

import json
from pathlib import Path

import pytest

from app.evaluation.pipeline import run_pipeline
from app.schemas.evaluation import EvaluationWebhookPayload

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "dolly_sample.json"


def _load_samples() -> list[dict]:
    with FIXTURE_PATH.open(encoding="utf-8") as f:
        return json.load(f)["samples"]


SAMPLES = _load_samples()


@pytest.mark.parametrize("sample", SAMPLES, ids=[sample["id"] for sample in SAMPLES])
def test_pipeline_matches_expected_status(sample: dict):
    payload = EvaluationWebhookPayload(
        prompt=sample["prompt"],
        reference=sample["reference"],
        model_response=sample["model_response"],
        model_name="dolly-sample-fixture",
        latency_ms=500,
    )

    result = run_pipeline(payload)

    assert result.classification.status == sample["expected_status"], result.classification.reason


def test_fixture_covers_all_three_statuses():
    statuses = {sample["expected_status"] for sample in SAMPLES}

    assert statuses == {"aprovado", "revisar", "reprovado"}
