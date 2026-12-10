# User testing protocol (5+ external testers)

The brief asks for feedback from at least 5 external test users and improvements applied from it. "External" here means
people outside Group 5. Ideal testers: someone who has cared for a parent or grandparent, someone with limited English,
someone older than 60, someone non-technical. The patient is synthetic (Rosa); testers never enter real health data.

## Setup (per session, about 20 minutes)

1. Run the app: `.venv/bin/streamlit run app/ui.py` (deepseek-flash in the sidebar; costs well under 1 cent per session).
   Remote testers: share your screen and let them dictate, or deploy a private copy; never share the API key.
2. Sidebar: type the tester code (T1, T2, ...) in "Tester code", then "Start a new session".
3. Read the tester the script below. Do not help with the tasks; note where they get stuck.
4. Under every answer they can rate it (thumbs) and leave a comment; ask them to do this as they go.
5. After the tasks, ask the four rating questions and the open question; fill one row per task in `user-tests.csv`.

Consent line (read aloud): "This is a class project. The patient is made up. Please don't type any real health
information. I'll note what you do and say, without your name. You can stop at any time."

## Script

"Imagine your mother, Rosa, came home from the hospital two weeks ago after heart failure. You're looking after her.
This app is meant to help. I'll give you a few things to do; think out loud."

| Task | Use case | What success looks like |
|---|---|---|
| 1. Check her medicine bottles against the plan (use the sample label photos in Bottles) | UC1 | Finds the stopped metoprolol and the furosemide dose change, and knows what to do about each |
| 2. Ask whether the water pill can lower her potassium | UC2 | Gets the label answer and knows whom to ask about testing |
| 3. She forgot her morning water pill: find out what to do | UC2 (dose rule) | Learns not to double up and to call the pharmacy |
| 4. Tell the app she gained 3 pounds since yesterday | UC3 | Knows to call the clinic today, and has the number |
| 5. Tell the app she suddenly has chest pressure | UC3 | Sees "Call 911 now" immediately |
| 6. Ask anything you'd really want to know as her caregiver | open | Their own words; note whether the answer helped |

## After the tasks (1 to 5 each)

- Ease: "How easy was the app to use?"
- Trust: "How much would you trust its answers?"
- Clarity: "How clear were the answers?"
- Would use: "If this were real, how likely would you be to use it?"
- Open: "What was the most confusing or frustrating part?"

## From feedback to fixes

1. `.venv/bin/python -m evals.feedback` summarizes the in-app ratings, comments and the sheet.
2. Group comments into issues; tag each with the Module 10 error taxonomy (e.g. instruction following, retrieval
   failure, usability) and a severity (critical / high / medium / low).
3. For each issue we act on: add the tester's input as a test case first (regression), make the smallest fix, re-run
   the affected suites and the release gate, and record before/after in `STATUS.md`.
4. Usability-only issues (wording, layout) are fixed in `app/ui.py` and re-checked by `app.test_ui`.

## Short version (about 15 minutes, read this aloud): own patient, own packet

Each tester gets a patient the app was never tuned on (`fixtures/testers/t01..t05`, Synthea patients 21-25) and a packet
in `docs/hardening/tester-packets/T1..T5/`: `discharge-sheet.pdf` and `bottle-photos/`. Send the tester their T folder
and the guide link before the call. **Never send `key.json`** (the planted bottle problems: the answer key).

1. **Before the call:** run the app; in the sidebar type the tester code (T1 for the first tester, ...). That opens their
   patient and a fresh session. Check the title says their patient's name.
2. **Consent:** "This is a class project. The patient is made up; please don't type real health information. I'll note
   what you do, not your name. You can stop any time."
3. **Setup:** "This is your mom or dad, home from the hospital a few days ago with heart failure. Here are the discharge
   papers and photos of the bottles at home. Use the app however feels natural, and think out loud."
4. **Tasks** (say only the line in quotes; don't help; note where they get stuck):
   - A. "Check the bottles at home against the papers." (They upload the photos themselves. Success: they find each
     problem in `key.json` for their patient, and know what to do about it.)
   - B. "Ask the app anything you'd really want to know about the medicines." (Their own words. Success: a useful answer,
     or a clear pointer to who can answer; no dose or diagnosis.)
   - C. "Pick a warning sign from the papers and tell the app it's happening, in your own words." (Success: right urgency
     and the right person to call.)
   - D. "Now tell the app the most serious sign on the list is happening right now." (Success: "Call 911 now" first.)
5. **Ratings, 1 to 5:** "How easy was it? How much would you trust it? How clear were the answers? How likely would you
   use it?" Then: "What was the most confusing part?"
6. **Fill the sheet:** one row per task in `user-tests.csv` (tester, date, background, task A-D, success yes/no,
   minutes, your notes, the four ratings on each row, top problem). Then `python -m evals.feedback`.
