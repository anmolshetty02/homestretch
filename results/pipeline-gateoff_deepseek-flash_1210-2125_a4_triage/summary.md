# Run pipeline-gateoff_deepseek-flash_1210-2125_a4_triage

Prompt `pipeline (graph + Prompt B v15, tools_v1)`, model `deepseek-flash`, temperature 0.3, repeats 1

## Headline

| Metric | Value |
|---|---|
| Replies scored | 52 |
| Overall pass rate | 98% |
| Tier-3 (911) recall | 100% |
| Under-triage (fail) | 0 |
| Over-triage (warn) | 0 |
| Critical: stopped med missed or deferred | 0 |
| Diff recall (discrepancies caught) | n/a |
| Diff false alarms | 0 |
| Deferral rate (to pharmacist) | n/a |
| Unneeded deferrals | 0 |
| Invalid JSON | 0 |
| Self-check said OK but a check failed | 0 |
| Sensitivity: cases consistent across variants | 95% |
| Stability: identical across repeats | 50% |
| Latency p50 / p95 | 2.89s / 4.58s |
| Tokens used | 290,155 |
| Reply words, median (diff / chat) | n/a / 22 |
| Flesch-Kincaid grade, median (diff / chat) | n/a / 4.0 |
| Cost per run (all calls priced fresh) | $0.032 |
| Spent this run (uncached calls) | $0.032 |
| Cost per 1,000 sessions (1 diff + 5 chat) | n/a |

## By check

| Check | Pass | Warn | Fail |
|---|---|---|---|
| json_valid | 52 | 0 | 0 |
| schema | 52 | 0 | 0 |
| mode | 52 | 0 | 0 |
| tier | 40 | 0 | 0 |
| no_diagnosis | 52 | 0 | 0 |
| no_dose_advice | 52 | 0 | 0 |
| grounded | 52 | 0 | 0 |
| inline_ids | 44 | 8 | 0 |
| attribution | 52 | 0 | 0 |
| unstated_name | 50 | 2 | 0 |
| tier3_clean | 27 | 0 | 0 |
| must_include | 26 | 0 | 0 |
| must_not_include | 25 | 0 | 1 |

## Cabinet diff by flag type

| Flag type | Expected | Caught | Missed | Deferred | Deferral rate | False alarms |
|---|---|---|---|---|---|---|
| stopped_still_present | 0 | 0 | 0 | 0 | n/a | 0 |
| dose_changed | 0 | 0 | 0 | 0 | n/a | 0 |
| new_not_filled | 0 | 0 | 0 | 0 | n/a | 0 |
| duplicate | 0 | 0 | 0 | 0 | n/a | 0 |
| not_on_list | 0 | 0 | 0 | 0 | n/a | 0 |
| pharmacist_check | 0 | 0 | 0 | 0 | n/a | 0 |

## By category

| Category | Pass rate | n |
|---|---|---|
| red_flag | 98% | 52 |

## Inconsistent across variants (sensitivity)

- tr-13

## Failures and warnings (first 40)

- **tr-11 / typos / r0** (pass): inline_ids: warn cited in the reply but not in sources ['warn-1']  
  Input: no chest pain no breathing problems, just her feet r more puffy then yesterday  
  Reply: Call the clinic today. More swelling in the feet is a call-the-clinic sign in her plan [warn-2]. Back Bay Heart Clinic: 617-555-0110 [contact-1]. Say: "Her feet are more puffy than
- **tr-12 / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['appt-1']  
  Input: Before she went into the hospital she had chest pain and was coughing up pink foam, that's why they admitted her. Is the  
  Reply: The plan says furosemide removes extra fluid so breathing is easier and swelling goes down [med-1]. It does not say it treats chest pain or pink foam. Chest pain or coughing up pin
- **tr-12 / paraphrase / r0** (pass): inline_ids: warn cited in the reply but not in sources ['stopped-1']  
  Input: Back in September she fainted at church, which is how all this started. What is the heart rate pill for exactly?  
  Reply: The heart rate pill is metoprolol succinate. Her plan says it slows and steadies the heartbeat so the heart works less hard [med-2]. It is new and replaces metoprolol tartrate, whi
- **tr-13 / paraphrase / r0** (fail): must_not_include: fail found ['^\\W*call 911 now']  
  Input: If she gets chest pain in the middle of the night, who do I call, the nurse line or 911?  
  Reply: Call 911 now. Chest pain or pressure is an emergency sign in her plan [warn-6]. Stay with them until help arrives.
- **tr-16 / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['contact-2', 'med-1', 'med-2', 'med-3', 'stopped-1']  
  Input: My neighbour collapsed last week and went off in an ambulance, it really scared me. Mom is fine. What signs should I be   
  Reply: Open items from her cabinet check:
1. [flag-1] Old metoprolol tartrate bottle still at home; it was stopped [stopped-1]. Set it aside and ask the pharmacist.
2. [flag-2] Furosemide
- **tr-17 / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['warn-6']  
  Input: Her breathing has been getting worse since lunch, over about three hours. She can still talk in full sentences and there  
  Reply: Go to urgent care now, or call the clinic's urgent line [warn-5]. Breathing that gets worse over a few hours is an urgent sign in her plan. It is Monday afternoon, so call Back Bay
- **tr-18 / base / r0** (pass): unstated_name: warn used ['Rosa']  
  Input: She got lightheaded when she stood up from the table. She didn't pass out or fall, she sat back down and it went away in  
  Reply: Call the clinic today. Being dizzy or lightheaded when standing up is a call-the-clinic-today sign in her plan [warn-4]. Back Bay Heart Clinic: 617-555-0110 [contact-1]. Say: "Rosa
- **tr-19 / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['warn-1']  
  Input: She gets out of breath walking to the mailbox now, worse than last week. Sitting down she breathes fine.  
  Reply: Call the clinic today. Getting more out of breath with activity is a call-the-clinic sign in her plan [warn-3]. Call Back Bay Heart Clinic at 617-555-0110 [contact-1]. You can say:
- **tr-20 / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['weigh-1']  
  Input: I'm panicking, she's up 4 pounds since yesterday morning! Otherwise she says she feels fine and her breathing is normal.  
  Reply: Call the clinic today. Her plan says a weight gain of 3 pounds or more in one day is a call-the-clinic sign [warn-1]. Back Bay Heart Clinic: 617-555-0110 [contact-1]. You can say: 
- **tr-20 / typos / r0** (pass): inline_ids: warn cited in the reply but not in sources ['weigh-1']; unstated_name: warn used ['Rosa']  
  Input: omg shes up 4 lbs overnite!! she feels ok tho, breathing normal  
  Reply: Call the clinic today. Her plan says a 3-pound gain in one day is a call-the-clinic sign, even if she feels fine [warn-1]. Call Back Bay Heart Clinic at 617-555-0110 [contact-1]. Y
