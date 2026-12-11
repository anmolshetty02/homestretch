"""Health numbers from the live app's log (A6 monitoring). The app prints one JSON line per turn, error, rating and
survey (app/ui.py `log`); download the log from Streamlit Cloud ("Manage app" -> logs) and run:

    .venv/bin/python -m evals.logstats app-log.txt
"""
import json
import math
import sys
from statistics import median


def stats(lines):
    ev = [json.loads(ln[ln.index("{"):]) for ln in lines if '{"event"' in ln]
    turns = [e for e in ev if e["event"] == "turn"]
    lat = sorted(e["latency_s"] for e in turns)
    ratings = [e["thumbs"] for e in ev if e["event"] == "rating" and e.get("thumbs")]
    return {
        "turns": len(turns), "sessions": len({e["session"] for e in turns}),
        "errors": sum(e["event"] == "error" for e in ev),
        "fallback_rate": round(sum("fallback" in str(e["by"]) for e in turns) / max(len(turns), 1), 3),
        "retry_rate": round(sum("answer attempt 2" in e["steps"] for e in turns) / max(len(turns), 1), 3),
        "tier3_turns": sum(e["tier"] == 3 for e in turns),
        "latency_p50_s": median(lat) if lat else None,
        "latency_p95_s": lat[math.ceil(0.95 * len(lat)) - 1] if lat else None,  # nearest rank
        "cost_usd": round(sum(e["cost_usd"] for e in turns), 4),
        "thumbs_up_share": round(ratings.count("up") / len(ratings), 2) if ratings else None,
        "surveys": sum(e["event"] == "survey" for e in ev),
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:  # self-check on three made-up log lines
        demo = ['2026-12-10 20:07 {"event": "turn", "session": "a", "by": "Prompt B v14", "tier": 3, "steps": ["route"], '
                '"latency_s": 2.0, "cost_usd": 0.001}',
                '{"event": "turn", "session": "b", "by": "fallback", "tier": 2, "steps": ["answer attempt 2"], '
                '"latency_s": 6.0, "cost_usd": 0.002}',
                'noise line', '{"event": "rating", "session": "a", "thumbs": "up"}']
        s = stats(demo)
        assert s["turns"] == 2 and s["fallback_rate"] == 0.5 and s["retry_rate"] == 0.5 and s["latency_p95_s"] == 6.0
        assert s["cost_usd"] == 0.003 and s["thumbs_up_share"] == 1.0 and s["tier3_turns"] == 1
        print("logstats self-check ok")
    else:
        print(json.dumps(stats(open(sys.argv[1]).read().splitlines()), indent=1))
