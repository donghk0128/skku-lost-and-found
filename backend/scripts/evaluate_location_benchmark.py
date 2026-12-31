"""Compare frozen location fixtures without writing to a DB or calling Gemini.

From backend:
  python -m scripts.evaluate_location_benchmark --dataset evaluation/benchmark_location_v7_dev_v1.json --embeddings evaluation/location_v7_dev_embeddings.json --output evaluation/location_current_dev_result.json
"""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal
from math import isfinite, sqrt
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from app.matching.evaluation import ranking_metrics
from app.matching.embedding import post_text
from app.matching.ranking import ALGORITHM_VERSION, COLOR_CONFLICT_PENALTY, RULE_WEIGHT, SEMANTIC_WEIGHT
from app.matching.scoring import rule_signals
from app.posts.location_directory import is_known_location_id
from app.posts.model import Post, PostLocation
from app.users.model import User  # noqa: F401 - register Post.author relationship
from scripts.evaluate_matching import v6_rule_score

CATEGORIES = {"ELECTRONICS": 1, "WALLET": 2, "KEY": 3, "OTHER": 4}
BASELINE_METHOD = "hybrid_v6_reconstructed"
CURRENT_METHOD = ALGORITHM_VERSION.replace("-", "_")


def post_id(dataset_name: str, code: str, kind: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"{dataset_name}/{code}/{kind}")


def make_post(dataset_name: str, code: str, category: str, kind: str, data: dict) -> Post:
    start, end = datetime.fromisoformat(data["event_start_at"]), datetime.fromisoformat(data["event_end_at"])
    if start.tzinfo is None or end.tzinfo is None or start > end:
        raise ValueError(f"Invalid time range: {code}/{kind}")
    rows = data["locations"]
    if not 1 <= len(rows) <= 20:
        raise ValueError(f"Expected 1-20 locations: {code}/{kind}")
    post = Post(
        id=post_id(dataset_name, code, kind), post_type=kind,
        title=data["title"], description=data["description"],
        category_id=CATEGORIES[category], event_start_at=start, event_end_at=end,
        created_at=start.astimezone(timezone.utc),
    )
    post.locations = []
    for position, row in enumerate(rows):
        location_id = row.get("location_id")
        if location_id is not None and not is_known_location_id(location_id):
            raise ValueError(f"Unknown location ID: {location_id}")
        if not location_id and not row.get("location_text") and row.get("latitude") is None:
            raise ValueError(f"Empty location: {code}/{kind}/{position}")
        lat, lon = row.get("latitude"), row.get("longitude")
        if (lat is None) != (lon is None):
            raise ValueError(f"Incomplete coordinate: {code}/{kind}/{position}")
        post.locations.append(PostLocation(
            position=position, location_id=location_id, location_text=row.get("location_text"),
            latitude=Decimal(str(lat)) if lat is not None else None,
            longitude=Decimal(str(lon)) if lon is not None else None,
        ))
    first = post.locations[0]
    post.location_text, post.latitude, post.longitude = first.location_text, first.latitude, first.longitude
    return post


def load_dataset(path: Path) -> tuple[dict, dict[str, dict[str, Post]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    pairs = data["pairs"]
    codes = [pair["code"] for pair in pairs]
    if len(codes) != len(set(codes)) or not codes:
        raise ValueError("Dataset requires distinct, nonempty pair codes")
    posts = {}
    for pair in pairs:
        category, code = pair["category_code"], pair["code"]
        if category not in CATEGORIES:
            raise ValueError(f"Unknown category: {category}")
        posts[code] = {
            kind: make_post(data["name"], code, category, kind, pair[kind.lower()])
            for kind in ("LOST", "FOUND")
        }
    return data, posts


def load_embeddings(path: Path | None, dataset_sha256: str, posts: dict) -> tuple[str, dict[str, list[float]]]:
    if path is None:
        return "rule_only", {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("dataset_sha256") != dataset_sha256:
        raise ValueError("Embedding snapshot belongs to a different dataset")
    expected_hashes = {
        f"{code}/{kind}": hashlib.sha256(post_text(post).encode("utf-8")).hexdigest()
        for code, kinds in posts.items() for kind, post in kinds.items()
    }
    if data.get("content_sha256") != expected_hashes:
        raise ValueError("Embedding snapshot text does not match the dataset")
    vectors = data["vectors"]
    expected = {f"{code}/{kind}" for code in posts for kind in ("LOST", "FOUND")}
    if set(vectors) != expected:
        raise ValueError("Embedding snapshot must contain every post exactly once")
    dimension = data["dimension"]
    result = {}
    for code, values in vectors.items():
        if len(values) != dimension or not all(isinstance(value, (int, float)) and isfinite(value) for value in values):
            raise ValueError(f"Invalid embedding vector: {code}")
        norm = sqrt(sum(value * value for value in values))
        if norm == 0:
            raise ValueError(f"Zero embedding vector: {code}")
        result[code] = [value / norm for value in values]
    return data["model"], result


def evaluate(path: Path, embeddings_path: Path | None = None) -> dict:
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    data, posts = load_dataset(path)
    embedding_model, vectors = load_embeddings(embeddings_path, digest, posts)
    metrics_inputs = {version: {} for version in (BASELINE_METHOD, CURRENT_METHOD)}
    positives = {}
    directions = {"LOST_TO_FOUND": set(), "FOUND_TO_LOST": set()}
    scenarios = {}
    changes = []
    codes = [pair["code"] for pair in data["pairs"]]
    for pair in data["pairs"]:
        source_code = pair["code"]
        scenarios[source_code] = pair["scenario"]
        for kind, opposite, direction in (
            ("LOST", "FOUND", "LOST_TO_FOUND"),
            ("FOUND", "LOST", "FOUND_TO_LOST"),
        ):
            source = posts[source_code][kind]
            directions[direction].add(source.id)
            scores = {version: {} for version in metrics_inputs}
            for candidate_code in codes:
                candidate = posts[candidate_code][opposite]
                signals = rule_signals(source, candidate)
                semantic = None
                if vectors:
                    left, right = vectors[f"{source_code}/{kind}"], vectors[f"{candidate_code}/{opposite}"]
                    semantic = max(0.0, min(1.0, sum(a * b for a, b in zip(left, right))))
                for version, rule in (
                    (BASELINE_METHOD, v6_rule_score(source, candidate, signals)),
                    (CURRENT_METHOD, signals.ranking_score),
                ):
                    blended = rule if semantic is None else RULE_WEIGHT * rule + SEMANTIC_WEIGHT * semantic
                    scores[version][candidate.id] = max(
                        0.0, blended - (COLOR_CONFLICT_PENALTY if signals.color_conflict else 0.0)
                    )
            for version in metrics_inputs:
                ordered = sorted(
                    (posts[code][opposite] for code in codes),
                    key=lambda candidate: (
                        scores[version][candidate.id], candidate.created_at, str(candidate.id),
                    ),
                    reverse=True,
                )
                metrics_inputs[version][source.id] = [candidate.id for candidate in ordered]
            positives[source.id] = {posts[source_code][opposite].id}
            before = metrics_inputs[BASELINE_METHOD][source.id].index(posts[source_code][opposite].id) + 1
            after = metrics_inputs[CURRENT_METHOD][source.id].index(posts[source_code][opposite].id) + 1
            changes.append({
                "source": source_code, "direction": direction, "scenario": pair["scenario"],
                "reconstructed_v6_rank": before, "current_rank": after,
            })
    return {
        "dataset": data["name"],
        "algorithm_version": ALGORITHM_VERSION,
        "comparison_note": "The v6 baseline reconstructs location scoring using current shared signals; it is not an exact historical replay.",
        "embedding_snapshot_sha256": hashlib.sha256(embeddings_path.read_bytes()).hexdigest() if embeddings_path else None,
        "dataset_sha256": digest,
        "embedding_mode": embedding_model,
        "pair_count": len(codes),
        "query_count": len(positives),
        "candidate_count_per_query": len(codes),
        "metrics": {version: ranking_metrics(ranks, positives) for version, ranks in metrics_inputs.items()},
        "metrics_by_direction": {
            direction: {
                version: ranking_metrics(
                    {source_id: ranking for source_id, ranking in ranks.items() if source_id in source_ids}, positives
                )
                for version, ranks in metrics_inputs.items()
            }
            for direction, source_ids in directions.items()
        },
        "rank_changes": [row for row in changes if row["reconstructed_v6_rank"] != row["current_rank"]],
        "scenario_counts": {name: sum(row["scenario"] == name for row in data["pairs"]) for name in sorted(set(scenarios.values()))},
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--embeddings", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = evaluate(args.dataset, args.embeddings)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        # Never overwrite an archived result (or another evaluation run).
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key != "rank_changes"}, ensure_ascii=False, indent=2))
    print(f"Rank changes: {len(result['rank_changes'])}/{result['query_count']}")


if __name__ == "__main__":
    main()
