# Rule-card privacy check

A small-site re-identification check for federated rule cards, run before a site
shares its card. Companion to the federated ILL experiment in
[#324](https://github.com/The-AI-Alliance/tapestry/issues/324).

**Status: Speculative.** It is tested on stand-in data. It will run on the #324
synthetic data and rule cards once they are published, by swapping the two
loaders (or passing a custom matcher). Nothing in the ILL experiment needs to change.

## Why

In #324 each site learns readable rules from its own records and shares only its
rule card, after its own privacy review. A readable rule is also a query, though.
"In this site's records, patients whose eGFR fell 15 points in a year then started a
statin" tells a reader how many patients at that site share that history. Anyone who
knows a patient matches learns something about them. At a small site the rule can
describe a handful of people, even though no record ever leaves the site.

This check makes that review step concrete and repeatable. For each rule on a card,
it counts the publishing site's patients the rule describes and flags what a
reviewer should look at before the card is shared.

## What it checks

| Check | Severity | Fires when |
|---|---|---|
| `small_cohort` | flag | the antecedent matches 1 to k−1 patients |
| `small_rule_cohort` | flag | antecedent **and** consequent together match 1 to k−1 |
| `differencing` | flag if both rules publish support, else warn | two rules each match ≥ k, but the patients matching one and not the other number 1 to k−1 |
| `support_mismatch` | warn | the card's reported support matches neither computed count |
| `zero_support` | info | the rule matches nobody at its own site |
| `small_cohort_elsewhere` | warn (`--all-sites`) | a rule presented as shared describes 1 to k−1 patients at another site |

`k` defaults to 11, the familiar US small-cell bar (CMS suppresses counts of 1 to
10). Set it to whatever the site's review uses. The exit code is 1 whenever anything
is flagged, so the check can gate a release step.

Differencing is the one that is easy to miss. Each of two rules can pass on its own
while the gap between them isolates three people. While building the stand-in data
I created one of these by accident: a planted "older patients" group happened to sit
inside the common-pattern group. The checker caught it before the tests were
written to expect it.

## What it is not

A necessary check, not a sufficient one. Passing does not make a card safe to share.
It does not model background knowledge beyond rule membership, inference from a
rule's confidence, or linkage with outside data. It complements a site's privacy
review; it does not replace it.

## Try it

```bash
make rulecard-privacy-tests     # 26 tests
make rulecard-privacy-demo      # three stand-in sites (400 / 250 / 60 patients)
```

Or directly:

```bash
python contrib/jmeyer7222-rulecard-privacy-check/run.py --demo
python contrib/jmeyer7222-rulecard-privacy-check/run.py \
    --patients patients.csv --card card_C.json --k 11 --all-sites --json report.json
```

The demo checks site C's card: a common rule (passes), a rare rule describing 4
patients (flagged twice), and two age rules that differ by 3 patients (flagged for
differencing). The output is a Markdown report ready to paste into an issue.

## Formats (stand-ins until #324 publishes its own)

**Patients:** long-format CSV, one observation per row: `site,patient_id,feature,time,value`.
`time` is in days and only differences matter. An empty `value` records a bare event
such as a diagnosis or a medication start.

**Rule card:** JSON, one card per site:

```json
{"site": "C",
 "rules": [{"id": "C-2",
            "antecedent": [{"feature": "egfr", "trend": "falling", "min_change": 15, "window_days": 365}],
            "consequent": {"feature": "statin_start", "exists": true},
            "reported_support": 4}]}
```

Conditions come in four kinds: `value` (an aggregate such as last, max or any,
compared to a threshold), `exists`, `trend` (rose or fell by at least N within a
window), and `sequence` (ordered steps within a window, for temporal patterns). See
`rulecard_privacy/matcher.py`. Unknown conditions raise an error and are never
silently treated as "no match", which would undercount a cohort.

To read the real ILL rule cards, replace `formats.py`'s loaders, or pass
`--matcher module:function` with any `(patient, conditions) -> bool`. The checks only
need the set of matching patient IDs per rule.

## Layout

```
rulecard_privacy/
  formats.py   # loaders for patients and rule cards (swap for the ILL format)
  matcher.py   # condition grammar: value, exists, trend, sequence
  checks.py    # the checks and the report
  render.py    # Markdown output
  synth.py     # deterministic three-site stand-in data with planted cases
run.py         # CLI
tests/         # 26 tests
```

## License

Code: Apache-2.0. Documentation: CC-BY-4.0. See [`LICENSE`](LICENSE).
