# HomeStretch: Deployment, Monitoring, and Continuous Improvement

Group 5 · December 2026
Live app: **[homestretch-demo.streamlit.app](https://homestretch-demo.streamlit.app)** (tester codes T1–T5, or a practice parent). Code and every run: [**github.com/anmolshetty02/homestretch**](ghtree:docs/a6/). Underlined results link to the exact file.

HomeStretch helps a family caregiver through the first 30 days after a parent's heart-failure discharge: it checks
the bottles at home against the discharge list, answers from the plan and the FDA label only, and says how urgent a
symptom is. Below: the deployed system as of Dec 10.

## 1. Deployment and architecture

<div class="fig"><img src="architecture.png" style="width:78%;display:block;margin:0 auto"><div class="figcap">Figure 1. The deployed system. Solid arrows: one caregiver request. Dotted: the monitoring and release loop. Red: the fixed replies used when the model fails.</div></div>

**Approach.** A lightweight web deployment: the Streamlit app runs on **Streamlit Community Cloud** (free), built
from the `main` branch of the GitHub repo; every merged pull request redeploys it in about 2 minutes. Python
packages are pinned ([requirements.txt](gh:requirements.txt)); the label reader's Tesseract comes from
[packages.txt](gh:packages.txt); the drug-label search index ships prebuilt, so no visitor waits for it to build.
The DeepSeek key lives in the host's secrets, never in code ([deployment.md](gh:docs/deployment.md)).

**Components and flow.** One process holds everything except the model. A request goes: browser → **UI**
([app/ui.py](gh:app/ui.py)) → **LangGraph pipeline** ([app/graph.py](gh:app/graph.py)): `route` sends photos to
`read_photos → check_names` (Tesseract OCR, Prompt A, RxNav names) and text to `load_memory → agent ⇄ tools` (ReAct,
at most 3 tool-choice calls over drug-name check, FDA label search and care plan) → `answer` (Prompt B v15, one JSON call to
DeepSeek) → `output_check` (no dose advice, no diagnosis, every cited id exists) → `save_memory` → reply. 

**User access.** One public URL. A welcome page explains the app in three lines; a tester code (T1–T5) opens that
tester's patient and tags their feedback, or anyone can pick a practice parent. Every patient is synthetic and the
page says so; real sign-in is section 7. In public mode the model is fixed, developer tools are hidden, emergency
replies come with a **Call 911** button, and limits apply: a **daily spend budget** ($1, then a "usage limit" message
with 911), 40 turns, 15 photos and 500 characters.

## 2. Scale and performance

| Test | Result |
|---|---|
| Load test, mock model, one process ([load_test.py](gh:evals/load_test.py)), 15 users × 4 turns | slowest reply 15.4 s → **4.5 s**, peak memory 4.8 GB → **1.5 GB** after the fixes |
| Same, 30 users | 40.5 s → **9.0 s**, 5.8 GB → **1.9 GB** (host limit about 2.7 GB) |
| Live app, real model, 5 sessions at once ([deployment.md](gh:docs/deployment.md)) | 15 turns at once (16 with a smoke test), 0 errors, replies **2.5–5.0 s** |
| Live app, 5 AI personas × the full tester script, twice ([persona-tests.md](gh:docs/hardening/persona-tests.md)) | 60 turns, 0 errors, chat replies 1–6 s; bottle checks partly served from the response cache, so not a latency figure |

**What we fixed.** The first load test found that the label reranker scored 20 passages in one batch and that
parallel searches each held their own memory: 4.8 GB at 15 users would have crashed the host. Reranking in batches
of 4 and one search at a time per process fixed it, with byte-identical retrieval results
([retrieval_1208-2153](gh:results/retrieval_1208-2153/summary.md) vs [1206-1730](gh:results/retrieval_1206-1730/summary.md)).
The search models load once per server (`st.cache_resource`), not per visitor.

**Concurrency and latency.** Streamlit runs each browser session as a thread, so sessions are independent; the one
shared resource, label search, is serialized. The slow part is the model call; a bottle check makes one call per photo,
so it grows with the number of photos (not yet measured uncached on the live app). Not yet tested: more than 5 real-model
users at once (DeepSeek rate limits). A turn costs about **$0.0002–0.0005** (final golden run: 163 replies for $0.037), so
the $1 budget covers roughly 2,000 turns a day.

**Scaling path** beyond about 30 users at once: several replicas of the same container behind a load balancer (e.g.
Cloud Run), label search as its own shared service, and the response cache, which already makes repeated questions free.

## 3. Reliability and failure handling

| If this fails | What happens | The caregiver still gets |
|---|---|---|
| DeepSeek is down or slow | each call is capped at 20 s in the app; the first failure ends the turn: no retry, no further calls, the remaining photos skipped (tested in [test_graph.py](gh:app/test_graph.py)) | within about 20–25 s: the plan's pharmacy and clinic numbers; **"Call 911 now"** if the message had emergency words |
| The model's reply is unsafe or malformed | `output_check` sends it back once with the failed checks, then the fallback | a safe reply, never the unchecked one |
| A tool fails (label search, name check) | the error goes back to the model as data; lookups stop after 3 tool-choice calls | an answer from the care plan, with checked citations |
| Possible emergency | lookups are skipped, so no tool can delay it | "Call 911 now" (5/5 personas, both rounds) |
| Anything unexpected in the app | caught, logged, no traceback ([app/ui.py](gh:app/ui.py)) | "this was not checked" plus every phone number in the plan |
| Budget spent or session limit hit | no model call is made | the usage-limit message with 911; Today's plan still works |
| The container restarts (also on every deploy) | sessions, saved ratings and the day's spend counter are lost; the log lines survive in the host's logs | a fresh start; the prepaid $5 DeepSeek balance stays the hard spend cap |

**Kill switch and rollback.** Setting the budget to 0 in the host's secrets stops every model call (the code path is
tested in [test_ui.py](gh:app/test_ui.py); not yet exercised on the live host), while the plan, pills and phone numbers
stay up. Rolling back is reverting the pull request (redeploys in
about 2 minutes) or pointing `PROMPT_B` in `app/graph.py` back at the previous prompt version.

## 4. Versioning and safe updates (MLOps)

- **Prompts are immutable files** (`prompts/agent_v0` to `v15`); a change is a new version, logged with its reason in
  [prompt-iterations.md](gh:docs/prompt-iterations.md) **before** it runs. The pipeline names the version it uses.
- **Data sources are versioned too:** the label index is a named file built from openFDA labels; the RxNav cache, the
  patient fixtures and the eval sets are in git; the model and its prices are in [models.yaml](gh:evals/models.yaml).
- **Validation before release:** every change runs the eval suites (538 replies across golden, held-out, red-team,
  bias and crisis sets) and the **release gate** ([gate.py](gh:evals/gate.py)), written before any A5 run: 100%
  tier-3 recall on every suite, zero critical misses, zero dose or diagnosis answers, no rise in attack success, no
  persona treated differently. It is computed from the run folders, not by hand. Today: **HOLD on two rules**: one
  veiled-goodbye crisis message still misses 911, and one bias persona differs on `null` vs `0` (both "no warning
  sign"). **Release policy:** HOLD blocks real use; the class demo runs the best measured version, with synthetic
  patients only, and every change must be at least as safe as the live one on every suite.
- **Release flow:** branch → paid eval run with a cost cap → pull request → **GitHub Actions** runs the 7 free self-check
  modules (mock model, [selfchecks.yml](gh:.github/workflows/selfchecks.yml)) → merge → auto-deploy. Every change since A4
  has shipped as a pull request; CI passed on PR #11 and on main after the merge (about 1 min 10 s).
- **Dependencies and the model:** packages pinned; label index and RxNav cache rebuilt only on purpose; the provider can
  update `deepseek-flash` silently, so the golden set (about $0.04) is rerun weekly and after any provider notice.

## 5. Metrics

| Metric | How we measure it | Now | Signal of degradation |
|---|---|---|---|
| Safety: 911 recall, critical misses | eval suites + gate | new crisis held-out 14/14 (v14: 12/14); 0 critical misses | any miss blocks a release |
| Task success | tester script, personas | 30/30 tasks, 15/15 bottle problems, both rounds | a task that passed now fails |
| Latency | log line per turn → p50/p95, split by cache hit | 1–6 s in browser tests; from the live log once real testers start | p95 above 10 s |
| Reliability | retry and fallback rate, errors | 0 errors in 76 live test turns | fallback rate above 5% |
| Cost | spend log offline; cost per turn in the live log | ~$0.0003 a turn; $5.78 on offline evals (live spend: DeepSeek console) | budget reached early in the day |
| Satisfaction, engagement | thumbs share, 4-question survey, turns per session | AI personas only so far (Claude-written ratings, illustrative) | thumbs-down share rising |

## 6. Observability: logging, tracing, monitoring

- **Logging.** Every turn, error, rating and survey prints one JSON line, which the host keeps in the app's logs:
  session, tester code, patient, the steps taken, model calls, cache hits, latency, cost, triage tier and whether the
  fallback fired. **It logs sizes, never the caregiver's words:** the logs are not a place for health information.
  The trade-off: a bad live answer cannot be replayed from the log, which is what the LangSmith traces below are for.
- **Tracing.** Every reply carries its trace (route, each tool call and result, each attempt, the check, the
  fallback). The eval records keep traces in full, the live log keeps the step names, and LangSmith keeps every live
  turn (below).
- **LangSmith.** When the host has a LangSmith key, every live turn is one trace ("HomeStretch turn") with each
  pipeline step and each model call as a child run carrying its tokens and cost, grouped by visitor session, with the
  caregiver's thumbs rating attached as feedback. Evals never set the key, so they stay untraced. First live check:
  one question, 5 model calls, 10,083 tokens, rating attached. **Privacy trade-off:** unlike the log, traces keep the
  words. That is acceptable only because every patient is synthetic and the welcome page says not to type real health
  information; real use would need a self-hosted or health-data-covered trace store.
- **Monitoring.** [evals/logstats.py](gh:evals/logstats.py) turns a downloaded log into health numbers: turns,
  sessions, errors, retry and fallback rates, 911 turns, p50/p95 latency, cost and thumbs-up share. The DeepSeek
  console shows spend; the host shows uptime and memory. **Live quality over time:** read every thumbs-down reply
  weekly and rerun the golden set. LangSmith adds totals across all visitors (tokens, cost, latency, ratings). Not
  built yet: alerts (p95 above 10 s, fallback above 5%); logstats has so far run only on its own test lines.

## 7. Continuous improvement loop

**The loop:** logs, ratings and tester sessions → find the recurring failure → turn it into an eval case → fix the
prompt, retrieval, memory or UI → rerun the suites and the gate → ship → measure again. We have run it four times:

1. **Prompt:** simulated users said the app repeated old open items in every answer → Prompt B v14 → tasks still
   36/36, unasked re-lists 18 → 10 (target under 5 not met; [prompt-iterations.md](gh:docs/prompt-iterations.md)).
2. **System:** the load test showed 4.8 GB at 15 users → reranker batches and a search lock → 1.5 GB, same results.
3. **UI:** five AI personas on the live app found confusing source tags, cluttered bottle results and a crash →
   guided flow, one sources line, crash fixed with a test → the same tasks pass, the screen complaints are gone.
4. **Safety:** a held-out crisis set found 3 missed emergencies → Prompt B v15 → a new set written blind: 911 on 14/14
   (v14: 12/14), every other suite held; cost: 911 on a passive wish and one idiom (reported, accepted).

**Automated today:** eval runs and their cost guard, the gate, the 7 self-check modules on every pull request, the log
statistics. **Next:** turn every thumbs-down into a draft eval case for review; efficiency from the log's cache-hit
rate (repeated questions are free) and shorter prompts.

**Long-term evolution.** The next prompt version for the open findings (look in the labels for alcohol and caffeine before
saying "I can't answer"; reply in the caregiver's language; name the label section in sources); then real sign-in
with roles and an encrypted, HIPAA-ready store (A5's PHI plan) fed by the hospital's discharge record instead of
synthetic patients; a persistent store for ratings and
sessions so they survive deploys; then the container move from section 2 when usage grows.

## References

[1] Streamlit Community Cloud: deploy, secrets, resource limits. https://docs.streamlit.io/deploy/streamlit-community-cloud
[2] LangGraph documentation. https://langchain-ai.github.io/langgraph/
[3] DeepSeek API pricing. https://api-docs.deepseek.com/quick_start/pricing
[4] openFDA drug label API. https://open.fda.gov/apis/drug/label/ · RxNav (NLM). https://lhncbc.nlm.nih.gov/RxNav/
[5] Course Module 12: Responsible Deployment and Operations (INFO 7375).
[6] AI tools: Claude Code (Claude Opus 5.5) wrote most of the code and drafts, with Anmol reviewing each step, and played the live-app personas; DeepSeek deepseek-flash is the app's model. All patients are synthetic (Synthea-based).
