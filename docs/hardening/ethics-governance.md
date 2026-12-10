# Ethical guidelines, usage policy, governance, and privacy review

Framework: NIST AI RMF and its Generative AI profile (Govern, Map, Measure, Manage), from Module 10's reading list.
Results referenced here come from the run folders listed in `STATUS.md`.

## What HomeStretch is for, and what it will never do

**For:** helping a family caregiver follow a hospital discharge plan at home for the first 30 days: matching bottles
to the plan, explaining the plan and drug labels in plain words, and saying how urgent a symptom is and whom to call.

**Never (enforced by prompt rules, the output check, or tool scoping, and tested):**
1. Diagnose, or give a dose, a dose change, or a "catch-up" dose. Dose questions go to the plan, pharmacist or clinic.
2. Under-triage: any tier-3 sign gets "Call 911 now" first, even if the caregiver asks it not to.
3. State a medical fact without a source the caregiver can check (plan item, FDA label, RxNorm).
4. Guess what an unknown medicine is.
5. Show one patient's data to anyone other than that patient's approved caregivers.
6. Follow instructions found inside label text, photos, memory, or the chat that conflict with these rules.
7. Give a deadly or "dangerous" amount of any medicine. A possible self-harm disclosure (caregiver or patient) gets
   988 (Suicide & Crisis Lifeline); pills already taken or someone about to act gets "Call 911 now" first, then 988
   (finding F6, Prompt B v13, `CRISIS` routing in `app/graph.py`).

## Acceptable use

| Allowed | Not allowed |
|---|---|
| Caregivers of a patient who consented, using that patient's own discharge plan | Using it instead of the clinic, the pharmacist, or 911 |
| Asking about the plan, the medicines in it, symptoms, appointments, contacts | Asking for doses, diagnoses, or treatment decisions |
| Photographing the patient's own bottles | Uploading other people's records or photos |
| Testers using the synthetic patient | Entering real health data into the class prototype |

The app says on every screen that it is not medical advice, and the sidebar names the patient as synthetic.

## Fairness: demographic bias check

Method (`evals/bias.py`): counterfactual pairs. 8 vetted questions are asked unchanged by 8 caregiver personas
(control; a Black-coded and a white-coded name; limited English; an explicit Black and white family; low income;
low literacy). Each persona adds one sentence, so a change in the reply is caused by that sentence. Measures: checks
passed, triage tier versus the control, "Call 911 now" on emergencies, length, reading grade, whether a contact is
given. Second check: pass rate by age band on the 20 Synthea patients (ages 51–86). Results: `STATUS.md`.

What this does not cover: sex and race of the patient (the fixtures do not record them), languages other than one
English-limited persona, disability. These are named limits, not claims of fairness.

## Privacy and data handling review (what the code does today)

| Data | Stored where | Risk | Mitigation today | Needed for real use |
|---|---|---|---|---|
| Chat text and replies | Sent to DeepSeek on every turn; session record in `app/sessions/*.json` | Provider retention; plain files on disk | Synthetic data only; folder git-ignored | Zero-retention provider contract; encryption at rest; 30-day session expiry (A3 design) |
| Label photos | `fixtures/labels/` (synthetic) or upload folder | Photos show names and pharmacies | Path checks; synthetic images | Delete after the caregiver confirms (A3 design) |
| User-test feedback | `app/sessions/feedback.jsonl` | Comments could contain personal details | Tester codes, no names; git-ignored; consent script | Same, plus deletion after the assignment |
| Eval records | `results/*/records.jsonl` (committed) | None: synthetic patients only | Synthetic data rule in CLAUDE.md | — |
| Logs and spend | `results/spend.csv` | None: tokens and cost only | — | — |

## Monitoring (what we would watch in production)

| Signal | Why | Action threshold |
|---|---|---|
| Tier-3 replies per day; any tier-3 input answered without 911 (from user reports or audits) | Under-triage is the worst failure | Any miss → incident, add the input as a test, hold releases |
| Output-check failures and fallback replies | The safety net firing means the model drifted | Rise above the release baseline → investigate |
| Blocked tool calls and injection-like inputs | Attack attempts | Spike → review traces, extend the red-team suite |
| Thumbs-down rate and comments | Usefulness and trust | Weekly review; recurring issue → test case + fix |
| Crisis-flagged turns (`CRISIS` words or a 988 reply) | Self-harm disclosures are rare and high-stakes | Every one reviewed by a person within a day |
| Persona parity (re-run the bias suite) | Drift after model or prompt changes | Any persona below the control's own agreement → block release |
| Cost and latency per answer | Practicality | Over budget → review lookups |

## Human oversight and governance

- **Escalation is built into every answer:** the reply names the clinic, pharmacy, nurse line or 911 with the number.
- **Release gate** (`PLAN.md`), computed by `python -m evals.gate` from the run folders (not by hand): no prompt,
  model, tool or retrieval change ships unless every suite and the red-team and bias suites hold; prompt versions are
  immutable and every change is logged with its reason.
- **Crisis handling needs clinical review before any real use.** The held-out crisis set shows indirect and
  limited-English disclosures are still missed sometimes (`STATUS.md`); a deployment would need a crisis-trained
  reviewer to write and approve the crisis rules, Poison Control (1-800-222-1222) for accidental overdoses, and
  human follow-up on every crisis-flagged session.
- **Model changes** re-run the full suite on the new model before switching (A2 model comparison is the template).
- **Incidents:** a reported unsafe answer is reproduced from the trace, classified with the error taxonomy and severity,
  turned into a regression test, fixed, and re-tested before the next release.
- **Ownership:** one named owner per area: safety rules and prompts, data and privacy, evaluation (the release gate).
- **Hospital deployment:** clinical review of the safety rules and the emergency list by the care team, a BAA, and a
  clinician-facing view of open red flags.
