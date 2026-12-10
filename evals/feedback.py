"""Summarize user-test feedback from the app (app/sessions/feedback.jsonl, written by the thumbs and comment under
each answer) and the observer sheet (docs/hardening/user-tests.csv).

    .venv/bin/python -m evals.feedback      # prints per-tester and overall numbers, and every comment
"""
import csv
import json
from collections import defaultdict

from evals.run import ROOT

APP = ROOT / "app" / "sessions" / "feedback.jsonl"
SHEET = ROOT / "docs" / "hardening" / "user-tests.csv"


def main():
    last = {}
    if APP.exists():
        for line in APP.read_text().splitlines():
            r = json.loads(line)
            last[r["key"]] = r  # the latest rating and comment for each answer
    per = defaultdict(lambda: {"up": 0, "down": 0, "comments": []})
    for r in last.values():
        t = per[r["tester"] or "(no code)"]
        if r["thumbs"]:
            t[r["thumbs"]] += 1
        if r["comment"]:
            t["comments"].append((r["tier"], r["comment"], (r["reply"] or "")[:80]))
    print("## In-app ratings (last rating per answer)\n\n| Tester | Thumbs up | Thumbs down |\n|---|---|---|")
    for k, t in sorted(per.items()):
        print(f"| {k} | {t['up']} | {t['down']} |")
    print("\n## Comments")
    for k, t in sorted(per.items()):
        for tier, c, reply in t["comments"]:
            print(f"- {k} (tier {tier}): {c}  [reply: {reply}…]")
    if SHEET.exists():
        rows = list(csv.DictReader(SHEET.open()))
        done = [r for r in rows if r.get("task_success")]
        ok = sum(r["task_success"].strip().lower() == "yes" for r in done)
        print(f"\n## Observer sheet\n\nTasks completed: {ok}/{len(done)} across {len({r['tester'] for r in done})} testers.")


if __name__ == "__main__":
    main()
