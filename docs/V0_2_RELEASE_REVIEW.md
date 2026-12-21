# YieldOps v0.2 release review

## Status

Ready for owner review. The native Anthropic integration passed live streaming and nonstreaming structured smoke tests on Claude Haiku 4.5. The first nonstreaming request succeeded at the provider but failed the original prompt-only JSON equality check. Its response body was not retained. The separately authorized nonstreaming schema request passed.

## Live evidence

| Measurement | Initial nonstreaming | Streaming schema | Nonstreaming schema |
|---|---:|---:|---:|
| Input tokens | 21 | 189 | 189 |
| Output tokens | 19 | 8 | 8 |
| End to end latency | 676.92 ms | 1021.37 ms | 879.93 ms |
| Time to first text token | unavailable | 935.38 ms | unavailable |
| Estimated cost | $0.000116 | $0.000229 | $0.000229 |
| Structured validation | failed | passed | passed |

The streaming response had a text block and end_turn stop reason. Strict Pydantic validation and stream assembly passed. Provider usage, timing and cost calculation were verified. SQLite contains all three requests with the experiment ID v02-cloud-benchmark. Prometheus request, token, cost and latency counter values matched the streaming telemetry. The private synthetic capture was independently validated locally and is excluded from publication.

The three requests used $0.000574 in estimated token charges at the [published standard rates](https://platform.claude.com/docs/en/models/haiku-4-5/overview). The persistent ledger preserves two original attempts and $0.002713 in reservations, plus a separately authorized third attempt with $0.001472 reserved against its $0.005 cap. Combined reservations are $0.004185 against the original $0.05 ceiling. These reservations are not billed costs. Actual invoices were not checked.

## Scope and limitations

These are integration smoke tests. It provides no statistically meaningful performance estimate. Other models, production load, provider billing reconciliation and cross-process spending enforcement remain unverified. No additional requests are authorized under the existing ledger.

## Changes for review

The native adapter supports explicit schema configuration, records content block types and uses strict local validation. Diagnostics exclude response values. The benchmark checks each measurement independently and compares Prometheus counter deltas with telemetry. Optional synthetic capture is private and disabled by default. The original benchmark ledger remains exhausted. The separate nonstreaming authorization has also been consumed.

The release includes source, tests and documentation. The .cloud-smoke directory, private capture, local environment and ledger are excluded. Historical evidence remains in the local workspace. The release excludes local credentials and private captures.
