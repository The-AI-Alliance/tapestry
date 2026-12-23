"""Validate declared settings and their binding to the gate configuration."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from lm_eval_adapter import load_json, parse_profile

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.mark.parametrize(
    "field,value",
    [
        ("metric_key", "acc"),
        ("metric_key", "acc, "),
        ("metric_key", "acc_stderr,none"),
        ("threshold", True),
        ("threshold", "0.6"),
        ("threshold", float("nan")),
        ("few_shot_count", -1),
        ("few_shot_count", True),
        ("higher_is_better", "false"),
        ("required", 1),
        ("benchmark_id", " "),
        ("dataset_revision", ""),
        ("expected_task_config", {}),
    ],
)
def test_rejects_malformed_benchmark(field, value):
    """Reject invalid benchmark declarations at the profile boundary."""
    payload = load_json(FIXTURES / "profile.json")
    payload["benchmarks"][0][field] = value
    with pytest.raises(ValueError):
        parse_profile(payload)


@pytest.mark.parametrize(
    "field,value",
    [
        ("schema_version", "future/v2"),
        ("runner_version", ""),
        ("run_git_hash", 1),
        ("model_artifact_id", ""),
        ("expected_config", {}),
        ("expected_config", {"model": "hf", "model_args": "", "limit": None}),
        ("benchmarks", []),
    ],
)
def test_rejects_malformed_profile(field, value):
    """Require usable run identity and benchmark declarations."""
    payload = load_json(FIXTURES / "profile.json")
    payload[field] = value
    with pytest.raises(ValueError):
        parse_profile(payload)


def test_rejects_duplicate_benchmark_ids():
    """Reuse the core gate's duplicate ID validation."""
    payload = load_json(FIXTURES / "profile.json")
    payload["benchmarks"].append(copy.deepcopy(payload["benchmarks"][0]))
    with pytest.raises(ValueError, match="duplicate benchmark"):
        parse_profile(payload)


@pytest.mark.parametrize("field", ["unexpected", "interval_policy"])
def test_rejects_unknown_profile_fields(field):
    """Do not silently discard unknown options or future schema extensions."""
    payload = load_json(FIXTURES / "profile.json")
    payload[field] = "unsupported"
    with pytest.raises(ValueError, match="exactly"):
        parse_profile(payload)


def test_gate_hash_binds_mapping_and_declared_run_settings():
    """Bind task selection, versions, and run settings into gate identity."""
    payload = load_json(FIXTURES / "profile.json")
    original = parse_profile(payload).gate().config_hash
    for field, value in [("metric_key", "acc,strict"), ("task_version", "2"), ("dataset_revision", "v2")]:
        modified = copy.deepcopy(payload)
        modified["benchmarks"][0][field] = value
        assert parse_profile(modified).gate().config_hash != original
    payload["expected_config"]["limit"] = 5
    assert parse_profile(payload).gate().config_hash != original


def test_profile_has_no_mutable_config_alias():
    """Subsequent edits to input dictionaries cannot alter parsed settings."""
    payload = load_json(FIXTURES / "profile.json")
    profile = parse_profile(payload)
    original = profile.gate().config_hash
    payload["expected_config"]["model"] = "changed"
    payload["benchmarks"][0]["expected_task_config"]["task"] = "changed"
    assert profile.gate().config_hash == original


@pytest.mark.parametrize("content", ['{"a":1,"a":2}', '{"nested":{"a":1,"a":2}}', '{"a":NaN}', "[]"])
def test_json_reader_rejects_ambiguous_or_invalid_objects(tmp_path, content):
    """Duplicate keys and nonstandard numeric constants cannot hide input."""
    path = tmp_path / "input.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        load_json(path)


def test_hash_is_independent_of_json_key_order():
    """Equivalent JSON object ordering leaves gate identity unchanged."""
    payload = load_json(FIXTURES / "profile.json")
    reordered = json.loads(json.dumps(payload, sort_keys=True))
    assert parse_profile(payload).gate().config_hash == parse_profile(reordered).gate().config_hash
