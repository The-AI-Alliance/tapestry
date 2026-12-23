"""Offline command line conversion with machine-readable gate findings."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from tapestry.evaluation import EvaluationBundle, GateDecision

from .adapter import adapt_results
from .profile import load_json, parse_profile


def report_payload(bundle: EvaluationBundle, decision: GateDecision) -> dict[str, object]:
    """Serialize mapping proxies explicitly; dataclasses.asdict cannot copy them."""
    return {
        "bundle": {
            "schema_version": bundle.schema_version,
            "config_hash": bundle.config_hash,
            "model_artifact_id": bundle.model_artifact_id,
            "runner_id": bundle.runner_id,
            "runner_version": bundle.runner_version,
            "metadata": dict(bundle.metadata),
            "results": [
                {
                    "benchmark_id": result.benchmark_id,
                    "score": result.score,
                    "metadata": dict(result.metadata),
                    "lower_bound": result.lower_bound,
                    "upper_bound": result.upper_bound,
                }
                for result in bundle.results
            ],
        },
        "decision": {
            "passed": decision.passed,
            "findings": [
                {
                    "benchmark_id": finding.benchmark_id,
                    "status": finding.status.value,
                    "message": finding.message,
                    "score": finding.score,
                    "threshold": finding.threshold,
                }
                for finding in decision.findings
            ],
        },
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Return 0 for pass, 1 for blocked gate, and 2 for invalid input or I/O."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, help="Write JSON to a new file; otherwise use stdout")
    args = parser.parse_args(argv)
    try:
        profile = parse_profile(load_json(args.profile))
        bundle = adapt_results(load_json(args.results), profile)
        decision = profile.gate().decide_bundle(bundle)
        report = json.dumps(report_payload(bundle, decision), indent=2, allow_nan=False) + "\n"
        if args.output:
            # Exclusive creation avoids overwriting inputs or a previous report.
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(report)
        else:
            sys.stdout.write(report)
    except (ValueError, OSError) as exc:
        print(f"lm-eval-adapter: {exc}", file=sys.stderr)
        return 2
    return 0 if decision.passed else 1
