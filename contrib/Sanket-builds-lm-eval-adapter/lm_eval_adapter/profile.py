"""Read a declared benchmark profile without executing runner configuration."""

from __future__ import annotations

import json
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from typing import Any

from tapestry.evaluation import BenchmarkConfig, BenchmarkKind, BenchmarkSpec, EvaluationGate

PROFILE_SCHEMA = "lm-eval-adapter/v1"


def canonical(value: object) -> str:
    """Encode JSON deterministically, rejecting non-finite values."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def load_json(path: Path) -> dict[str, Any]:
    """Read a JSON object, rejecting duplicate keys and NaN/Infinity."""
    value = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
    canonical(value)
    return object_value(value, str(path))


def object_value(value: Any, label: str) -> dict[str, Any]:
    """Require a JSON object at an input boundary."""
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise ValueError(f"{label} must be an object with string keys")
    return value


def text(value: Any, label: str) -> str:
    """Require nonblank text without silently coercing input."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be nonblank text")
    return value


def integer(value: Any, label: str) -> int:
    """Require a nonnegative integer, excluding booleans."""
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"{label} must be a nonnegative integer")
    return value


def number(value: Any, label: str) -> float:
    """Require a finite numeric score, excluding booleans and numeric strings."""
    if type(value) not in (int, float):
        raise ValueError(f"{label} must be a finite number")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{label} must be a finite number") from exc
    if not isfinite(result):
        raise ValueError(f"{label} must be a finite number")
    return result


def _boolean(value: Any, label: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{label} must be a boolean")  # noqa: TRY004 - JSON validation uses ValueError consistently.
    return value


@dataclass(frozen=True)
class TaskBinding:
    """Map one exact task/metric/filter key to a Tapestry benchmark."""

    spec: BenchmarkSpec
    task: str
    metric_key: str
    task_config_json: str


@dataclass(frozen=True)
class AdapterProfile:
    """Immutable declared settings; encoded configs avoid mutable aliases."""

    runner_version: str
    run_git_hash: str | None
    model_artifact_id: str
    expected_config_json: str
    bindings: tuple[TaskBinding, ...]

    def gate(self) -> EvaluationGate:
        """Build the existing Tapestry gate for this profile."""
        return EvaluationGate([binding.spec for binding in self.bindings])


def parse_profile(payload: dict[str, Any]) -> AdapterProfile:
    """Validate profile v1 and bind adapter settings into benchmark config hashes."""
    canonical(payload)
    fields = {
        "schema_version",
        "runner_version",
        "run_git_hash",
        "model_artifact_id",
        "expected_config",
        "benchmarks",
    }
    if set(payload) != fields:
        raise ValueError(f"profile requires exactly these fields: {', '.join(sorted(fields))}")
    if payload["schema_version"] != PROFILE_SCHEMA:
        raise ValueError(f"unsupported profile schema; expected {PROFILE_SCHEMA}")
    version = text(payload["runner_version"], "runner_version")
    revision = payload["run_git_hash"]
    if revision is not None:
        revision = text(revision, "run_git_hash")
    artifact = text(payload["model_artifact_id"], "model_artifact_id")
    expected = object_value(payload["expected_config"], "expected_config")
    if not {"model", "model_args", "limit"} <= set(expected):
        raise ValueError("expected_config must declare model, model_args, and limit")
    text(expected["model"], "expected_config.model")
    if not isinstance(expected["model_args"], (str, dict)) or not expected["model_args"]:
        raise ValueError("expected_config.model_args must be nonempty text or an object")
    entries = payload["benchmarks"]
    if not isinstance(entries, list) or not entries:
        raise ValueError("benchmarks must be a nonempty list")
    config_json = canonical(expected)
    bindings = tuple(_parse_binding(entry, config_json, version, revision) for entry in entries)
    profile = AdapterProfile(version, revision, artifact, config_json, bindings)
    profile.gate()  # Reuse the core duplicate-benchmark check.
    return profile


def _parse_binding(entry: Any, config_json: str, version: str, revision: str | None) -> TaskBinding:
    # pylint: disable=too-many-locals
    entry = object_value(entry, "benchmark")
    fields = {
        "benchmark_id",
        "name",
        "kind",
        "metric",
        "threshold",
        "higher_is_better",
        "required",
        "task",
        "metric_key",
        "task_version",
        "dataset_revision",
        "prompt_template",
        "few_shot_count",
        "expected_task_config",
    }
    if set(entry) != fields:
        raise ValueError(f"benchmark requires exactly these fields: {', '.join(sorted(fields))}")
    task = text(entry["task"], "task")
    metric_key = text(entry["metric_key"], "metric_key")
    metric = text(entry["metric"], "metric")
    parts = metric_key.split(",")
    if len(parts) != 2 or parts[0] != metric or not parts[1].strip() or metric.endswith("_stderr"):
        raise ValueError("metric_key must be metric,filter and select a score, not a standard error")
    task_config = object_value(entry["expected_task_config"], "expected_task_config")
    if task_config.get("task") != task:
        raise ValueError("expected_task_config.task must match task")
    task_json = canonical(task_config)
    config = BenchmarkConfig(
        task_version=text(entry["task_version"], "task_version"),
        dataset_revision=text(entry["dataset_revision"], "dataset_revision"),
        prompt_template=text(entry["prompt_template"], "prompt_template"),
        few_shot_count=integer(entry["few_shot_count"], "few_shot_count"),
        runner_config={
            "lm_eval.config": config_json,
            "lm_eval.task_config": task_json,
            "lm_eval.task": task,
            "lm_eval.metric_key": metric_key,
            "lm_eval.runner_version": version,
            "lm_eval.run_git_hash": canonical(revision),
        },
    )
    spec = BenchmarkSpec(
        benchmark_id=text(entry["benchmark_id"], "benchmark_id"),
        name=text(entry["name"], "name"),
        kind=BenchmarkKind(entry["kind"]),
        metric=metric,
        config=config,
        threshold=number(entry["threshold"], "threshold"),
        higher_is_better=_boolean(entry["higher_is_better"], "higher_is_better"),
        required=_boolean(entry["required"], "required"),
    )
    return TaskBinding(spec, task, metric_key, task_json)
