# v0.3 component audit

Starting point is the annotated v0.2.0 tag at 7b4c13628c46ddc82eb9470257bfe7898a156833. The separate milestone branch preserves the release history and all historical experiment reports.

| Existing component | Reuse and gap |
| --- | --- |
| evaluation/classification.py | Fixed-label accuracy, macro-F1 and confusion matrix reused. Its four-label parser is unsuitable for BANKING77, so this study uses exact label matching. |
| evaluation/task_metrics.py and task_sweep.py | Existing extraction, QA, summarization and sweep scoring remain unchanged. Their synthetic tasks do not establish intent quality. |
| evaluation/paired_routing.py and optimizer/routing.py | Existing paired outcomes, cost gates and human review remain. New confidence routing adds sequential fallback latency, failure accounting and paired bootstrap intervals. |
| inference/openai_compatible.py | Existing streaming MLX boundary for E2 and proposed E3. The existing cached 0.5B snapshot was run on 77 development examples via loopback MLX. A proposed 7B model was not downloaded or run. |
| inference/anthropic.py | Existing native provider, pricing and bounded retry setting. E4 requires explicit authorization and zero retries. |
| telemetry/store.py and prometheus.py | Existing SQLite and Prometheus telemetry remain. Study adapter stores measured provider metadata and uses experiment IDs; local experimental runs need their own measured adapter evidence. |
| agents/workflow.py and service.py | Existing LangGraph policy approval, checkpoints and single-use decisions remain. No autonomous execution or new agent is introduced. |
| optimizer/task_comparison.py | Existing acceptance limits and provenance checks remain. Representative dataset protocol and development-only baseline fill the quality gap. |
| Experiment artifacts | Historical synthetic, local MLX and v0.2 live smoke evidence retained. None is a BANKING77 held-out result. |

The new ledger reserves before a request and blocks uncertain attempts after interruption. It stores sanitized labels and telemetry identifiers. It is a foundation for an authorized runner, not authorization to execute one. Existing human approval remains required for action.
