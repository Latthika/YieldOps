# v0.3 offline review

## Evidence

The branch starts at the published v0.2.0 merge commit `7b4c13628c46ddc82eb9470257bfe7898a156833`. The baseline suite passed 262 tests with 3 PostgreSQL tests skipped. The final suite passed 281 tests with a temporary PostgreSQL server and local loopback access. Ruff lint and formatting passed on source, tests and scripts. The lockfile check resolved 98 packages. No remote CI was run for this branch.

E0 and E1 were evaluated on 1,969 development examples. E1 accuracy was 0.8812 and macro-F1 0.8797. The paired E1 minus E0 accuracy interval was 0.8466 to 0.8781. The E1 sequential P95 was about 0.19 ms on this host.

On the same balanced 77-example development subset E1 got 67 correct and E2 got 15 correct. E2 had 17 invalid outputs and zero transport failures in the successful run. Its P95 was about 112 ms, mean TTFT 39.8 ms, and local server usage was 41,105 input and 565 output tokens. The paired E1 minus E2 interval was 55.8 to 77.9 percentage points. These are exploratory measurements with different timing boundaries and a small balanced sample.

Two earlier local attempts failed due to endpoint and offline model lookup issues. A strict plain-text parser subsequently rejected singleton JSON arrays. Their reports remain in the results directory. The first failed endpoint report used a 30-second placeholder for latency. Protocol 1.1 records the parser change before any held-out evaluation.

## Scope and limitations

E3 has not been downloaded or run. E4 has made zero requests. E5 routing logic has synthetic tests, and no cloud quality or savings claim is possible. The official test split is unscored. The proposed live plan requires approval. No cloud resources were created. No publishing or merging was performed.

The local server was stopped after each run. The study used the already cached pinned Qwen snapshot. Local hardware and energy cost are unmeasured. The proposed 7B model is a feasibility candidate, with peak memory unverified.

## Review checklist

The staged diff is against v0.2.0. Raw dataset files, model weights, caches, databases and credentials are excluded. The staged file list and added lines were checked for common credential patterns and private machine paths. This is a limited pattern scan and does not guarantee absence of secrets. Review the full diff before any publication.

The standalone patch is `../yieldops-v0.3-review.patch` relative to the repository. Regenerate it with `git diff --cached --binary v0.2.0` after staging reviewed changes. No publication is authorized.
