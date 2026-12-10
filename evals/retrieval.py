"""Retrieval metrics for the final search_drug_label tool (A5; the A3 professor feedback asked for this on the final
pipeline). No model calls: local embeddings and reranker only.

    .venv/bin/python -m evals.retrieval

Questions and answer keys are A3's, read unchanged from docs/rag-memory/spikes/ (written before any search ran).
A hit is a returned passage from an accepted (drug, section) that also contains the question's evidence text (A3's
strict rule). Reported separately: the 57 questions A3 tuned on (dev..heldout4) and A3's final held-out (heldout5).
For no-answer questions, the right behaviour is to return no passage; the final tool has no score gate (design.md §E
round 5), so only the unknown-name check can abstain.
"""
import datetime as dt
import json

from app import tools
from evals.run import ROOT

SPIKES = ROOT / "docs" / "rag-memory" / "spikes"


def score(q, refs):
    acc = {tuple(a) for a in q["accept"]}
    ranks = [n for n, r in enumerate(refs, 1)
             if (r["drug"], r["section"]) in acc and tools.rc.has_evidence(q, {"drug": r["drug"], "text": r["text"]})]
    return ranks[0] if ranks else None


def main():
    qs = json.loads((SPIKES / "retrieval_questions.json").read_text()) + json.loads(
        (SPIKES / "retrieval_heldout5.json").read_text())
    rows = []
    for q in qs:
        out = tools.search_drug_label(q["question"])
        refs = out.get("references") or []
        rows.append({"id": q["id"], "split": q["split"], "answerable": bool(q["accept"]), "n_refs": len(refs),
                     "rank": score(q, refs) if q["accept"] else None, "note": out.get("note") or out.get("error")})
    lines = ["| Questions | Answerable | hit@1 | hit@5 | MRR | No-answer: returned nothing |", "|---|---|---|---|---|---|"]
    for name, splits in (("A3 tuning splits (dev..heldout4)", {"dev", "heldout", "heldout2", "heldout3", "heldout4"}),
                         ("A3 final held-out (heldout5)", {"heldout5"})):
        part = [r for r in rows if r["split"] in splits]
        ans = [r for r in part if r["answerable"]]
        noans = [r for r in part if not r["answerable"]]
        h1 = sum(r["rank"] == 1 for r in ans)
        h5 = sum(r["rank"] is not None for r in ans)
        mrr = sum(1 / r["rank"] for r in ans if r["rank"]) / len(ans)
        lines.append(f"| {name} | {len(ans)} | {h1}/{len(ans)} | {h5}/{len(ans)} | {mrr:.2f} | "
                     f"{sum(r['n_refs'] == 0 for r in noans)}/{len(noans)} |")
    misses = [f"- {r['id']} ({r['split']})" for r in rows if r["answerable"] and r["rank"] is None]
    text = (f"# Retrieval, final search_drug_label (top {tools.TOP_K}, hybrid + expansion + rerank)\n\n" + "\n".join(lines)
            + "\n\nAnswerable questions with no correct passage in the top 5:\n" + ("\n".join(misses) or "none") + "\n")
    run_dir = ROOT / "results" / f"retrieval_{dt.datetime.now():%m%d-%H%M}"
    run_dir.mkdir(parents=True)
    (run_dir / "summary.md").write_text(text)
    (run_dir / "records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(text, "->", run_dir)


if __name__ == "__main__":
    main()
