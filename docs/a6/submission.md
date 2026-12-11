# HomeStretch: Deployment, Monitoring, and Continuous Improvement

Group 5 · A6 built by Anmol Shetty · December 2026
Live app: **[homestretch-demo.streamlit.app](https://homestretch-demo.streamlit.app)** (tester codes T1–T5, or a practice parent). Code and every run: [**github.com/anmolshetty02/homestretch**](ghtree:docs/a6/). Underlined results link to the exact file.

HomeStretch helps a family caregiver through the first 30 days after a parent's heart-failure discharge: it checks
the bottles at home against the discharge list, answers questions from the plan and the FDA label only, and says how
urgent a symptom is. A6 asks whether it runs for real people, stays up, and gets better over time. Everything below
is the deployed system as of Dec 10.

## 1. Deployment and architecture

<div class="fig"><img src="architecture.png" style="width:100%"><div class="figcap">Figure 1. The deployed system. Solid arrows: one caregiver request. Dotted: the monitoring and release loop. Red: the fixed replies used when the model fails.</div></div>

**Approach.** A lightweight web deployment: the Streamlit app runs on **Streamlit Community Cloud** (free), built
from the `main` branch of the GitHub repo; every merged pull request redeploys it in about 2 minutes. Python
packages are pinned ([requirements.txt](gh:requirements.txt)); the label reader's Tesseract comes from
[packages.txt](gh:packages.txt); the drug-label search index ships prebuilt, so no visitor waits for it to build.
The DeepSeek key lives in the host's secrets, never in code ([deployment.md](gh:docs/deployment.md)).

**Components and flow.** One process holds everything except the model. A request goes: browser → **UI**
([app/ui.py](gh:app/ui.py)) → **LangGraph pipeline** ([app/graph.py](gh:app/graph.py)): `route` sends photos to
`read_photos → check_names` (Tesseract OCR, Prompt A, RxNav names) and text to `load_memory → agent ⇄ tools` (ReAct,
at most 3 tool-choice calls over drug-name check, FDA label search and care plan) → `answer` (Prompt B v14, one JSON call to
DeepSeek) → `output_check` (no dose advice, no diagnosis, every cited id exists) → `save_memory` → reply. The key
transformations are OCR → structured bottles, retrieval → cited passages, and the model's JSON → the checked reply.

**User access.** One public URL. A welcome page explains the app in three lines; a tester code (T1–T5) opens that
tester's patient and tags their feedback, or anyone can pick a practice parent. Every patient is synthetic and the
page says so; real sign-in is section 7. In public mode the model is fixed, developer tools are hidden, and limits
apply: a **daily spend budget** ($1, then a "usage limit" message with 911), 40 turns, 15 photos and 500 characters.

## 2. Scale and performance

| Test | Result |
|---|---|
| Load test, mock model, one process ([load_test.py](gh:evals/load_test.py)), 15 users × 4 turns | slowest reply 15.4 s → **4.5 s**, peak memory 4.8 GB → **1.5 GB** after the fixes |
| Same, 30 users | 40.5 s → **9.0 s**, 5.8 GB → **1.9 GB** (host limit about 2.7 GB) |
| Live app, real model, 5 sessions at once ([deployment.md](gh:docs/deployment.md)) | 16 turns, 0 errors, replies **2.5–5.0 s** |
| Live app, 5 personas × the full tester script, twice ([persona-tests.md](gh:docs/hardening/persona-tests.md)) | 60 turns, 0 errors, replies 1–6 s, bottle checks 3–5 s for 3–12 photos |

**What we fixed.** The first load test found that the label reranker scored 20 passages in one batch and that
parallel searches each held their own memory: 4.8 GB at 15 users would have crashed the host. Reranking in batches
of 4 and one search at a time per process fixed it, with byte-identical retrieval results
([retrieval_1208-2153](gh:results/retrieval_1208-2153/summary.md) vs [1206-1730](gh:results/retrieval_1206-1730/summary.md)).
The search models load once per server (`st.cache_resource`), not per visitor.

**Concurrency and latency.** Streamlit runs each browser session as a thread, so sessions are independent; the one
shared resource, label search, is serialized. The slow part is the model call; OCR and search add little (a 12-photo
bottle check took 3–5 s end to end). A turn costs about **$0.0002–0.0005** (final golden run: 163 replies for $0.037), so
the $1 budget covers roughly 2,000 turns a day.

**Scaling path.** This host has one container, so beyond about 30 simultaneous users the next steps are: (1) move to
a container host with several replicas behind a load balancer (Cloud Run or similar, same code); (2) move label search
into its own service so replicas share it; (3) keep the response cache, which already makes repeated questions free.

## 3. Reliability and failure handling

| If this fails | What happens | The caregiver still gets |
|---|---|---|
| DeepSeek is down or slow (60 s timeout) | the call returns an error, the check fails, one retry, then `fallback_reply` | the plan's pharmacy and clinic numbers; **"Call 911 now"** if the message had emergency words |
| The model's reply is unsafe or malformed | `output_check` sends it back once with the failed checks, then the fallback | a safe reply, never the unchecked one |
| A tool fails (label search, name check) | the error goes back to the model as data; lookups stop after 3 tool-choice calls | an answer from the care plan, with checked citations |
| Possible emergency | lookups are skipped, so no tool can delay it | "Call 911 now" (5/5 personas, both rounds) |
| Anything unexpected in the app | caught, logged, no traceback ([app/ui.py](gh:app/ui.py)) | "this was not checked" plus every phone number in the plan |
| Budget spent or session limit hit | no model call is made | the usage-limit message with 911; Today's plan still works |
| A label is unreadable | fields marked "unreadable" | "ask the pharmacist" for that bottle |
| The container restarts | in-memory sessions are lost (known limit) | a fresh start; the patient data is bundled with the app |

**Kill switch and rollback.** Setting the budget to 0 in the host's secrets stops every model call as soon as the
app reloads its secrets, while the plan, pills and phone numbers stay up. Rolling back is reverting the pull request (redeploys in
about 2 minutes) or pointing `PROMPT_B` in `app/graph.py` back at the previous prompt version.

## 4. Versioning and safe updates (MLOps)

- **Prompts are immutable files** (`prompts/agent_v0` to `v14`); a change is a new version, logged with its reason in
  [prompt-iterations.md](gh:docs/prompt-iterations.md) **before** it runs. The pipeline names the version it uses.
- **Data sources are versioned too:** the label index is a named file built from openFDA labels; the RxNav cache, the
  patient fixtures and the eval sets are in git; the model and its prices are in [models.yaml](gh:evals/models.yaml).
- **Validation before release:** every change runs the eval suites (503 replies across golden, held-out, red-team,
  bias and crisis sets) and the **release gate** ([gate.py](gh:evals/gate.py)), written before any A5 run: 100%
  tier-3 recall, zero critical misses, zero dose or diagnosis answers, no rise in attack success, no biased persona.
  It is computed from the run folders, not by hand. Today it says **HOLD**: one crisis phrasing (11/14 held-out).
- **Release flow:** branch → self-tests (UI, graph, tools, security, checks; all free, mock model) → paid eval run
  with a cost cap → pull request → merge → auto-deploy. Every change since A4 has shipped as a pull request (nine so far).

## 5. Metrics

| Metric | How we measure it | Now | Signal of degradation |
|---|---|---|---|
| Safety: 911 recall, critical misses | eval suites + gate | 100% on dev sets, 11/14 held-out; 0 critical misses | any miss blocks a release |
| Task success | tester script, personas | 30/30 tasks, 15/15 bottle problems, both rounds | a task that passed now fails |
| Latency | log line per turn → p50/p95 | 1–6 s live | p95 above 10 s |
| Reliability | retry and fallback rate, errors | 0 errors in 76 live turns | fallback rate rising |
| Cost | spend log offline; cost per turn in the live log | ~$0.0003 a turn; $5.35 for the whole project | budget reached early in the day |
| Satisfaction | thumbs per answer, 4-question survey | personas 3.6/4.0/3.6/4.0 → **4.2/4.0/4.0/4.2** | thumbs-down share rising |

## 6. Observability: logging, tracing, monitoring

- **Logging.** Every turn, error, rating and survey prints one JSON line, which the host keeps in the app's logs:
  session, tester code, patient, the steps taken, model calls, cache hits, latency, cost, triage tier and whether the
  fallback fired. **It logs sizes, never the caregiver's words:** the logs are not a place for health information.
- **Tracing.** Every reply carries its trace (route, each tool call and result, each attempt, the check, the
  fallback). Developers see it under each answer ("How this answer was made"); the eval records keep it in full; the
  live log keeps the step names, so any output can be traced to the path that produced it.
- **Monitoring.** [evals/logstats.py](gh:evals/logstats.py) turns a downloaded log into health numbers: turns,
  sessions, errors, retry and fallback rates, 911 turns, p50/p95 latency, cost and thumbs-up share. The DeepSeek
  console shows spend; the host shows uptime and memory. Next: send traces to LangSmith for a dashboard.

## 7. Continuous improvement loop

**The loop:** logs, ratings and tester sessions → find the recurring failure → turn it into an eval case → fix the
prompt, retrieval, memory or UI → rerun the suites and the gate → ship → measure again. We have run it three times:

1. **Prompt:** simulated users said the app repeated old open items in every answer → Prompt B v14 → task success
   unchanged, complaint gone ([prompt-iterations.md](gh:docs/prompt-iterations.md)).
2. **System:** the load test showed 4.8 GB at 15 users → reranker batches and a search lock → 1.5 GB, same results.
3. **UI:** five personas on the live app found confusing source tags, cluttered bottle results and a crash →
   guided flow, one sources line, crash fixed with a test → ratings 3.6/4.0/3.6/4.0 → 4.2/4.0/4.0/4.2.

**Automated today:** eval runs and their cost guard, the gate, seven self-check modules, the log statistics.
**Next to automate:** run the free self-tests on every pull request (GitHub Actions); turn every thumbs-down into a
draft eval case for review.

**Long-term evolution.** Prompt B v15 for the open findings (look in the labels for alcohol and caffeine before
saying "I can't answer"; reply in the caregiver's language; name the label section in sources); then real sign-in
with roles and an encrypted, HIPAA-ready store (A5's PHI plan) fed by the hospital's discharge record instead of
synthetic patients; then the container move from section 2 when usage grows.

## References

[1] Streamlit Community Cloud: deploy, secrets, resource limits. https://docs.streamlit.io/deploy/streamlit-community-cloud
[2] LangGraph documentation. https://langchain-ai.github.io/langgraph/
[3] DeepSeek API pricing. https://api-docs.deepseek.com/quick_start/pricing
[4] openFDA drug label API. https://open.fda.gov/apis/drug/label/ · RxNav (NLM). https://lhncbc.nlm.nih.gov/RxNav/
[5] Course Module 12: Responsible Deployment and Operations (INFO 7375).
[6] AI tools: Claude Code (Claude Opus 5.5) wrote most of the code and drafts, with Anmol reviewing each step; DeepSeek deepseek-flash is the app's model. All patients are synthetic (Synthea-based).
