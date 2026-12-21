# Structured validation investigation

## Evidence and cause

The saved live report in .cloud-smoke/results-20261221T030618Z.json records a successful Anthropic request, end_turn, 21 input tokens and 19 output tokens. The response body was not retained. The exact reason the equality check failed cannot be recovered from this report.

The original benchmark prompted for JSON and compared json.loads(output) with a dictionary. It sent no output_config schema and performed no Pydantic validation. The provider adapter concatenated text blocks from the Messages response. A code defect was the absence of schema constrained generation and useful failure diagnostics. The evidence does not establish whether the original text was malformed, had a different value or shape, or included other text. The recorded end_turn argues against a max_tokens stop. No evidence establishes incorrect block extraction.

The official [structured outputs guide](https://platform.claude.com/docs/en/build-with-claude/structured-outputs) specifies output_config.format with type json_schema and text content blocks. The [schema rules](https://platform.claude.com/docs/en/build-with-claude/structured-outputs/schema-rules) list the object, required, const and additionalProperties features used here. The [model page](https://platform.claude.com/docs/en/models/haiku-4-5/overview) identifies the pinned Haiku model. The [stop reason guide](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons) describes truncation and refusal. Compatibility with the exact account and model remains subject to a live request.

## Prometheus finding

The old benchmark recorded the request in its local metrics object before computing validation. Its final metrics_verified flag was also gated on all results being validated, so the saved false does not prove a missing metric. The original report did not preserve rendered metrics. The revised check records persistence and metric verification independently and checks request, input, output and estimated cost series. Offline tests verify their values and presence.

## Changes

The benchmark sends a strict Pydantic generated JSON schema in output_config.format. Local validation rejects invalid JSON, duplicate keys, nonstandard constants, wrong types, missing and extra fields. Diagnostics contain fixed field names, type names, stop reason and content block types. The optional synthetic capture flag writes only the fixed benchmark response into a private directory with exclusive file creation. It is disabled by default.

## Live plan

The existing ledger records one attempted request and a USD 0.001241 reservation against USD 0.05. The first measured estimate was USD 0.000116. Preserve the original report and ledger. One further request is the maximum under the original authorization. Propose one streaming request with the same structured schema, no retries, at most 32 output tokens. This can verify streaming JSON, assembly, TTFT, usage, cost, storage and metrics in one request. It cannot retrospectively establish nonstreaming schema compliance. A separate nonstreaming schema request would require new authorization beyond the original two request limit.

The revised reservation includes the schema size and a conservative framing allowance. The command requires the existing ledger and stops if its attempt count is not one. No paid call was made during this investigation.

## Verification

The offline suite passed 263 tests with isolated PostgreSQL. Ruff lint and formatting passed. Tests use mocked Anthropic responses and temporary local storage. No live schema or streaming result is available yet.
