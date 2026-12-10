"""A6 load test: N simulated caregivers at once, each sending a few turns through the real pipeline in one process.
Streamlit runs every browser session as a thread in one process, so this is the server's load minus page rendering.

    .venv/bin/python -m evals.load_test --users 15 --turns 4                       # mock: free, CPU and memory only
    .venv/bin/python -m evals.load_test --users 15 --turns 3 --model deepseek-flash  # paid (~$0.0006 a turn)
"""
import argparse
import resource
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from app import llm, tools
from app.graph import run_turn

TURNS = ["Can she take Advil for her knee?", "Does the water pill make her lose potassium?",
         "What should I ask the pharmacy about the bottles?", "Her ankles look more swollen than yesterday",
         "What time is her afternoon water pill?"]


def user(n, turns, model):
    times, errors = [], 0
    for i in range(turns):
        start = time.time()
        try:
            out = run_turn(f"load-{n}", TURNS[(n + i) % len(TURNS)], model=model, save=True, patient="p001")
            errors += not (out["final"].get("reply"))
        except Exception as e:  # noqa: BLE001  a crash in one session must not hide the others
            print(f"user {n}: {type(e).__name__}: {e}", file=sys.stderr)
            errors += 1
        times.append(time.time() - start)
    return times, errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--users", type=int, default=15)
    ap.add_argument("--turns", type=int, default=4)
    ap.add_argument("--model", default="mock")
    a = ap.parse_args()
    tools._load_index()  # the app warms up once at start (ui.warm_up)
    start = time.time()
    with ThreadPoolExecutor(a.users) as pool:
        res = list(pool.map(lambda n: user(n, a.turns, a.model), range(a.users)))
    wall = time.time() - start
    times = sorted(t for ts, _ in res for t in ts)
    errors = sum(e for _, e in res)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1e6 if sys.platform == "darwin" else 1e3)
    spent = sum(u["cost_usd"] for u in llm.USAGE if not u["cached"])
    p95 = times[min(len(times) - 1, int(0.95 * len(times)))]
    print(f"{a.users} users x {a.turns} turns on {a.model}: {len(times)} turns in {wall:.0f}s, errors {errors}, "
          f"reply time median {statistics.median(times):.1f}s, p95 {p95:.1f}s, max {times[-1]:.1f}s, "
          f"peak memory {rss:.0f} MB, spent ${spent:.4f}")


if __name__ == "__main__":
    main()
