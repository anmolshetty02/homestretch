# Deploying HomeStretch (A6)

Host: **Streamlit Community Cloud** (free, no card). Entry point `app/ui.py`; Python packages from `requirements.txt`
(pinned); the label-photo reader from `packages.txt` (`tesseract-ocr`). Tools run in-process; the MCP server is
not started, so its missing authentication (finding F3) is not reachable.

## Steps (about 15 minutes)

1. Push the repo to GitHub.
2. share.streamlit.io → sign in with GitHub → **Create app** → this repo, branch `main`, main file `app/ui.py`.
3. **Advanced settings** → Python: the newest offered (local development uses 3.14; 3.13 also works with these pins).
4. **Secrets** (paste, with the real key; never commit this):

   ```toml
   DEEPSEEK_API_KEY = "sk-..."
   HS_PUBLIC = "1"
   HS_DAILY_BUDGET_USD = "1.00"
   ```

   Streamlit exposes top-level secrets as environment variables, which is how the app reads them.
5. DeepSeek console: keep only a small prepaid balance (e.g. $5). That is the hard spending cap.
6. Deploy. The first visit loads the label-search models (about a minute); after that they stay in memory.

## What public mode changes (`HS_PUBLIC=1`, `app/ui.py`)

| Guard | Value | Why |
|---|---|---|
| Model | fixed to deepseek-flash; picker hidden | Nobody can switch to the pricier model |
| Daily budget | `HS_DAILY_BUDGET_USD` (default $1), then a "usage limit" message | Caps spend from one link shared with a class |
| Per session | 40 turns, 15 photos, 500 characters per message, 5 MB per photo | Abuse and cost limits |
| Trace panel, tools switch | hidden | The tools switch is process-wide; the trace is for developers |
| Replies | images removed, links shown as text | An injected image URL could carry text out (A5, OWASP LLM05) |
| Banner | synthetic patients only; not medical advice; call 911 | Nobody enters real health data |

## Load test (`evals/load_test.py`)

Simulated caregivers at once in one process (Streamlit runs each browser session as a thread), mock model:

| Users × turns | Before fixes: slowest reply, peak memory | After fixes |
|---|---|---|
| 15 × 4 | 15.4 s (p95), 4.8 GB | 4.5 s, 1.5 GB |
| 30 × 3–4 | 40.5 s (p95), 5.8 GB | 9.0 s, 1.9 GB |

Root cause: the reranker scored 20 passages in one batch, and parallel searches each held their own working memory.
Fixes in `app/tools.py`: rerank in batches of 4 (retrieval results byte-identical to A5:
`results/retrieval_1208-2153` vs `retrieval_1206-1730`), one search at a time per process, models loaded once
behind a lock. Streamlit Community Cloud allows up to about 2.7 GB, so 30 users fit with headroom.

## Live test (2026-12-10, https://homestretch-demo.streamlit.app, real DeepSeek Flash)

Five browser sessions at once (Playwright), each: one "Something feels wrong?" check, then two Ask questions.
15 turns at once (plus 1 earlier smoke-test turn: 16 in all), 0 errors, no exception on any page; every reply rendered with its sources and feedback box.

| Turn | Replies | Time to reply (browser, end to end) |
|---|---|---|
| "Something feels wrong?" | 5 | 2.9–5.0 s |
| Ask | 10 | 2.5–4.4 s |
| All five sessions done | | 15.8 s wall clock |

Spot check: a 4 lb weight gain got "Call the clinic today" (tier 2, the plan's 3 lb rule) with the clinic number; a
salt-substitute question cited both the care plan and the lisinopril label. Not tested live: more than 5 sessions
(the mock load test covers 30), photo uploads. Cost was not metered on the server (the app's counter is in memory);
at the offline runs' rate (simulated users: 413 calls, $0.17) the 16 turns cost about 1–2 cents; the DeepSeek usage page has the exact figure.
