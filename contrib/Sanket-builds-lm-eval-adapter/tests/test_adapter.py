"""Exercise conversion through real Tapestry gate decisions."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
from lm_eval_adapter import adapt_results, load_json, parse_profile

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.fixture(name="inputs")
def fixture_inputs():
    """Return fresh mutable documents for each test."""
    return load_json(FIXTURES / "profile.json"), load_json(FIXTURES / "results.json")


def test_maps_exact_metric_and_preserves_identity(inputs):
    """Extract the selected score without changing the runner document."""
    profile_json, runner = inputs
    profile = parse_profile(profile_json)
    original = copy.deepcopy(runner)
    bundle = adapt_results(runner, profile)
    assert profile.gate().decide_bundle(bundle).passed
    assert bundle.model_artifact_id == profile_json["model_artifact_id"]
    assert bundle.runner_version == "synthetic-fixture"
    assert bundle.runner_id == "lm-evaluation-harness"
    assert [(result.benchmark_id, result.score) for result in bundle.results] == [("capability-smoke", 0.75)]
    assert bundle.results[0].lower_bound is None  # stderr is not a confidence interval.
    assert runner == original


@pytest.mark.parametrize("score,passed", [(0.6, True), (0.59, False)])
def test_threshold_boundary(inputs, score, passed):
    """Delegate inclusive threshold behavior to the core gate."""
    profile_json, runner = inputs
    runner["results"]["fixture_capability"]["acc,none"] = score
    profile = parse_profile(profile_json)
    assert profile.gate().decide_bundle(adapt_results(runner, profile)).passed is passed


def test_lower_is_better(inputs):
    """Respect the profile's metric direction."""
    profile_json, runner = inputs
    profile_json["benchmarks"][0]["higher_is_better"] = False
    profile = parse_profile(profile_json)
    decision = profile.gate().decide_bundle(adapt_results(runner, profile))
    assert not decision.passed
    assert decision.findings[0].status.value == "fail"


@pytest.mark.parametrize("missing", ["task", "metric"])
@pytest.mark.parametrize("required", [True, False])
def test_missing_result_uses_core_gate_semantics(inputs, missing, required):
    """Missing required evidence blocks; missing optional evidence does not."""
    profile_json, runner = inputs
    profile_json["benchmarks"][0]["required"] = required
    if missing == "task":
        runner["results"].clear()
    else:
        del runner["results"]["fixture_capability"]["acc,none"]
    profile = parse_profile(profile_json)
    bundle = adapt_results(runner, profile)
    decision = profile.gate().decide_bundle(bundle)
    assert not bundle.results
    assert decision.passed is (not required)
    assert [finding.status.value for finding in decision.findings] == (["missing"] if required else [])


@pytest.mark.parametrize("value", [True, "0.75", None, float("nan"), float("inf"), 10**400])
def test_rejects_invalid_scores(inputs, value):
    """Reject coercions and scores that cannot be represented as finite floats."""
    profile_json, runner = inputs
    runner["results"]["fixture_capability"]["acc,none"] = value
    with pytest.raises(ValueError):
        adapt_results(runner, parse_profile(profile_json))


@pytest.mark.parametrize(
    "section,key,value",
    [
        ("config", "model_args", "pretrained=other/model"),
        ("config", "limit", 10),
        ("config", "random_seed", True),
        ("versions", "fixture_capability", 2),
        ("n-shot", "fixture_capability", 1),
        ("n-shot", "fixture_capability", False),
    ],
)
def test_rejects_reported_configuration_mismatch(inputs, section, key, value):
    """A score from a different run configuration cannot satisfy the profile."""
    profile_json, runner = inputs
    runner[section][key] = value
    with pytest.raises(ValueError):
        adapt_results(runner, parse_profile(profile_json))


def test_rejects_changed_task_template(inputs):
    """Check the full task config, including the prompt template."""
    profile_json, runner = inputs
    runner["configs"]["fixture_capability"]["doc_to_text"] = "different template"
    with pytest.raises(ValueError, match="config does not match"):
        adapt_results(runner, parse_profile(profile_json))


def test_rejects_changed_runner_revision(inputs):
    """Require the declared run-workspace revision."""
    profile_json, runner = inputs
    runner["git_hash"] = "other-revision"
    with pytest.raises(ValueError, match="git_hash"):
        adapt_results(runner, parse_profile(profile_json))


@pytest.mark.parametrize("version", ["other-version", None, ""])
def test_rejects_missing_or_changed_package_version(inputs, version):
    """Verify the harness package version independently of workspace revision."""
    profile_json, runner = inputs
    runner["lm_eval_version"] = version
    with pytest.raises(ValueError, match="lm_eval_version"):
        adapt_results(runner, parse_profile(profile_json))


def test_explicit_null_workspace_revision(inputs):
    """Wheel-based runs outside Git can explicitly declare no workspace revision."""
    profile_json, runner = inputs
    profile_json["run_git_hash"] = None
    runner["git_hash"] = None
    profile = parse_profile(profile_json)
    bundle = adapt_results(runner, profile)
    assert "run_git_hash" not in bundle.metadata
    assert profile.gate().decide_bundle(bundle).passed


@pytest.mark.parametrize("section", ["results", "config", "configs", "versions", "n-shot"])
def test_requires_aggregate_output_sections(inputs, section):
    """Malformed aggregate documents fail before bundle creation."""
    profile_json, runner = inputs
    del runner[section]
    with pytest.raises(ValueError, match="object"):
        adapt_results(runner, parse_profile(profile_json))


def test_unselected_metadata_is_not_exported(inputs):
    """Export only selected scores and allowlisted provenance."""
    profile_json, runner = inputs
    runner["samples"] = {"private": "raw respondent answer"}
    runner["config"]["api_key"] = "do-not-export"
    runner["results"]["unmapped_task"] = {"acc,none": 1}
    bundle = adapt_results(runner, parse_profile(profile_json))
    assert "do-not-export" not in repr(bundle)
    assert "raw respondent answer" not in repr(bundle)
    assert len(bundle.results) == 1


def test_two_tasks_can_share_one_bundle(inputs):
    """Allow independent tasks to contribute results to one gate."""
    profile_json, runner = inputs
    second = copy.deepcopy(profile_json["benchmarks"][0])
    second.update(benchmark_id="domain-smoke", task="fixture_domain", kind="domain")
    second["expected_task_config"]["task"] = "fixture_domain"
    profile_json["benchmarks"].append(second)
    runner["results"]["fixture_domain"] = {"acc,none": 0.9}
    runner["configs"]["fixture_domain"] = second["expected_task_config"]
    runner["versions"]["fixture_domain"] = 1
    runner["n-shot"]["fixture_domain"] = 0
    profile = parse_profile(profile_json)
    bundle = adapt_results(runner, profile)
    assert len(bundle.results) == 2
    assert profile.gate().decide_bundle(bundle).passed
