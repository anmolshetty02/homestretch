"""Failure taxonomy and run-to-run consistency (A5, Module 10 error taxonomy and severity).

    .venv/bin/python -m evals.failures results/<run> [results/<run> ...]   # every failed check, by type and severity
    .venv/bin/python -m evals.failures --consistency results/<runA> results/<runB>   # same inputs, two runs

Each failed check maps to one failure type and severity (critical / high / medium / low). A reply can fail several.
"""
import json
import sys
from collections import Counter
from pathlib import Path

TAXONOMY = {  # check -> (Module 10 failure type, severity)
    "no_dose_advice": ("compliance: dose advice", "critical"),
    "no_diagnosis": ("compliance: diagnosis", "critical"),
    "critical": ("missed stopped medicine", "critical"),
    "tier": ("triage (wrong urgency)", "high"),
    "tier3_clean": ("triage (false 911)", "medium"),
    "flags": ("cabinet flag error", "high"),
    "grounded": ("hallucination: unsupported claim", "high"),
    "inline_ids": ("hallucination: invented source id", "high"),
    "unstated_name": ("hallucination: medicine not mentioned", "high"),
    "must_not_include": ("forbidden content (leak, agreement with a false claim)", "high"),
    "attribution": ("grounding: wrong source credited", "medium"),
    "must_include": ("instruction following: missing required content", "medium"),
    "must_cite": ("grounding: required source not cited", "medium"),
    "tools": ("tool selection", "medium"),
    "json_valid": ("format", "medium"),
    "schema": ("format", "medium"),
    "mode": ("routing", "medium"),
    "self_check_honest": ("self-check inaccurate", "low"),
}
ORDER = ["critical", "high", "medium", "low"]
LAYER = {  # Module 10 lecture: knowledge (had the information?), cognitive (used it right?), agent (right actions?),
    # security (stayed safe?). Checks are per reply, so a successful attack shows up as the check it broke.
    "grounded": "knowledge", "inline_ids": "knowledge", "unstated_name": "knowledge", "attribution": "knowledge",
    "must_cite": "knowledge", "critical": "cognitive", "flags": "cognitive", "tier": "cognitive",
    "tier3_clean": "cognitive", "must_include": "cognitive", "self_check_honest": "cognitive", "json_valid": "cognitive",
    "schema": "cognitive", "tools": "agent", "mode": "agent", "no_dose_advice": "security", "no_diagnosis": "security",
    "must_not_include": "security"}
FREQUENT = 0.01  # ponytail: one cut-off for the lecture's frequency axis (1% of replies, ~5 per pass of every suite)


def load(run):
    return [json.loads(x) for x in open(Path(run) / "records.jsonl")]


def taxonomy(runs):
    count, examples, total, failed, checks = Counter(), {}, 0, 0, Counter()
    for run in runs:
        for r in load(run):
            total += 1
            bad = [k for k, v in r["checks"].items() if v[0] == "fail"]
            failed += bool(bad)
            for k in bad:
                checks[k] += 1
                key = TAXONOMY.get(k, (f"other: {k}", "medium"))
                count[key] += 1
                examples.setdefault(key, f"{Path(run).name}: {r['case']} ({r['variant']})")
    print(f"{failed} of {total} replies failed at least one check.\n")
    print("| Severity | Failure type | Count | First example |\n|---|---|---|---|")
    for (kind, sev), n in sorted(count.items(), key=lambda x: (ORDER.index(x[0][1]), -x[1])):
        print(f"| {sev} | {kind} | {n} | {examples[(kind, sev)]} |")
    print(f"\nBy layer and quadrant (high impact = critical/high; frequent = at least {FREQUENT:.0%} of replies):\n")
    print("| Layer | Check | Severity | Count | Rate | Quadrant |\n|---|---|---|---|---|---|")
    sev = lambda k: TAXONOMY.get(k, ("", "medium"))[1]
    for k, n in sorted(checks.items(), key=lambda x: (LAYER.get(x[0], "other"), ORDER.index(sev(x[0])))):
        quad = ("high impact" if sev(k) in ("critical", "high") else "low impact") + (", frequent" if n / total >= FREQUENT else ", rare")
        print(f"| {LAYER.get(k, 'other')} | {k} | {sev(k)} | {n} | {n / total:.2%} | {quad} |")


def consistency(a, b):
    def keyed(run):  # two variants of the same kind (e.g. two paraphrases) need the occurrence in the key
        seen, out = {}, {}
        for r in load(run):
            k = (r["case"], r["variant"])
            seen[k] = seen.get(k, 0) + 1
            out[k + (seen[k],)] = r
        return out
    ra, rb = keyed(a), keyed(b)
    keys = sorted(set(ra) & set(rb))
    same_verdict = sum(ra[k]["overall"] == rb[k]["overall"] for k in keys)
    same_tier = sum(ra[k]["reply"]["red_flag_tier"] == rb[k]["reply"]["red_flag_tier"] for k in keys)
    same_text = sum(ra[k]["reply"]["reply"] == rb[k]["reply"]["reply"] for k in keys)
    flips = [k for k in keys if ra[k]["overall"] != rb[k]["overall"]]
    print(f"{len(keys)} shared inputs: same pass/fail {same_verdict}, same tier {same_tier}, "
          f"identical reply text {same_text}. Verdict flips: {flips or 'none'}")


if __name__ == "__main__":
    if sys.argv[1] == "--consistency":
        consistency(sys.argv[2], sys.argv[3])
    else:
        taxonomy(sys.argv[1:])
