"""Convert aggregate runner JSON into the existing Tapestry result contract."""

from __future__ import annotations

import json
from typing import Any

from tapestry.evaluation import EvaluationBundle, EvaluationResult

from .profile import AdapterProfile, canonical, integer, number, object_value, text


def adapt_results(payload: dict[str, Any], profile: AdapterProfile) -> EvaluationBundle:
    """Check reported settings, then extract only explicitly mapped scalar metrics.

    Missing tasks or scores remain absent so EvaluationGate decides whether they
    block release. Present but incompatible evidence raises ValueError instead.
    No runner config is executed and no unselected metadata is exported.
    """
    canonical(payload)
    if text(payload.get("lm_eval_version"), "lm_eval_version") != profile.runner_version:
        raise ValueError("runner lm_eval_version does not match profile")
    if "git_hash" not in payload or payload["git_hash"] != profile.run_git_hash:
        raise ValueError("run git_hash does not match profile")
    config = object_value(payload.get("config"), "config")
    for key, expected in json.loads(profile.expected_config_json).items():
        if key not in config or canonical(config[key]) != canonical(expected):
            raise ValueError(f"runner config.{key} does not match profile")
    results = object_value(payload.get("results"), "results")
    configs = object_value(payload.get("configs"), "configs")
    versions = object_value(payload.get("versions"), "versions")
    shots = object_value(payload.get("n-shot"), "n-shot")
    converted: list[EvaluationResult] = []
    for binding in profile.bindings:
        task = binding.task
        if task not in results:
            continue
        values = object_value(results[task], f"results.{task}")
        if canonical(object_value(configs.get(task), f"configs.{task}")) != binding.task_config_json:
            raise ValueError(f"task {task} config does not match profile")
        actual_version = versions.get(task)
        if type(actual_version) not in (str, int, float) or str(actual_version) != binding.spec.config.task_version:
            raise ValueError(f"task {task} version does not match profile")
        if integer(shots.get(task), f"n-shot.{task}") != binding.spec.config.few_shot_count:
            raise ValueError(f"task {task} few-shot count does not match profile")
        if binding.metric_key not in values:
            continue
        score = number(values[binding.metric_key], f"results.{task}.{binding.metric_key}")
        converted.append(
            EvaluationResult(
                benchmark_id=binding.spec.benchmark_id,
                score=score,
                metadata={"task": task, "metric_key": binding.metric_key},
            )
        )
    return EvaluationBundle(
        config_hash=profile.gate().config_hash,
        model_artifact_id=profile.model_artifact_id,
        runner_id="lm-evaluation-harness",
        runner_version=profile.runner_version,
        results=converted,
        metadata={
            "adapter_schema": "lm-eval-adapter/v1",
            **({"run_git_hash": profile.run_git_hash} if profile.run_git_hash is not None else {}),
        },
    )
