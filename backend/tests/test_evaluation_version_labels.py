"""Evaluation exports distinguish the current service scoring from legacy comparisons."""

import csv
from pathlib import Path
from types import SimpleNamespace

from app.matching.ranking import ALGORITHM_VERSION
from scripts import evaluate_matching, evaluate_location_signals_offline


def test_behavioral_cases_use_current_version_label() -> None:
    result = evaluate_location_signals_offline.evaluate()
    assert result["algorithm_version"] == ALGORITHM_VERSION
    assert "current_recall_at_1" in result
    assert "v7_recall_at_1" not in result
    assert all("current_positive_rank" in row for row in result["cases"])


def test_database_evaluator_labels_current_score_without_database(tmp_path: Path, monkeypatch) -> None:
    make_post = evaluate_location_signals_offline.make_post
    rows = [("hssc_central_library", "3층", None, None)]
    source, candidate = make_post("LOST", 1, rows), make_post("FOUND", 2, rows)
    source.status = candidate.status = "OPEN"
    posts = {source.id: source, candidate.id: candidate}

    class FakeSession:
        def __init__(self, engine):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def get_bind(self):
            return SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

        def get(self, model, post_id):
            return posts[post_id]

    monkeypatch.setattr(evaluate_matching, "Session", FakeSession)
    monkeypatch.setattr(evaluate_matching.MatchingRepository, "cosine_similarities", lambda *args: {candidate.id: 0.8})
    labels = tmp_path / "labels.csv"
    with labels.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["source_post_id", "candidate_post_id", "label"])
        writer.writerow([source.id, candidate.id, 1])

    result = evaluate_matching.evaluate(labels)
    current = ALGORITHM_VERSION.replace("-", "_")
    assert result["algorithm_version"] == ALGORITHM_VERSION
    assert current in result["metrics"]
    assert "hybrid_v6_reconstructed" in result["metrics"]
    assert "hybrid_v7" not in result["metrics"]
    assert current in result["pairs"][0]["variant_scores"]
    assert current in result["pairs"][0]["ranks"]
    assert current in result["scoring"]
