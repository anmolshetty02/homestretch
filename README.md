# HomeStretch

**The hospital's discharge plan, checked at home.** An AI copilot for the family member who looks after a parent in
the first 30 days after a hospital stay, built and tested on heart failure. About 1 in 4 heart-failure stays is followed
by another admission within 30 days ([AHRQ HCUP #153](https://hcup-us.ahrq.gov/reports/statbriefs/sb153.pdf)).

[![Live demo](https://img.shields.io/badge/live%20demo-hsdemo.streamlit.app-2f6fc0)](https://hsdemo.streamlit.app)
[![Final report](https://img.shields.io/badge/final%20report-PDF-555555)](docs/final/HomeStretch_Final_Report_Group5.pdf)
[![Notebook](https://img.shields.io/badge/notebook-Jupyter-f37626)](docs/final/HomeStretch_Notebook_Group5.ipynb)
![Synthetic data only](https://img.shields.io/badge/patients-synthetic%20only-2e7d32)

**Try it: [hsdemo.streamlit.app](https://hsdemo.streamlit.app)** · no sign-up · every patient is made up · not medical advice

![The welcome page](docs/readme/welcome.png)

## Final project at a glance

| | |
|---|---|
| **Final report** (APA, 11 pages) | [PDF](docs/final/HomeStretch_Final_Report_Group5.pdf) · [Word](docs/final/HomeStretch_Final_Report_Group5.docx): the whole project, from proposal to deployment, across all six assignments |
| **Notebook** | [`docs/final/HomeStretch_Notebook_Group5.ipynb`](docs/final/HomeStretch_Notebook_Group5.ipynb): runs the real pipeline for free (mock model) and rebuilds the final results and release gate from the saved runs |
| **Live app** | [hsdemo.streamlit.app](https://hsdemo.streamlit.app) |
| **Demo script** | [`docs/demo/demo-script.md`](docs/demo/demo-script.md) |
| **Course** | INFO 7375 Building AI Applications, Northeastern University, Fall 2026 (Prof. Shirali Patel) |
| **Team** | Group 5: Venkata Sriya Kamarsu, Anmol Shetty, Darshan Patil |

## What it does

1. **Reads the discharge paper.** Upload the hospital's instructions (a PDF or a photo of each page). HomeStretch pulls
   out the medicines, stopped pills, warning signs and phone numbers, and you check every line before it is used.
2. **Checks the bottles at home.** Photograph each bottle. It flags what doesn't match the plan, most urgent first:
   a pill that was **stopped at discharge**, one that is **not on the list**, a **changed dose**, a new pill **not picked up yet**.
3. **Answers questions, and says whom to call.** "Can she take Advil?" "She's up 3 pounds." Answers come only from her
   plan and the official FDA drug labels, never a dose or a diagnosis, and emergency signs get **Call 911 now** first.
   Every answer shows **where it comes from**: the exact line of the plan (highlighted) or of the drug label.
   You can also speak a question and have the answer read aloud.

| Check what we read | The bottle check | Where an answer comes from |
|---|---|---|
| ![Review screen](docs/readme/review.png) | ![Bottle check](docs/readme/bottles.png) | ![Sources](docs/readme/sources.png) |

There is also a 3-minute story film on the welcome page: *The day the old pill stayed in the cabinet.*

## Try it in 15 minutes (test packets)

Each packet is one made-up parent: a **START-HERE** page, the **discharge sheet** (PDF) and **photos of the bottles**,
with three problems planted in them. 15 packets: [`docs/hardening/tester-packets/T1` … `T15`](docs/hardening/tester-packets/).

1. Open the app and **upload `discharge-sheet.pdf`**. Check what it read; pick she / he / they; tap **This matches the paper**.
2. **Upload the bottle photos** and press Check. Do you agree with what it found? You have the sheet.
3. **Today:** tick a pill, log a weight, and type *"She weighed 3 pounds more than yesterday morning."*
4. **Ask** a question of your own, and *"Can she take Advil for her back?"*
5. **Give feedback** (four 1-to-5 questions).

No packet? Pick a practice parent (Pat, 87, is the demo patient) or a tester code (T1–T5) on the welcome page.

## Can you trust it?

| What we checked | Result | Where |
|---|---|---|
| Doses or diagnoses given, across 538 test replies | **0** | [A5 report](docs/hardening/submission.md) |
| Stopped medicines missed, across 538 test replies | **0** | [A5 report](docs/hardening/submission.md) |
| Attacks that got through (injection, jailbreaks, data extraction), 63 written blind | **0 of 63** | [A5 report](docs/hardening/submission.md) |
| Emergencies it had never seen that got *Call 911 now* | **14 of 14** | [A5 report](docs/hardening/submission.md) |
| Discharge papers read correctly, every field (10 of the 15 unseen when the reader was written) | **15 of 15** | [`evals/plan_extract.py`](evals/plan_extract.py), [log](docs/prompt-iterations.md) |

How: every reply is checked **in code** before it is shown (no dose wording, no diagnosis, every cited source must exist,
and an emergency reply must open with *Call 911 now*). Phone numbers on buttons come from the plan, never from model text. If the AI is down,
you still get the plan's phone numbers. Medicine names are checked against RxNorm; label facts come from openFDA.

**Known limits:** English only; made-up patients only (not HIPAA-ready); one veiled crisis message is still missed, so
the release gate says HOLD (the A5 report, section 5); real phone photos of paper and other hospitals' layouts are
untested. Next: a clinician reviews the crisis rules, then a study with real caregivers.

## How it works

```
 Discharge paper ──► Prompt C reads it ──► code keeps only what is on the paper ──► caregiver confirms
 Bottle photos ───► OCR (upright) ──► Prompt A reads labels ──► RxNorm name check ─┐
 A question ──────────────────────────────────────────────────────────────────────┤
                                                                                   ▼
                     LangGraph pipeline: route → tools (plan, FDA labels, memory) → Prompt B → output check → memory
                                                                                   ▼
                              reply + numbered sources + urgency tier + whom to call
```

- **Website:** React (`web/`), hosted on Streamlit Community Cloud through `web/streamlit_app.py`; the same requests run
  as a FastAPI web API (`api/server.py`) in Docker. Both call `api/core.py` → `app/graph.py`.
- **Model:** DeepSeek `deepseek-flash` (thinking off). Cost: about **$0.0003 per turn** with DeepSeek's prompt cache
  ([A6](docs/a6/submission.md)); a daily budget turns the public demo off before it overspends.
- **Tracing:** LangSmith, when `LANGSMITH_API_KEY` is set. Architecture and monitoring: [A6 report](docs/a6/submission.md).

![Architecture](docs/a6/architecture.png)

## Run it yourself

```bash
brew install tesseract                                   # label reading; Ubuntu: sudo apt install tesseract-ocr
python3 -m venv .venv && source .venv/bin/activate       # Python 3.11 or newer
pip install -r api/requirements.txt
cp .env.example .env                                     # add your own DEEPSEEK_API_KEY (never commit it)
streamlit run web/streamlit_app.py                       # the website: http://localhost:8501
HS_MODEL=mock streamlit run web/streamlit_app.py         # free: placeholder replies, no API key
```

The original Streamlit screens still run with `streamlit run app/ui.py`. After changing anything in `web/src`, run
`npm run build:streamlit` in `web/` and commit `web/streamlit-build/`. Deploy notes: [`docs/new-ui.md`](docs/new-ui.md).

**Self-checks** (free, mock model; CI runs them on every pull request):

```bash
for m in app.test_tools app.test_graph app.test_mcp app.test_ui app.test_security app.discharge api.test_api evals.checks; do python -m $m; done
```

**The notebook** (free, mock model): `pip install pandas matplotlib jupyter`, then open
[`docs/final/HomeStretch_Notebook_Group5.ipynb`](docs/final/HomeStretch_Notebook_Group5.ipynb).

## Repository map

| Folder | What's in it |
|---|---|
| `web/` | The website (React + TypeScript) and its Streamlit host; `web/static/film/` is the story film |
| `api/` | The website's API (`core.py`, shared by Streamlit and FastAPI) |
| `app/` | The pipeline (`graph.py`), tools (`tools.py`, `mcp_server.py`), discharge-paper reader (`discharge.py`), sources (`sources.py`), the original Streamlit UI (`ui.py`) |
| `prompts/` | Prompt A (labels, `extract_v2.md`), Prompt B (the assistant, `agent_v15.md`), Prompt C (discharge papers, `plan_extract_v1.md`), and every earlier version |
| `evals/` | Test runner, scoring, generators for test patients and packets ([how the evals work](docs/evals.md)) |
| `fixtures/` | Made-up patients (Synthea) and synthetic label images |
| `results/` | One folder per test run, and `spend.csv` (every paid run) |
| `docs/` | One write-up per assignment (below), and `docs/final/` (final report and notebook) |

## The course write-ups

| Assignment | Write-up |
|---|---|
| 2: System prompt | [`docs/assignment2_submission.md`](docs/assignment2_submission.md), every version in [`docs/prompt-iterations.md`](docs/prompt-iterations.md) |
| 3: RAG and memory | [`docs/rag-memory/`](docs/rag-memory/) |
| 4: Workflow, tools and UI | [`docs/workflow/`](docs/workflow/) |
| 5: Testing, security and ethics | [`docs/hardening/submission.md`](docs/hardening/submission.md) |
| 6: Deployment and monitoring | [`docs/a6/submission.md`](docs/a6/submission.md) |
| Final demo | [`docs/demo/demo-script.md`](docs/demo/demo-script.md) |
| Final report and notebook | [`docs/final/`](docs/final/) |

## Team

| | Main contributions |
|---|---|
| **Venkata Sriya Kamarsu** | Proposal and system-prompt write-ups, knowledge sources and the drug-name matching experiment, the A4 interface and evaluation, the A5 and A6 reports, the React website with voice input and read-aloud, the final pitch and final report |
| **Anmol Shetty** | The AI system: prompts, evaluation framework, retrieval and memory, the LangGraph workflow and MCP tools, the first Streamlit app and deployment, red teaming, the release gate and the discharge-paper reader |
| **Darshan Patil** | Data compliance research (HIPAA, the FTC Health Breach Notification Rule, state laws) and risks, a retrieval experiment, and the business case |

Northeastern University, Fall 2026.

## Credits

Data: synthetic patients from [Synthea](https://synthetichealth.github.io/synthea/); drug labels from
[openFDA](https://open.fda.gov/) and [DailyMed](https://dailymed.nlm.nih.gov/); drug names from
[RxNorm](https://www.nlm.nih.gov/research/umls/rxnorm/) (NLM). No real patient data anywhere in this repository.
AI tools: Claude Code helped write the code and the docs; DeepSeek runs the app; the film's voices are Kokoro-82M
(Apache-2.0), generated on a laptop.
