"""Snapshot creation resumes safely and the evaluator checks text provenance."""

import json
from pathlib import Path

import pytest

from app.matching.ranking import ALGORITHM_VERSION
from scripts.create_location_embedding_snapshot import create
from scripts.evaluate_location_benchmark import evaluate


def tiny_dataset(path: Path) -> None:
    entry = {
        "title": "검은 지갑", "description": "학생증이 들어 있습니다",
        "locations": [{"location_id": "hssc_central_library", "location_text": "3층", "latitude": None, "longitude": None}],
        "event_start_at": "2026-12-01T10:00:00+09:00",
        "event_end_at": "2026-12-01T11:00:00+09:00",
    }
    path.write_text(json.dumps({
        "name": "tiny-snapshot-test", "pairs": [{
            "code": "A", "category_code": "WALLET", "scenario": "id_only",
            "lost": entry, "found": {**entry, "title": "지갑 주웠어요"},
        }],
    }), encoding="utf-8")


def test_snapshot_requires_key_without_network(tmp_path: Path, monkeypatch) -> None:
    dataset = tmp_path / "dataset.json"
    tiny_dataset(dataset)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="not configured"):
        create(dataset, tmp_path / "vectors.json")


def test_snapshot_resumes_and_evaluator_accepts_same_text(tmp_path: Path, monkeypatch) -> None:
    dataset, output = tmp_path / "dataset.json", tmp_path / "vectors.json"
    tiny_dataset(dataset)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")
    calls = []

    def fake_embed(text: str, key: str, timeout_seconds: float) -> list[float]:
        calls.append(text)
        return [1.0] + [0.0] * 767

    monkeypatch.setattr("scripts.create_location_embedding_snapshot.embed_text", fake_embed)
    assert create(dataset, output, max_new=1)["completed"] == 1
    assert create(dataset, output)["completed"] == 2
    assert len(calls) == 2
    result = evaluate(dataset, output)
    assert result["embedding_mode"] == "gemini-embedding-001"
    assert result["query_count"] == 2
    assert result["algorithm_version"] == ALGORITHM_VERSION
    assert set(result["metrics"]) == {"hybrid_v6_reconstructed", ALGORITHM_VERSION.replace("-", "_")}
    assert "embedding_snapshot_sha256" in result
    assert "not an exact historical replay" in result["comparison_note"]

    data = json.loads(output.read_text(encoding="utf-8"))
    data["content_sha256"]["A/FOUND"] = "wrong"
    output.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="text does not match"):
        evaluate(dataset, output)
