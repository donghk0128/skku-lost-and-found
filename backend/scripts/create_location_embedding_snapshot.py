"""Create a resumable Gemini embedding snapshot for a frozen location benchmark.

The API key is read only from GEMINI_API_KEY; it is never written to the snapshot.
Run from backend:
  python -m scripts.create_location_embedding_snapshot --dataset evaluation/benchmark_location_v7_dev_v1.json --output evaluation/location_v7_dev_embeddings.json
"""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

from app.matching.embedding import DIMENSIONS, MODEL, EmbeddingError, embed_text, post_text
from scripts.evaluate_location_benchmark import load_dataset


def snapshot_metadata(dataset_path: Path) -> tuple[dict, dict[str, str]]:
    data, posts = load_dataset(dataset_path)
    content = {
        f"{code}/{kind}": post_text(post)
        for code, kinds in posts.items() for kind, post in kinds.items()
    }
    hashes = {
        key: hashlib.sha256(text.encode("utf-8")).hexdigest()
        for key, text in content.items()
    }
    metadata = {
        "dataset_sha256": hashlib.sha256(dataset_path.read_bytes()).hexdigest(),
        "model": MODEL,
        "dimension": DIMENSIONS,
        "content_sha256": hashes,
    }
    return metadata, content


def create(dataset_path: Path, output_path: Path, max_new: int | None = None) -> dict:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise ValueError("GEMINI_API_KEY is not configured")
    metadata, content = snapshot_metadata(dataset_path)
    if output_path.exists():
        snapshot = json.loads(output_path.read_text(encoding="utf-8"))
        if {name: snapshot.get(name) for name in metadata} != metadata:
            raise ValueError("Existing snapshot metadata differs; refusing to mix datasets or models")
        if not set(snapshot["vectors"]).issubset(content):
            raise ValueError("Existing snapshot contains an unknown post")
    else:
        snapshot = {**metadata, "vectors": {}}
    new_count = 0
    for code, text in content.items():
        if code in snapshot["vectors"]:
            continue
        if max_new is not None and new_count >= max_new:
            break
        for attempt in range(3):
            try:
                vector = embed_text(text, key, timeout_seconds=30)
                break
            except EmbeddingError:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
        snapshot["vectors"][code] = vector
        new_count += 1
        output_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = output_path.with_suffix(output_path.suffix + ".tmp")
        temporary.write_text(json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        temporary.replace(output_path)
        print(f"Embedded {len(snapshot['vectors'])}/{len(content)} posts", flush=True)
    return {
        "model": MODEL,
        "dataset_sha256": metadata["dataset_sha256"],
        "completed": len(snapshot["vectors"]),
        "expected": len(content),
        "new_this_run": new_count,
        "output": str(output_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-new", type=int)
    args = parser.parse_args()
    print(json.dumps(create(args.dataset, args.output, args.max_new), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
