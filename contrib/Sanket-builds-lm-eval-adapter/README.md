# lm-evaluation-harness adapter

**Status: Speculative.** Offline result-import prototype supporting [#390](https://github.com/The-AI-Alliance/tapestry/issues/390) and [#34](https://github.com/The-AI-Alliance/tapestry/issues/34).

Tapestry already has benchmark specifications and release-gate decisions. This contribution connects aggregate [lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness) JSON output to those existing contracts. It imports explicitly selected task/metric/filter scores, checks reported settings against a declared profile, and produces an `EvaluationBundle` plus the core gate's findings. It adds no runtime dependencies and does not execute the harness or download models or datasets.

See the [evaluation gate contract](../../docs/work-groups/evaluation-certification/evaluation-gate-schema.md) and [tooling options](../../docs/work-groups/evaluation-certification/tooling-options.md) for the surrounding design.

## Try the offline example

After the repository's normal setup (`uv venv` and `uv pip install -e '.[dev]'`), run from the repository root:

```shell
make lm-eval-adapter-demo
```

Or use the same command directly on Windows, Linux, or macOS:

```shell
uv run python contrib/Sanket-builds-lm-eval-adapter/run.py --profile contrib/Sanket-builds-lm-eval-adapter/fixtures/profile.json --results contrib/Sanket-builds-lm-eval-adapter/fixtures/results.json
```

The example prints JSON containing `bundle` and `decision`. The synthetic score is `0.75`, the threshold is `0.6`, and the decision passes. All fixture values are invented for tests; they are not benchmark measurements and contain no model weights, dataset examples, or third-party evaluation records.

Add `--output path/to/new-report.json` to save a report. The parent directory must already exist and the output file must be new. Existing files are never overwritten. Exit codes are:

| Code | Meaning |
| :--- | :------ |
| `0` | The existing Tapestry gate passed. |
| `1` | The gate blocked, for example because a required result was absent or below threshold. A report is still emitted. |
| `2` | Invalid input, incompatible reported configuration, or an I/O error. No decision report is emitted. |

## Profile and supported input

`fixtures/profile.json` is a complete profile example. Version `lm-eval-adapter/v1` supports scalar metrics in aggregate harness results with top-level `results`, `configs`, `versions`, `n-shot`, `config`, `lm_eval_version`, and `git_hash`. The upstream aggregate format can be inspected in the [evaluator](https://github.com/EleutherAI/lm-evaluation-harness/blob/v0.4.13/lm_eval/evaluator.py) and [result schema](https://github.com/EleutherAI/lm-evaluation-harness/blob/v0.4.13/lm_eval/result_schema.py). Compatibility with releases that omit these fields requires an explicit adapter/profile revision.

| Profile field | Meaning |
| :------------ | :------ |
| `runner_version` | Expected installed package version, checked against the reported `lm_eval_version`. |
| `run_git_hash` | Expected `git_hash` reported by the harness, or explicit `null` when unavailable. This identifies the run's working repository; it does **not** necessarily identify the harness source. |
| `model_artifact_id` | Operator-declared immutable checkpoint/artifact identifier to carry into the bundle. |
| `expected_config` | Expected subset of top-level runner `config`, compared as canonical JSON. `model`, `model_args`, and `limit` must be declared. Include relevant seeds, generation settings, and other run controls. |
| `benchmarks` | One or more explicit benchmark mappings, including thresholds and required/optional status. |

Each benchmark declares its Tapestry identity, `kind`, `metric`, threshold, direction, task name, and exact `metric_key` such as `acc,none`. The filter is part of the key: `acc,none`, `acc_norm,none`, and `acc,strict` are distinct measurements. Standard-error keys cannot be selected as scores.

Each benchmark also declares `task_version` (the string form of the harness's per-task version), `few_shot_count`, and `expected_task_config` (the full serialized `configs[task]` object). Present tasks must match all three exactly. A runner setting matches only when both its JSON type and value match; for example, `true` does not match the seed `1`. `dataset_revision` and `prompt_template` are required declarations for the Tapestry contract. Pin dataset revisions in the actual task configuration and checkpoint revisions in `model_args` wherever the runner supports them.

The adapter adds the expected run config, full expected task config, task/metric mapping, package version, and run-workspace revision to each `BenchmarkConfig.runner_config`. These settings therefore participate in Tapestry's existing deterministic configuration hash. Object key ordering has no effect. Unknown profile fields and duplicate JSON keys are rejected.

## Use with a real run

1. Select and pin a harness release/commit, a model checkpoint, and tasks/dataset revisions in a separate runner environment. The adapter itself needs only the Tapestry environment.
2. Prepare a profile with the intended task configuration, exact metrics, run settings, and thresholds **before** the evaluation whose results will be judged. A separate setup run can establish how that pinned runner serializes configuration; review those fields before freezing the profile. Do not derive acceptance thresholds from the measured scores.
3. Run the harness with aggregate JSON output, for example `lm_eval --model hf --model_args pretrained=<model>,revision=<revision> --tasks <task> --num_fewshot 0 --output_path <results-directory>`. Use the flags supported by the pinned runner. Check the output's `lm_eval_version` and `git_hash` separately: upstream obtains the latter from the working directory, so a wheel installation run outside Git can report `null`.
4. Import its `results_*.json` file with `run.py --profile <profile.json> --results <results.json>`. The input is one aggregate JSON object, not the per-sample JSONL log.
5. Review the report and provenance declarations together. A passing score for one capability task does not establish safety, cultural alignment, or overall release readiness.

For Python callers, add this contribution directory to the import path, call `parse_profile(load_json(profile_path))`, then `adapt_results(load_json(results_path), profile)`. The returned bundle can be passed directly to `profile.gate().decide_bundle(bundle)`. CLI JSON nests that same bundle under `bundle`; the adjacent `decision` contains findings with string-valued statuses.

## Failure handling and boundaries

- Missing mapped tasks or metrics produce no fabricated score. The core gate reports missing required benchmarks and permits absent optional ones.
- A task that is present with a wrong task version, few-shot count, or task config is rejected even if its score is missing. Malformed/non-finite selected scores and missing top-level sections are input errors.
- Only mapped scores and allowlisted identity fields are exported. Other tasks, aliases, standard errors, raw samples, arbitrary runner config, and environment metadata are not copied into the report. Input profiles and raw runner files may still contain sensitive settings; review them before sharing.
- Profile v1 supports point scores only. Standard errors are not converted to confidence bounds. Interval methods, group aggregates, automatic benchmark selection, and Unitxt import are future work.
- Exact task-config equality is intentional: changed defaults or serialization after a runner upgrade require a reviewed profile update. Extra top-level runner config fields are allowed and unchecked unless included in `expected_config`.
- These checks establish consistency of supplied JSON, not authenticity of a run. Package version is checked against the runner's report; model artifact identity, dataset revision, and prompt label remain operator declarations. The adapter cannot prove checkpoint bytes, data residency, authorization, or that a run actually occurred. Freeze and retain the reviewed profile outside this importer; it does not enforce when the profile was created.
- This contribution calls the existing gate and does not certify complete evaluation-plan coverage or change production gate semantics.

## Tests and quality checks

```shell
uv run pytest contrib/Sanket-builds-lm-eval-adapter/tests -q
make CONTRIB_DIRS=contrib/Sanket-builds-lm-eval-adapter before-pr-contrib
make before-pr
```

Tests exercise passing/failing thresholds, lower-is-better metrics, missing required/optional scores, exact mapping, configuration/version mismatches, malformed JSON/numbers, hash stability, multiple tasks, output privacy, CLI exit codes, and output-file preservation. Tests use the real Tapestry gate and launch the CLI in a subprocess without any network or accelerator.

An additional manual interoperability smoke used the actual `lm_eval==0.4.13` package in a separate Python 3.12 environment, its `dummy` model, and a local JSON dataset of four invented multiple-choice rows. The resulting aggregate JSON was imported by this adapter under Python 3.14. The exact `acc,none` score (`0.25`) reached the bundle, and the core gate correctly failed a `0.5` threshold. The profile for that smoke was assembled from the serialized run settings to test format compatibility; it was not a pre-registered scientific evaluation. No model weights or remote datasets were downloaded. Broader runner versions, real model inference, and additional benchmark types remain unverified.

## License

Code follows Apache-2.0, documentation CC-BY-4.0, and synthetic fixture data CDLA-Permissive-2.0. See [LICENSE](LICENSE) and the repository's [contribution guidelines](../../CONTRIBUTING.md).
