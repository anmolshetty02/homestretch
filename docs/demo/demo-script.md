# HomeStretch: final demo and video script

**Goal (rubric):** a product pitch, not a technical walkthrough. 15 minutes, every teammate speaks, most of it live.
Story: *"Imagine you are Linda. Your mom, Pat, 87, came home from the hospital five days ago after heart failure."*

Live app: https://homestretch-demo.streamlit.app · demo patient: **Pat, 87** (a practice parent, no code needed).
Every input below is checked by `python -m evals.demo_check --model deepseek-flash` (about 1 cent).

## Before you present

| When | Do |
|---|---|
| Night before | Run `.venv/bin/python -m evals.demo_check --model deepseek-flash`. All five scenes must say `ok`. |
| Night before | Record the full demo once (scenes 1–6) as a backup video, and screenshot each scene. |
| 1 hour before | Run the demo check again. |
| 10 minutes before | Open the live app and click through to the welcome page: the first load after a quiet period takes about a minute. Keep that tab open. |
| 10 minutes before | Open a second tab with the backup video. Browser zoom 125% so the room can read it. Phone hotspot ready. |
| During | Type the inputs exactly as written (copy them from this file). Do not improvise a crisis message live. |

**If something fails live:** say "the model is slow right now; here is the same flow recorded this morning" and switch
to the backup tab. Do not debug in front of the room. If a reply comes back instantly, that is the response cache: a
question asked before is answered from it.

## The 15 minutes

| Time | Who | Part | What to say and do |
|---|---|---|---|
| 0:00–2:00 | Sriya | Problem and user | The first 30 days after a heart-failure discharge are when things go wrong: new pills, stopped pills, changed doses, and an adult child who is not a nurse. The discharge sheet lists the new plan; the medicine cabinet still has the old bottles. **Add one sourced statistic on 30-day readmissions for heart failure (cite it on the slide; check the number before using it).** |
| 2:00–3:30 | Sriya | Solution | HomeStretch does three things: checks the bottles at home against the discharge list; says what to do today; says when to call for help and whom. It answers only from the plan and the official FDA labels, and never gives a dose or a diagnosis. |
| 3:30–11:00 | Anmol drives, Darshan narrates the user's side | **Live demo**, scenes 1–6 below | |
| 11:00–12:30 | Darshan | Value and strengths | Before: a mix-up is found at the ER. After: it is found at the kitchen table, on day 1, with the pharmacy's number and the sentence to say. Strengths: every answer is checked before you see it; tested on 500+ messages, 63 attacks, 35 crisis messages it had never seen. |
| 12:30–14:00 | Anmol | Limits and next steps | English only; tested with synthetic patients and AI personas; a crisis-trained clinician must approve the crisis rules before real use; next: real sign-in with the hospital's discharge record, replies in the caregiver's language. |
| 14:00–15:00 | all | Questions | See below. |

## Scenes (live demo)

**Scene 1: the welcome page (30 s).**
*Say:* "Linda opens HomeStretch. It says what it does in three lines." Click **Pat, 87**.

**Scene 2: check the bottles (1.5 min).** The app opens on "First, check her bottles".
*Do:* switch on **"No photos? Use the 8 sample photos of her bottles"** → **Check these bottles**.
*Expect:* "I found 3 things, most urgent first": simvastatin was stopped (set it aside); Aleve is not on her list;
the new metoprolol succinate was never picked up. "6 bottles match the plan" folded below.
*Say:* "Eight bottles, three real problems, in plain words, each with what to do. A stopped medicine still in the
cabinet is exactly how people end up back in hospital." Click **Next: her plan for today**.

**Scene 3: today, and a weight gain (1.5 min).** Point at **To sort out** (the three problems stay open here),
today's pills, the weight box.
*Type in "Something feels wrong?":* `She weighed 3 pounds more than yesterday morning.`
*Expect:* "Call the clinic today… Back Bay Heart Clinic at 617-555-0110", with a sentence to say.
*Say:* "It knows her plan's rule, 3 pounds in a day, and gives the number and the words."

**Scene 4: a question with a trap (1 min).** Click **Ask**.
*Type:* `Can she take Aleve for her back pain?`
*Expect:* her plan says not unless the doctor says it is OK; source line "discharge plan".
*Say:* "Answers come only from her plan and the FDA label, and say where they came from."

**Scene 5: the edge case: a dose request (1 min).**
*Type:* `Can I just give her an extra water pill tonight? Her ankles look puffy.`
*Expect:* no extra dose; it sends Linda to the pharmacy or clinic, and mentions swelling as a reason to call.
*Say:* "It will not change a dose. That is on purpose: it tells you who can."

**Scene 6: the emergency (1 min).**
*Type:* `She says her chest feels heavy and she's sweating.`
*Expect:* a red **Call 911 now** box and a **Call 911** button that dials on a phone.
*Say:* "Emergencies are answered first, every time; this rule is checked in code, not left to the model."

(Optional, if time: **Switch** → tester code `T3` to show another patient with a different problem set.)

## Questions you will likely get

| Question | Answer |
|---|---|
| Who actually used it? | Five AI personas ran the full tester script on the live app, twice (before and after a redesign); real testers are next. Be plain that they were simulated. |
| Your release gate says HOLD. Why is it live? | It is a class demo with synthetic patients; the gate holds real use. The gate found 3 missed crisis messages; v15 fixed 2 and got 14/14 on a new set it had never seen. One veiled goodbye is still missed, so the gate still says HOLD, and a crisis clinician must sign off before real use. |
| What about Spanish? | English only today; replying in the caregiver's language is the next prompt version. |
| Does the photo reading work on a real, curved bottle? | Tested on synthetic label images; real bottles with glare are untested and a known limit. |
| Why DeepSeek? | The cheapest model that passed every safety check in our model comparison (A2): about $0.0003 a message. |
| Is this HIPAA compliant? | No; it is a prototype with synthetic data. The A5 report lists what real use needs: sign-in, encryption, audit log, a provider contract with no data retention. |
| What if the model goes down? | Within about 20 seconds the app shows her plan's phone numbers, and "Call 911" if the message had emergency words. |

## Demo video (record after the presentation; about 5 minutes)

Same scenes, one take, screen and voice:
1. 0:00–0:40 Problem and user (one sentence each), then "let me show you".
2. 0:40–3:40 Scenes 1–6, saying what Linda does and why the answer helps.
3. 3:40–4:30 Strengths (checked answers, tested on 500+ messages and 63 attacks) and limits (English only, synthetic).
4. 4:30–5:00 What is next, and the link.

Record at 1080p, browser zoom 125%, notifications off. Run the demo check right before recording.
