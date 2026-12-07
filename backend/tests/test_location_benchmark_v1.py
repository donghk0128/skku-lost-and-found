"""The frozen benchmark stays reproducible and separate from real DB data."""

import hashlib
import json
from pathlib import Path

import pytest

from scripts.build_location_benchmark_v1 import build
from scripts.evaluate_location_benchmark import load_dataset, load_embeddings


ROOT = Path(__file__).parents[1] / "evaluation"
EXPECTED_HASHES = {
    "dev": "8722b1a2388faa668002f3dea8fa9a9950d65a1b3ec7e475d8e53d03c9c3d1d9",
    "holdout": "ba93bbc6bca3e3e4a3fb05d7f98df2ef899e6f7b5c9e95dbfb86cad41bc72af3",
}


def test_frozen_datasets_are_disjoint_and_cover_every_scenario() -> None:
    generated = build()
    all_codes = set()
    for split, expected_count in (("dev", 50), ("holdout", 30)):
        path = ROOT / f"benchmark_location_v7_{split}_v1.json"
        raw = path.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == EXPECTED_HASHES[split]
        assert json.loads(raw) == generated[split]
        data, posts = load_dataset(path)
        pairs = data["pairs"]
        assert len(pairs) == expected_count
        assert len(posts) == expected_count
        assert {pair["category_code"] for pair in pairs} == {"ELECTRONICS", "WALLET", "KEY", "OTHER"}
        assert len({pair["scenario"] for pair in pairs}) == 10
        codes = {pair["code"] for pair in pairs}
        assert not all_codes & codes
        all_codes |= codes
    assert len(all_codes) == 80


def test_embedding_snapshot_must_match_exact_fixture(tmp_path: Path) -> None:
    path = tmp_path / "vectors.json"
    path.write_text(json.dumps({
        "dataset_sha256": "wrong", "model": "example", "dimension": 2, "vectors": {},
    }), encoding="utf-8")
    with pytest.raises(ValueError, match="different dataset"):
        load_embeddings(path, EXPECTED_HASHES["dev"], {})
