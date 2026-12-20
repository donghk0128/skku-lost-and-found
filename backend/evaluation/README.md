# Recommendation evaluation

Compare recommendation versions using fixed posts, labeled pairs, and embeddings. These CLI tools are separate from the service APIs and keep inputs, results, and experiment interpretations together.

[Backend documentation](../README.md) · [Matching module](../app/matching/README.md)

## Evaluation datasets

| File | Contents and purpose |
|---|---|
| [benchmark_v1.json](./benchmark_v1.json) | 12 pairs/24 posts; basic bidirectional benchmark |
| [benchmark_multi_location_v1.json](./benchmark_multi_location_v1.json) | 8 pairs/16 posts; multiple-location comparison |
| [benchmark_multi_location_holdout_v1.json](./benchmark_multi_location_holdout_v1.json) | 16 pairs/32 posts; additional multiple-location validation |
| [benchmark_location_v7_dev_v1.json](./benchmark_location_v7_dev_v1.json) | 50 pairs/100 posts; development set for location IDs, coordinates, floors, and rooms |
| [benchmark_location_v7_holdout_v1.json](./benchmark_location_v7_holdout_v1.json) | 30 pairs/60 posts; location-signal holdout set |
| [location_scenarios_v1.json](./location_scenarios_v1.json) | Stress cases with counterfactual additional coordinates |
| `location_v7_*_embeddings.json` | Frozen Gemini vectors and input hashes |
| `location_v7_*_hybrid_result.json` | Hybrid score results using the frozen vectors |

Posts and coordinates in these datasets are synthetic. Metrics are Recall@1, Recall@5, and MRR, computed overall and separately for lost-to-found and found-to-lost queries where available. Keep frozen inputs unchanged after viewing results; new data belongs in a separate version.

## Evaluation with frozen vectors and no database

Build the current backend image from the repository root in PowerShell. The evaluation commands read existing vector snapshots without network access and print results without overwriting result files.

```powershell
docker build -t skku-location-eval:local backend
docker run --rm --network none -e DATABASE_URL=sqlite+pysqlite:///:memory: -e JWT_SECRET_KEY=local-evaluation-secret-not-for-production skku-location-eval:local python -m scripts.evaluate_location_benchmark --dataset evaluation/benchmark_location_v7_dev_v1.json --embeddings evaluation/location_v7_dev_embeddings.json
docker run --rm --network none -e DATABASE_URL=sqlite+pysqlite:///:memory: -e JWT_SECRET_KEY=local-evaluation-secret-not-for-production skku-location-eval:local python -m scripts.evaluate_location_benchmark --dataset evaluation/benchmark_location_v7_holdout_v1.json --embeddings evaluation/location_v7_holdout_embeddings.json
```

Omit `--embeddings` to compare rule scores only. `--output` writes result JSON, so use separate paths for archived results and new runs. This tool compares the implemented v6/v7 calculations; it does not validate the full current service version's performance.

## Evaluation using a development database

Install Python 3.12 and the backend dependencies, then run from `backend/`. Seeding requires a development database, test account, and Gemini key.

```sh
python -m scripts.seed_matching_benchmark
python -m scripts.seed_matching_benchmark --apply --lost-author-id <test-account-uuid>
python -m scripts.evaluate_matching --labels evaluation/labels.csv --output evaluation/result.json
```

The first command only validates inputs. `--apply` creates posts and generates embeddings in the development database; do not target a production database. Use `--dataset` and `--labels` to separate inputs and labels for each dataset. The evaluation command itself only reads the database and does not call Gemini.

For manually created posts, label every candidate pair being compared. `1` means the same item; `0` means a different item.

```csv
source_post_id,candidate_post_id,label
<source-post-uuid>,<positive-post-uuid>,1
<source-post-uuid>,<negative-post-uuid>,0
```

`labels.csv` with real post IDs and local result files are excluded from Git. Compare results only when the dataset, labels, algorithm, and embeddings are aligned.

## Tools and interpretation

- [build_location_benchmark_v1.py](../scripts/build_location_benchmark_v1.py): Generate and validate frozen location evaluation inputs.
- [create_location_embedding_snapshot.py](../scripts/create_location_embedding_snapshot.py): Generate Gemini vector snapshots; this step calls the API.
- [evaluate_location_benchmark.py](../scripts/evaluate_location_benchmark.py): Offline comparison using fixed inputs and vectors.
- [evaluate_matching.py](../scripts/evaluate_matching.py): Compare database posts and vectors against labels.
- [evaluate_location_scenarios.py](../scripts/evaluate_location_scenarios.py): Compare using saved embedding scores and counterfactual pins.
- [Experiments](./experiments/): Version-specific hypotheses, measurements, and limitations. The [v7 report](./experiments/2026-12-07-location-signals-v7.md) documents the 80-pair dataset, vector hashes, and reproduction conditions.

Metrics from synthetic data or small cases targeting a particular hypothesis do not measure real-world return accuracy. If weights are adjusted after reviewing results, use a separate holdout dataset.
