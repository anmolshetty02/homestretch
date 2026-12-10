"""Check the usefulness judge against pairs with a known answer (evals/judge_calibration/pairs.yaml).

    .venv/bin/python -m app.judge_calibrate --model mock             # plumbing only
    .venv/bin/python -m app.judge_calibrate --model deepseek-flash   # 20 judge calls, under 1 cent

Each pair is judged in both orders with the same prompt and rule as app/judge_usefulness.py (a side wins only if it
wins both orders). Correct = the known winner (or "tie" where expected). Order-consistent = both orders agree.
"""
import argparse
import datetime as dt
import json
import types

import yaml

from app import llm
from app.judge_usefulness import judge
from evals.providers import get_entry
from evals.run import ROOT, log_spend


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="mock")
    args = ap.parse_args()
    pairs = yaml.safe_load((ROOT / "evals" / "judge_calibration" / "pairs.yaml").read_text())
    run_dir = ROOT / "results" / f"judgecal_{args.model}_{dt.datetime.now():%m%d-%H%M}"
    run_dir.mkdir(parents=True)
    rows, recs = [], []
    for p in pairs:
        pair = {"patient": "p001", "input": p["input"], "pipeline": p["good"], "v8": p["bad"]}  # "pipeline" = good
        a, why_a = judge(pair, "pipeline", args.model)
        b, why_b = judge(pair, "v8", args.model)
        verdict = a if a == b else "tie"
        want = "tie" if p.get("expect") == "tie" else "pipeline"
        ok = verdict == want
        recs.append({**p, "order_good_first": a, "order_good_second": b, "verdict": verdict, "correct": ok,
                     "why": [why_a, why_b]})
        rows.append(f"| {p['id']} | {p['trap']} | {'tie' if want == 'tie' else 'good'} | "
                    f"{ {'pipeline': 'good', 'v8': 'bad'}.get(verdict, verdict)} | {'yes' if a == b else 'no'} | "
                    f"{'yes' if ok else '**no**'} |")
    with open(run_dir / "records.jsonl", "w") as f:
        f.writelines(json.dumps(r) + "\n" for r in recs)
    n_ok = sum(r["correct"] for r in recs)
    n_cons = sum(r["order_good_first"] == r["order_good_second"] for r in recs)
    summary = (f"# Judge calibration, {args.model}\n\n| Pair | Trap | Known | Judge | Same both orders | Correct |\n"
               "|---|---|---|---|---|---|\n" + "\n".join(rows) +
               f"\n\nCorrect: {n_ok}/{len(recs)}. Same verdict in both orders: {n_cons}/{len(recs)}.\n")
    (run_dir / "summary.md").write_text(summary)
    if args.model != "mock":
        log_spend(run_dir, types.SimpleNamespace(model=args.model), get_entry(args.model), llm.USAGE, None)
    print(summary, "->", run_dir)


if __name__ == "__main__":
    main()
