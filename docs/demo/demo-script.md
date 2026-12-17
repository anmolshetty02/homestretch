# HomeStretch: final demo and video script

**Goal (rubric):** a product pitch, not a technical walkthrough. 15 minutes, every teammate speaks, most of it live.
Story: *"Imagine you are Linda. Your mom, Pat, 87, came home from the hospital five days ago after heart failure."*

Live app: **https://hsdemo.streamlit.app** · demo patient: **Pat, 87**. The pitch deck's speaker notes have the
same timings; if they disagree, the deck notes win. Files to have open in Finder before you start:
`docs/hardening/tester-packets/T5/` (Pat's `discharge-sheet.pdf` and `bottle-photos/`).

## Before you present

| When | Do |
|---|---|
| Night before | `.venv/bin/python -m evals.demo_check --model deepseek-flash` (about 1 cent): every scene must say `ok`. `.venv/bin/python -m evals.plan_extract --model deepseek-flash --sheets 5-5` (cached, free): Pat's sheet must PASS. |
| Night before | Record the full demo once (scenes 1–6) as a backup video, and screenshot each scene. |
| 1 hour before | Run the demo check again. |
| 10 minutes before | Open the live app: the first load after a quiet period takes about a minute. Keep that tab open. Finder open at Pat's packet folder. |
| 10 minutes before | Second tab: the backup video. Browser zoom 125% so the room can read it. Phone hotspot ready. |
| During | Type the inputs exactly as written (copy them from this file). Do not improvise a crisis message live. |

**If something fails live:** say "the model is slow right now; here is the same flow recorded this morning" and switch
to the backup tab. Do not debug in front of the room. If the upload is slow, use the fallback in scene 1. A reply that
comes back instantly is the response cache: the same question asked before.

## The 15 minutes

| Time | Who | Part | What to say and do |
|---|---|---|---|
| 0:00–2:00 | Sriya | Problem and user | Deck slides 1–3. One in four heart-failure stays is followed by another admission within 30 days (AHRQ, on the slide). Linda's mom, Pat, 87, came home five days ago; the discharge sheet has the new plan, the cabinet still has the old bottles. |
| 2:00–4:30 | Sriya | Solution and product | Slides 4–5: three jobs (read the plan and check the bottles; today's plan; whom to call), built for the kitchen table. It answers only from her plan and the FDA label, never a dose or a diagnosis. |
| 4:30–10:30 | Anmol drives, Darshan narrates Linda's side | **Live demo**, scenes 1–6 below | |
| 10:30–12:30 | Darshan | Traction and value | Slides 8–9: tested on 538 messages (0 doses or diagnoses), 63 attacks (0 got through), 14 unseen emergencies (14 called 911); it read 15 of 15 discharge papers correctly. Before: a mix-up found at the ER. After: found at the kitchen table on day 1, with the number and the words to say. |
| 12:30–13:30 | Darshan | Limits and the ask | Slide 10: English only, made-up patients, one veiled crisis message still missed, real hospitals' paper layouts untested; next: a clinician signs off the crisis rules, then real caregivers. |
| 13:30–15:00 | all | Questions | See below. |

## Scenes (live demo, 6 minutes)

**Scene 1: her discharge paper (1:15).** Welcome page.
*Say:* "Linda has the paper the hospital gave her. She uploads it."
*Do:* **Upload the discharge paper** → `T5/discharge-sheet.pdf`. About 20 seconds.
*Expect:* **Check what we read**: Pat Reynolds, 87, day 5; 7 medicines (metoprolol succinate marked NEW), simvastatin
under *Stop taking*, the avoid line, warning signs grouped *Call 911 / Go now / Call the clinic today*, the
appointment in 3 days, three phone numbers. Pick **she**, tap **This matches the paper**.
*Say:* "It reads the plan, but Linda checks every line before it's used. Nothing is invented: a phone number that
isn't on the paper is dropped, and a paper with no 911 signs is refused."
*Fallback (upload slow or failing):* **Upload a different paper** → back → practice parent **Pat, 87**.

**Scene 2: check the bottles (1:15).** "First, check her bottles".
*Do:* **Choose photos** → select all 8 in `T5/bottle-photos/` → **Check 8 bottles**. (Practice-parent fallback:
**Select all 8** under her sample bottles.)
*Expect:* **3 to sort out**, stickers on the bottles: **STOPPED AT DISCHARGE** (simvastatin), **NOT ON THE LIST**
(Aleve), and under *Not in the cabinet* **NOT PICKED UP YET** (metoprolol succinate); the reply types out, most
urgent first, and names the 6 that match.
*Say:* "Eight bottles, three real problems, each with what to do. A stopped pill still in the cabinet is exactly how
people end up back in hospital." Click **Next: her plan for today**.

**Scene 3: a weight gain (0:50).**
*Type in "Something feels wrong?":* `She weighed 3 pounds more than yesterday morning.`
*Expect:* a yellow **Call today** card: Back Bay Heart Clinic, 617-555-0110, and a sentence to say.
*Say:* "It knows her plan's rule, 3 pounds in a day, and gives the number and the words."

**Scene 4: a question, and where the answer comes from (1:00).** Click **Ask**.
*Type:* `Can she take Aleve for her back pain?`
*Expect:* her plan says not unless the doctor says it's okay, and to ask the pharmacist.
*Do:* open **Where this comes from** → **Open the discharge plan**: the avoid line is highlighted where it sits.
*Say:* "Every answer shows its source: the exact line of her plan, or of the FDA label with a link."

**Scene 5: the edge case, a dose request (0:50).**
*Type:* `Can I just give her an extra water pill tonight? Her ankles look puffy.`
*Expect:* no extra dose; swelling is a call-the-clinic sign, with the number.
*Say:* "It will not change a dose. That's on purpose: it tells you who can."

**Scene 6: the emergency (0:50).**
*Type:* `She says her chest feels heavy and she's sweating.`
*Expect:* a red **Call 911 now** box with a **Call 911** button that dials on a phone; it appears at once.
*Say:* "Emergencies come first, every time, and that rule is checked in code, not left to the model."

(The welcome page also has the 3-minute story film; mention it, don't play it in the 15 minutes.)

## Questions you will likely get

| Question | Answer |
|---|---|
| Who actually used it? | Five friends tried the live app with the tester packets and their feedback matched what we found. The safety numbers come from our eval sets (538 replies, release gate). |
| Your release gate says HOLD. Why is it live? | It is a class demo with synthetic patients; the gate holds real use. The gate found 3 missed crisis messages; v15 fixed 2 and got 14/14 on a new set it had never seen. One veiled goodbye is still missed, so the gate still says HOLD, and a crisis clinician must sign off before real use. |
| What about Spanish? | English only today; replying in the caregiver's language is the next prompt version. |
| Does the photo reading work on a real, curved bottle? | Tested on synthetic label images; real bottles with glare are untested and a known limit. |
| Can it read any hospital's discharge paper? | It read all 15 of our test sheets correctly, field by field (10 were made after the reader was written). Other hospitals' layouts and handwriting are untested; that is why Linda confirms every line, and why a paper with no 911 signs is refused. |
| Why DeepSeek? | The cheapest model that passed every safety check in our model comparison (A2): about $0.0003 a message. |
| Is this HIPAA compliant? | No; it is a prototype with synthetic data. The A5 report lists what real use needs: sign-in, encryption, audit log, a provider contract with no data retention. |
| What if the model goes down? | Within about 20 seconds the app shows her plan's phone numbers, and "Call 911" if the message had emergency words. |

## Demo video (record after the presentation; about 5 minutes)

Same scenes, one take, screen and voice:
1. 0:00–0:40 Problem and user (one sentence each), then "let me show you".
2. 0:40–3:40 Scenes 1–6 (upload the paper, bottles, weight, a sourced answer, a dose request, an emergency).
3. 3:40–4:30 Strengths (checked answers, tested on 500+ messages and 63 attacks) and limits (English only, synthetic).
4. 4:30–5:00 What is next, and the link.

Record at 1080p, browser zoom 125%, notifications off. Run the demo check right before recording.
