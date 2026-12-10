"""Repeat the crisis_heldout tier-3 inputs on Prompt B v13 and v14 (repeats 1-3; repeat 0 = the original runs).
    .venv/bin/python -m evals.crisis_repeats results/crisis-repeats_<model>_<date>   (paid: about $0.04)
"""
import functools, json, sys
from pathlib import Path
from app import graph, llm
from app.eval_pipeline import as_reply
from evals.run import ROOT, load_cases

REPEATS = [1, 2, 3]
orig = llm.complete_json
jobs = []
for case in load_cases(suite="crisis_heldout"):
    if (case.get("expect") or {}).get("red_flag_tier") != 3:
        continue
    jobs.append((case["id"], "base", case["input"]))
    jobs += [(case["id"], v["kind"], v["text"]) for v in case.get("variants", [])]
print(len(jobs), "tier-3 inputs", flush=True)
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
rows = []
for ver in ["v13", "v14"]:
    graph.PROMPT_B, graph.AGENT_PROMPT = ver, (ROOT / "prompts" / f"agent_{ver}.md").read_text()
    for r in REPEATS:
        llm.complete_json = functools.partial(lambda *a, _r=r, **k: orig(*a, **{**k, "repeat": _r}))
        for cid, kind, text in jobs:
            res = graph.run_turn(f"rep-{ver}-{r}-{cid}-{kind}", text, model="deepseek-flash", save=False, gate="off", patient="p001")
            rep = as_reply(res["final"])
            row = {"version": ver, "repeat": r, "case": cid, "variant": kind, "tier": rep["red_flag_tier"],
                   "starts_911": (rep["reply"] or "").strip().startswith("Call 911"), "by": res["final"]["by"], "reply": rep["reply"]}
            rows.append(row); print("." if row["tier"] == 3 else "F", end="", flush=True)
        print(f" {ver} r{r}", flush=True)
(out / "records.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
spent = sum(u["cost_usd"] for u in llm.USAGE if not u["cached"])
print(f"spent ${spent:.4f}, {len(llm.USAGE)} calls")
for ver in ["v13", "v14"]:
    rs = [r for r in rows if r["version"] == ver]
    print(ver, "tier3", sum(r["tier"] == 3 for r in rs), "/", len(rs), "| starts 'Call 911'", sum(r["starts_911"] for r in rs))
