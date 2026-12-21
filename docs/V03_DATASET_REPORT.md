# Dataset selection

BANKING77 is the selected English online-banking intent workload. The [original repository](https://github.com/PolyAI-LDN/task-specific-datasets) provides train and test CSV files and the [publisher dataset card](https://huggingface.co/datasets/PolyAI/banking77) states CC BY 4.0. Cite Casanueva et al., *Efficient Intent Detection with Dual Sentence Encoders* (2020), [paper](https://arxiv.org/abs/2003.04807). Attribute PolyAI and indicate our split and deduplication when sharing derived data. Raw data is cached locally and excluded from Git.

| Candidate | Scope and official splits | License and considerations |
| --- | --- | --- |
| BANKING77 | 77 intents, 10,003 train and 3,080 test | CC BY 4.0 on publisher card. Fine-grained banking distinctions suit supervised text classifiers and label-only LLMs. Narrow domain and English only. |
| CLINC150 | 150 in-scope intents, 100/20/30 per class for train/dev/test, plus 100/100/1,000 out-of-scope examples | [Publisher repository](https://github.com/clinc/oos-eval) includes CC BY 3.0. Better for out-of-scope detection, which would require separate rejection metrics. More categories increase prompt size. |

Both are public benchmarks and may have appeared in model pretraining. No evidence establishes whether any given checkpoint saw them. Results cannot establish general production performance. Neither dataset represents IncidentIQ incident analysis.

The pinned BANKING77 source revision and SHA-256 hashes are in protocol.json. Four exact normalized duplicates were removed from the official training file, leaving 8,030 training and 1,969 development examples. Normalization uses NFKC, case folding and whitespace collapse. Conflicting duplicate labels fail closed. The official test file was downloaded and hashed but its examples and outcomes were not inspected or scored. At final evaluation, remove normalized overlap with training/development and report excluded counts. Near duplicates remain possible.

For LLMs the shared label-list prompt measured 2,087 UTF-8 bytes on average over development examples, with a 2,459 byte maximum. Bytes are a conservative planning proxy, not measured model tokens. Actual counts depend on tokenizer and provider framing. Classical models need no LLM tokens. The live plan bounds prompts at 4,096 bytes and output at 32 tokens.

## Attribution

BANKING77 by PolyAI, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The study deduplicates and repartitions the training split. No endorsement is implied.
