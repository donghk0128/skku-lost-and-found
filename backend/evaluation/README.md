# Recommendation evaluation

Compare recommendation versions using fixed posts, labeled pairs, and embeddings. These CLI tools are separate from the service APIs and keep inputs, results, and experiment interpretations together.

[Backend documentation](../README.md) · [Matching module](../app/matching/README.md)

## Version history and evaluation scope

The final service uses `hybrid-v8` (English expressions and Korean/English dashboard support, [PR #78](https://github.com/donghk0128/skku-lost-and-found/pull/78)). [PR #74](https://github.com/donghk0128/skku-lost-and-found/pull/74) introduced v7 and its fixed datasets; the final integration is [PR #90](https://github.com/donghk0128/skku-lost-and-found/pull/90).

The dated experiment reports are historical records, not the current deployment status. Their results and frozen inputs are retained unchanged. The latest [v8 report](./experiments/2026-12-11-english-demo-v8.md) records the final matching changes and their validation scope. The v7 snapshots must not be interpreted as v8 results.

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
| `location_v7_*_hybrid_result.json` | Archived v7 hybrid score results using the frozen vectors |
| `location_v8_*_hybrid_result.json` | 2026-12-31 v8 recheck on the same frozen inputs; separate from the v7 archive |

Posts and coordinates in these datasets are synthetic. Metrics are Recall@1, Recall@5, and MRR, computed overall and separately for lost-to-found and found-to-lost queries where available. Keep frozen inputs unchanged after viewing results; new data belongs in a separate version.

## Evaluation with frozen vectors and no database

Build the current backend image from the repository root in PowerShell. The evaluation commands read existing vector snapshots without network access and print results without overwriting result files. The current method is labeled from the service's `ALGORITHM_VERSION` (for example, `hybrid_v8`). The baseline `hybrid_v6_reconstructed` reconstructs v6 location scoring using the current shared signals; it is not an exact v6 execution.

```powershell
docker build -t skku-location-eval:local backend
docker run --rm --network none -e DATABASE_URL=sqlite+pysqlite:///:memory: -e JWT_SECRET_KEY=local-evaluation-secret-not-for-production skku-location-eval:local python -m scripts.evaluate_location_benchmark --dataset evaluation/benchmark_location_v7_dev_v1.json --embeddings evaluation/location_v7_dev_embeddings.json
docker run --rm --network none -e DATABASE_URL=sqlite+pysqlite:///:memory: -e JWT_SECRET_KEY=local-evaluation-secret-not-for-production skku-location-eval:local python -m scripts.evaluate_location_benchmark --dataset evaluation/benchmark_location_v7_holdout_v1.json --embeddings evaluation/location_v7_holdout_embeddings.json
```

Omit `--embeddings` to compare rule scores only. `--output` writes result JSON to a new file and refuses to overwrite an existing file. Use a new name (for example, `evaluation/location_v8_dev_result.json`). The result includes the service algorithm version and, where applicable, the embedding snapshot SHA-256. This compares the current scoring logic against a reconstructed baseline on fixed synthetic candidates; it does not validate the full service or real-user accuracy.

For an exact historical v7 replay, use the pinned v7 commit and commands in the [v7 report](./experiments/2026-12-07-location-signals-v7.md#고정-입력과-재실행). Do not run the current branch and label its output as v7.

## Evaluation using a development database

Install Python 3.12 and the backend dependencies, then run from `backend/`. Seeding requires a development database, test account, and Gemini key.

```sh
python -m scripts.seed_matching_benchmark
python -m scripts.seed_matching_benchmark --apply --lost-author-id <test-account-uuid>
python -m scripts.evaluate_matching --labels evaluation/labels.csv --output evaluation/result.json
```

The first command only validates inputs. `--apply` creates posts and generates embeddings in the development database; do not target a production database. Use `--dataset` and `--labels` to separate inputs and labels for each dataset. The evaluation command itself only reads the database and does not call Gemini. Its current score uses the same version label as the service. Legacy comparison formulas reuse current shared signals and are approximations rather than exact historical implementations.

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
