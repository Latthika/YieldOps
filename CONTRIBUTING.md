# Repository contributions

Keep source, tests, configuration, technical documentation and reproducible evidence in the repository. Keep personal notes, credentials, raw private captures, local databases and model weights outside it.

Maintain the private release allowlist outside the repository. Before opening a pull request, compare the staged file list and hashes against that inventory and review the diff. Run `python3 scripts/check_publication.py` to check tracked files for common hazards. The check is a supplement to manual review. Check that every added artifact has a public technical purpose and that benchmark claims link to evidence. Run the locked test suite, Ruff, wheel smoke and documentation link checks. Use a dedicated branch and require CI before merging.

Do not run paid studies from CI. Provider calls require a separately authorized budget and persistent request ledger. Preserve historical results and label simulated, measured and estimated values.
