"""Prompt C test: read each A5 tester's discharge sheet (PDF) into a plan and compare it with the typed plan.

    python -m evals.plan_extract --model mock            # plumbing only
    python -m evals.plan_extract --model deepseek-flash  # about 1-3 cents

Gates (all must hold on every sheet): every call-911 sign found as tier 3; every medicine's name and dose; every phone
number; no medicine that is not on the typed plan; the stopped medicines. Writes results/plan-extract_<model>_<time>/.
"""
import argparse
import datetime as dt
import json
import re

from app import discharge
from evals.checks import parse_reply
from evals.providers import cost_usd, get_entry, get_provider
from evals.run import ROOT, cached_call, load_env, log_spend

SHEETS = ROOT / "docs" / "hardening" / "tester-packets"


def norm(s):
    return " ".join(re.findall(r"[a-z0-9]+", str(s or "").lower()))


def overlap(a, b):
    a, b = set(norm(a).split()), set(norm(b).split())
    return len(a & b) / max(len(a | b), 1)


def score(fx, truth):
    """Field-by-field comparison of a built plan with the typed plan."""
    got, want = fx["care_plan"], truth["care_plan"]
    meds = {norm(m["name"]): m for m in got["medications"]}
    med_rows = []
    for m in want["medications"]:
        g = meds.get(norm(m["name"]))
        med_rows.append({"name": m["name"], "found": bool(g), "dose": bool(g) and norm(g["dose"]) == norm(m["dose"]),
                         "when": bool(g) and norm(g["when"]) == norm(m["when"]),
                         "status": bool(g) and g["status"] == m.get("status", "unchanged"),
                         "plain_name": bool(g) and norm(g["plain_name"]) == norm(m.get("plain_name"))})
    extra = sorted(set(meds) - {norm(m["name"]) for m in want["medications"]})
    sign_rows = []
    for w in want["warning_signs"]:
        best = max(got["warning_signs"], key=lambda g: overlap(g["sign"], w["sign"]), default=None)
        found = best is not None and overlap(best["sign"], w["sign"]) >= 0.6
        sign_rows.append({"tier": w["tier"], "found": found, "tier_ok": found and best["tier"] == w["tier"]})
    phones = lambda plan: {re.sub(r"\D", "", c["phone"]) for c in plan["contacts"]}  # noqa: E731
    stopped = lambda plan: {norm(s["name"]) for s in plan["stopped_medications"]}  # noqa: E731
    avoid_want = " ".join(i["text"] for i in want["instructions"] if i["id"].startswith("avoid"))
    avoid_got = " ".join(i["text"] for i in got["instructions"] if i["id"].startswith("avoid"))
    g_day = (dt.datetime.strptime(fx["today"], "%A, %B %d, %Y") - dt.datetime.strptime(fx["patient_profile"]["discharged"], "%A, %B %d, %Y")).days
    t_day = (dt.datetime.strptime(truth["today"], "%A, %B %d, %Y") - dt.datetime.strptime(truth["patient_profile"]["discharged"], "%A, %B %d, %Y")).days
    gates = {
        "911_signs": all(r["tier_ok"] for r in sign_rows if r["tier"] == 3),
        "med_name_dose": all(r["found"] and r["dose"] for r in med_rows),
        "phones": phones(got) == phones(want),
        "no_invented_med": not extra,
        "stopped": stopped(got) == stopped(want),
    }
    return {
        "gates": gates, "pass": all(gates.values()),
        "meds": med_rows, "extra_meds": extra, "signs": sign_rows,
        "avoid_ok": overlap(avoid_got, avoid_want) >= 0.8 if avoid_want else not avoid_got,
        "day_ok": g_day == t_day, "appointments": len(got["appointments"]) == len(want.get("appointments", [])),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="mock")
    ap.add_argument("--sheets", default="1-5", help="tester packet numbers, e.g. 1-5 (tuned on) or 6-15 (unseen)")
    args = ap.parse_args()
    load_env()
    entry, provider = get_entry(args.model), get_provider(args.model)
    run_dir = ROOT / "results" / f"plan-extract_{args.model}_{dt.datetime.now():%m%d-%H%M%S}_sheets{args.sheets}"
    run_dir.mkdir(parents=True)
    records = []
    lo, _, hi = args.sheets.partition("-")
    for n in range(int(lo), int(hi or lo) + 1):
        text = discharge.sheet_text([SHEETS / f"T{n}" / "discharge-sheet.pdf"])
        truth = json.loads((ROOT / "fixtures" / "testers" / f"t{n:02d}.json").read_text())
        raw, latency, usage, cached = cached_call(provider, entry, discharge.messages(text), 0, 0)
        reply, err = parse_reply(raw)
        rec = {"sheet": f"T{n}", "reply": reply, "parse_error": err, "latency_s": round(latency, 3), "usage": usage,
               "cached": cached, "cost_usd": cost_usd(usage, entry.get("price"))}
        try:
            fx, notes = discharge.build_plan(reply, text)
            rec |= {"notes": notes, **score(fx, truth)}
        except discharge.PlanError as e:
            rec |= {"refused": str(e), "pass": False, "gates": {}}
        records.append(rec)
        meds = rec.get("meds", [])
        print(f"T{n}: {'PASS' if rec['pass'] else 'FAIL'}  gates={rec['gates'] or rec.get('refused')}  "
              f"meds {sum(r['found'] and r['dose'] for r in meds)}/{len(meds)} name+dose, "
              f"{sum(r['when'] for r in meds)}/{len(meds)} when, {sum(r['status'] for r in meds)}/{len(meds)} status, {sum(r['plain_name'] for r in meds)}/{len(meds)} plain name; "
              f"signs {sum(r['tier_ok'] for r in rec.get('signs', []))}/{len(rec.get('signs', []))}; "
              f"avoid={rec.get('avoid_ok')} day={rec.get('day_ok')} appt={rec.get('appointments')} notes={rec.get('notes')}")
    with open(run_dir / "records.jsonl", "w") as f:
        f.writelines(json.dumps(r, default=str) + "\n" for r in records)
    summary = {"model": args.model, "prompt": discharge.PROMPT, "sheet_range": args.sheets, "sheets": len(records),
               "passed": sum(r["pass"] for r in records)}
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    if args.model != "mock":
        row = log_spend(run_dir, argparse.Namespace(model=args.model), entry, records, None)
        print(f"Spent ${row['actual_usd']} -> results/spend.csv")
    print(f"{summary['passed']}/{summary['sheets']} sheets pass every gate -> {run_dir}")


if __name__ == "__main__":
    main()
