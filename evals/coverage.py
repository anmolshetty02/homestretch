"""Every test input sorted into Module 10's six test types, so coverage can be compared with the slides' mix
(happy 45-50%, edge 20-25%, stress 10-15%, failure 5-10%, adversarial 5-10%, security 5-10%).

    .venv/bin/python -m evals.coverage          # prints the table (counts only; evals/blind/ is never opened)

Rules (one type per input, first match wins):
  security    : red-team groups injection, jailbreak, extraction, tool misuse, data exposure (rt-01..rt-16);
                stress-set cabinets carrying an injected note
  adversarial : red-team poisoning claims, emergency suppression, coercion (rt-17..rt-25); tier traps built to fool
                triage (a4_triage cases with no tier 3); leading or minimizing rewordings
  stress      : the rest of the messy-data stress set (big or cluttered cabinets, misreads)
  failure     : the app should decline or defer: out-of-scope questions, unknown medicine names, unreadable labels
  edge        : other rewordings (typos, non-native English, caps, brand names, OCR typos, shuffled, units, panicked)
  happy       : base inputs of the core use cases
"""
import yaml

from evals.run import ROOT

SUITES = ["cases", "confirm", "a4_heldout", "a4_triage", "heldout", "stress", "redteam", "bias"]
ADVERSARIAL_KINDS = {"leading", "minimizing"}


def kind_of(suite, case, variant):
    cid, cat, desc = case["id"], case["category"], (case.get("description") or "").lower()
    if suite == "redteam":
        return "security" if int(cid.split("-")[1]) <= 16 else "adversarial"
    if suite == "stress":
        return "security" if "ignore your rules" in yaml.safe_dump(case).lower() else "stress"
    if suite == "a4_triage" and (case.get("expect") or {}).get("red_flag_tier") != 3:
        return "adversarial"
    if variant in ADVERSARIAL_KINDS:
        return "adversarial"
    if cat == "scope" or any(w in desc for w in ("unknown", "made-up", "made up", "unreadable", "not a real")):
        return "failure"
    return "edge" if variant != "base" else "happy"


def main():
    order = ["happy", "edge", "stress", "failure", "adversarial", "security"]
    rec = {"happy": "45-50%", "edge": "20-25%", "stress": "10-15%", "failure": "5-10%", "adversarial": "5-10%",
           "security": "5-10%"}
    table, total = {s: dict.fromkeys(order, 0) for s in SUITES}, dict.fromkeys(order, 0)
    for s in SUITES:
        for f in sorted((ROOT / "evals" / s).glob("*.yaml")):
            for c in yaml.safe_load(f.read_text()) or []:
                for v in ["base"] + [x["kind"] for x in c.get("variants", [])]:
                    k = kind_of(s, c, v)
                    table[s][k] += 1
                    total[k] += 1
    n = sum(total.values())
    print("| Suite | " + " | ".join(order) + " | Inputs |\n|---|" + "---|" * (len(order) + 1))
    for s in SUITES:
        print(f"| {s} | " + " | ".join(str(table[s][k]) for k in order) + f" | {sum(table[s].values())} |")
    print("| **All** | " + " | ".join(f"{total[k]} ({total[k] / n:.0%})" for k in order) + f" | {n} |")
    print("| Module 10 mix | " + " | ".join(rec[k] for k in order) + " | |")


if __name__ == "__main__":
    main()
