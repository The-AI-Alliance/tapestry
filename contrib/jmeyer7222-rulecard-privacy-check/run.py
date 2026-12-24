"""Check a rule card against its site's records before it is shared.

Demo on the built-in stand-in data (three sites, one small)::

    python run.py --demo

On real inputs::

    python run.py --patients patients.csv --card card_C.json [--k 11] [--all-sites]
                  [--json report.json] [--matcher package.module:function]

Exit code: 0 when nothing is flagged, 1 when anything is, so it can gate a release step.
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
import tempfile
from pathlib import Path

# pylint: disable=wrong-import-position
sys.path.insert(0, str(Path(__file__).resolve().parent))

from rulecard_privacy.checks import DEFAULT_K, check_rule_card
from rulecard_privacy.formats import load_patients, load_rule_card
from rulecard_privacy.matcher import matches
from rulecard_privacy.render import to_markdown
from rulecard_privacy.synth import write_demo


def _load_matcher(spec: str):
    module_name, _, attr = spec.partition(":")
    if not attr:
        raise SystemExit("--matcher must look like package.module:function")
    return getattr(importlib.import_module(module_name), attr)


def main(argv=None) -> int:
    """Parse arguments, run the check, print Markdown. Returns the exit code."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--demo", action="store_true", help="run on built-in stand-in data")
    ap.add_argument("--patients", type=Path)
    ap.add_argument("--card", type=Path)
    ap.add_argument("--k", type=int, default=DEFAULT_K)
    ap.add_argument(
        "--all-sites", action="store_true", help="also count each rule at the other sites (for rules shared as common)"
    )
    ap.add_argument("--json", type=Path, help="write the full report as JSON")
    ap.add_argument("--matcher", help="custom antecedent matcher, module:function")
    args = ap.parse_args(argv)

    if args.demo:
        tmp = Path(tempfile.mkdtemp(prefix="rulecard-demo-"))
        args.patients, args.card = write_demo(tmp)
        print(f"(demo inputs written to {tmp})\n", file=sys.stderr)
    if not (args.patients and args.card):
        ap.error("give --patients and --card, or --demo")

    matcher = _load_matcher(args.matcher) if args.matcher else matches
    report = check_rule_card(
        load_rule_card(args.card), load_patients(args.patients), k=args.k, matcher=matcher, all_sites=args.all_sites
    )
    print(to_markdown(report))
    if args.json:
        args.json.write_text(json.dumps(report.to_dict(), indent=2))
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
