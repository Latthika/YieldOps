# Synthetic Model Quality Baseline

- Model: `mlx-community/Qwen2.5-0.5B-Instruct-4bit`
- Dataset: `datasets/synthetic/classification_quality_eval.jsonl` (24 synthetic labeled examples)
- Accuracy: 0.167 (4/24)
- Macro F1: 0.122
- Invalid labels: 2; request failures: 0

## Per-class accuracy

| Class | Accuracy |
|---|---:|
| account_access | 0.500 |
| billing | 0.000 |
| general | 0.167 |
| technical_support | 0.000 |

## Confusion matrix

Rows are expected labels; columns are parsed predictions.

| Expected \ Predicted | account_access | billing | general | technical_support | invalid |
|---|---:|---:|---:|---:|---:|
| account_access | 3 | 0 | 2 | 0 | 1 |
| billing | 2 | 0 | 4 | 0 | 0 |
| general | 4 | 0 | 1 | 0 | 1 |
| technical_support | 1 | 0 | 5 | 0 | 0 |

## Limits

- Small synthetic dataset; accuracy is not a real-world quality estimate.
- A single deterministic decoding configuration; no human review or safety evaluation.
- Exact-label parsing treats explanations with multiple labels as invalid.
