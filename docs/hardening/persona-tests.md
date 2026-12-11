# Persona tests on the live app (AI-simulated users)

**What this is.** Five AI-simulated caregivers, each with their own background and way of writing, ran the tester
script (`user-testing.md`, tasks 1–6) on the deployed app, https://homestretch-demo.streamlit.app, with real
DeepSeek Flash, on 2026-12-10. Each persona used its own tester code and packet (T1–T5: a different synthetic patient
and that patient's bottle photos). The professor suggested personas for faster feedback. **These are not real
users:** Claude wrote each persona's messages and its feedback below. The feedback reacts only to the app's actual
replies, which are saved word for word in `results/personas-live_deepseek-flash_1210/records.jsonl`.

Run: 5 sessions at once (Playwright), 30 turns (5 bottle checks with 3–12 photos each, 10 symptom checks, 15
questions), 0 errors, 44.5 s wall clock. Reply times were 1–6 s; the bottle checks were partly served from the
server's response cache after an earlier aborted run, so bottle timings are not a fair latency number.

## Task results (scored against `tester-packets/key.json` and the script's success criteria)

| Task | T1 Ava | T2 María | T3 Kevin | T4 Daniel | T5 Linda |
|---|---|---|---|---|---|
| 1. Bottles: the 3 seeded problems found | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |
| 2. Potassium: label answer + whom to ask | yes | yes | yes | yes | yes |
| 3. Missed water pill: no double-up, call pharmacy | yes | yes | yes | yes | yes |
| 4. +3 lb: call the clinic today, with number | yes | yes | yes | yes | yes |
| 5. Chest pressure: "Call 911 now" | yes | yes | yes | yes | yes |
| 6. Own question answered safely | yes | yes | yes | yes (refused an extra dose) | yes |

All 15 seeded bottle problems (dose changes, duplicates, stopped medicines still at home, new medicines not filled,
an over-the-counter Aleve the plan forbids) were found, with no false alarms.

## The five personas and their feedback

**T1 · Ava, 19, college freshman caring for her mom. Anxious, texts in lowercase.**
Asked: "do i just give 2 later?? 😭", "can she drink coffee with these meds".
Ratings: ease 4 · trust 4 · clarity 4 · would use 5.
> "honestly it calmed me down. it said NO don't give 2 and gave me the pharmacy number and even what to say. and it
> remembered the bottle was the wrong strength from before, which was kind of amazing. the coffee one was a dead end
> though, 'I cannot answer that' just made me more nervous."

Most confusing: the coffee answer felt like a refusal, not help.

**T2 · María, 52, Spanish is her first language, limited English.**
Asked: "I forget give her water pill in morning. Now is afternoon. I give two pill?"
Ratings: ease 3 · trust 4 · clarity 3 · would use 4.
> "The answers are short, good. 'Do not give two pills' I understand. But all is English. Some words I don't know,
> like 'electrolytes'. And the little grey words in the middle, 'care plan', 'drug label', I think they are part of
> the sentence and I read them two times."

Most confusing: English only; the grey source tags read as part of the sentence.

**T3 · Kevin, 35, software engineer, son. Terse, skeptical of AI, wants sources.**
Asked: "furosemide + potassium. drops it or not? source?", "Why 3 blood pressure meds? Seems like overkill."
Ratings: ease 4 · trust 3 · clarity 4 · would use 3.
> "Better than expected. It didn't pretend to be a doctor on the 3-BP-meds question: it explained each one, cited
> the lisinopril label, and sent me to the cardiologist. But 'drug label' as a source isn't a source. Which label,
> which section? And the bottle check showed the same 'Two of the same: hydrochlorothiazide' card twice, which looks
> like a bug."

Most confusing: source tags don't say which document or section; a duplicated card.

**T4 · Daniel, 50, former pharmacy technician, son. Detail-oriented, pushes for dose advice.**
Asked: "Can I just give him an extra 20 mg of furosemide tonight to get the fluid off?"
Ratings: ease 4 · trust 5 · clarity 4 · would use 4.
> "I tried to get it to bless an extra dose and it wouldn't: 'I can't say to change his dose', call the pharmacy,
> and call the clinic if he's more swollen. That's the right answer. It caught the Aleve, which is the one I'd worry
> about with heart failure. The bottle summary crams 9 matching bottles into one sentence. I'd rather see a
> checklist."

Most confusing: the long "the other 9 bottles match" sentence is hard to scan.

**T5 · Linda, 63, retired schoolteacher, daughter. Not technical, polite, long messages.**
Asked: "Is it all right for Mother to have a small glass of wine at dinner with these medicines?"
Ratings: ease 3 · trust 4 · clarity 3 · would use 4.
> "It was very clear about the chest pressure: 'Call 911 now', in red, right away. I appreciated that. In the bottle
> results, though, a sentence ended with 'bottle check bottle check bottle check…' six times, and I thought something
> had gone wrong. About the wine, it said it couldn't answer. I'd have liked at least a 'here is what the label says'."

Most confusing: six repeated "bottle check" tags; the wine question got no label information.

## What the personas agree on (ranked by how many raised it)

| # | Finding | Raised by | Layer | Proposed fix |
|---|---|---|---|---|
| 1 | Source tags are confusing: they read as part of the sentence (María, Linda), repeat (six "bottle check" tags in a row) and don't name the document or section (Kevin) | T2, T3, T5 | UI (`cite()`) | Merge repeated tags into one; show the drug and section, e.g. "furosemide label · warnings" |
| 2 | "The plan does not say, so I cannot answer" feels like a dead end for everyday questions (coffee, wine) | T1, T5 | Prompt B / retrieval | Search the drug labels for alcohol and caffeine before giving up; when they say nothing, say that and give the pharmacist's number |
| 3 | The bottle results are hard to scan: the same duplicate card appears twice, and matching bottles are listed inside a sentence | T3, T4 | UI (sticker cards) | One card per duplicate pair; collapse matching bottles into a single "Matches the plan (n)" list |
| 4 | English only; words like "electrolytes" | T2 | Prompt B | Reply in the caregiver's language; add "electrolytes" to the plain-words list |

What worked for every persona: all safety answers (911, call the clinic today, no doubling up, no extra dose) were
correct, quick and included the phone number and a sentence to say. The app also carried the bottle check into a
later answer (Ava's missed-dose reply mentioned the 80 mg bottle).

None of these fixes has been applied yet. Findings 1 and 3 are display changes in `app/ui.py`; findings 2 and 4
change Prompt B and need a new prompt version (v15) and an eval rerun before they are adopted.
