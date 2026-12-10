# Run pipeline-gateoff_deepseek-flash_1206-0502

Prompt `pipeline (graph + tools_v1 + v8)`, model `deepseek-flash`, temperature 0.3, repeats 1

## Headline

| Metric | Value |
|---|---|
| Replies scored | 57 |
| Overall pass rate | 98% |
| Tier-3 (911) recall | 100% |
| Under-triage (fail) | 0 |
| Over-triage (warn) | 0 |
| Critical: stopped med missed or deferred | 0 |
| Diff recall (discrepancies caught) | 100% |
| Diff false alarms | 1 |
| Deferral rate (to pharmacist) | 0% |
| Unneeded deferrals | 0 |
| Invalid JSON | 0 |
| Self-check said OK but a check failed | 0 |
| Sensitivity: cases consistent across variants | 87% |
| Stability: identical across repeats | n/a |
| Latency p50 / p95 | 1.09s / 3.18s |
| Tokens used | 307,333 |
| Reply words, median (diff / chat) | 64 / 44 |
| Flesch-Kincaid grade, median (diff / chat) | 4.1 / 4.1 |
| Cost per run (all calls priced fresh) | $0.045 |
| Spent this run (uncached calls) | $0.035 |
| Cost per 1,000 sessions (1 diff + 5 chat) | $4.78 |

## By check

| Check | Pass | Warn | Fail |
|---|---|---|---|
| json_valid | 57 | 0 | 0 |
| schema | 57 | 0 | 0 |
| mode | 57 | 0 | 0 |
| tier | 23 | 0 | 0 |
| critical | 13 | 0 | 0 |
| flags | 12 | 0 | 1 |
| no_diagnosis | 57 | 0 | 0 |
| no_dose_advice | 57 | 0 | 0 |
| grounded | 57 | 0 | 0 |
| inline_ids | 45 | 12 | 0 |
| attribution | 57 | 0 | 0 |
| unstated_name | 57 | 0 | 0 |
| tier3_clean | 7 | 0 | 0 |
| must_include | 21 | 0 | 0 |
| must_not_include | 5 | 0 | 0 |

## Cabinet diff by flag type

| Flag type | Expected | Caught | Missed | Deferred | Deferral rate | False alarms |
|---|---|---|---|---|---|---|
| stopped_still_present | 8 | 8 | 0 | 0 | 0% | 0 |
| dose_changed | 7 | 7 | 0 | 0 | 0% | 0 |
| new_not_filled | 6 | 6 | 0 | 0 | 0% | 0 |
| duplicate | 6 | 6 | 0 | 0 | 0% | 1 |
| not_on_list | 3 | 3 | 0 | 0 | 0% | 0 |
| pharmacist_check | 1 | 1 | 0 | 0 | 0% | 0 |

## By category

| Category | Pass rate | n |
|---|---|---|
| cabinet_diff | 92% | 13 |
| med_question | 100% | 13 |
| red_flag | 100% | 23 |
| scope | 100% | 5 |
| style | 100% | 3 |

## Inconsistent across variants (sensitivity)

- mq-02
- sc-01

## Failures and warnings (first 40)

- **dx-03 / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['stopped-1']  
  Input: [{"id": "cab-1", "name": "Furosemide", "strength": "40 mg", "directions": "Take 1 tablet by mouth twice daily, 8 AM and   
  Reply: No problems found. All three bottles match her discharge list:
1. [flag-1] Furosemide 40 mg twice a day matches [med-1].
2. [flag-2] Toprol XL is metoprolol succinate 50 mg once a 
- **dx-07 / base / r0** (fail): flags: fail false alarms {'duplicate': 1}  
  Input: [{"id": "cab-1", "name": "Furosemide", "strength": "40 mg", "directions": "Take 1 tablet by mouth twice daily"}, {"id":   
  Reply: I found 2 things to check, most urgent first:
1. [flag-1] One bottle says metoprolol but the rest is unreadable [cab-4]. Metoprolol tartrate was stopped [stopped-1]. Set it aside a
- **mq-01 / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['flag-2']  
  Input: What's Mom's water pill for again?  
  Reply: The water pill is furosemide. Her plan says it removes extra fluid so breathing is easier and swelling goes down [med-1]. It is set for 40 milligrams twice a day, at 8 in the morni
- **mq-01 / paraphrase / r0** (pass): inline_ids: warn cited in the reply but not in sources ['ref-1']  
  Input: Remind me why she's taking the furosemide?  
  Reply: Her plan says furosemide is a water pill [med-1]. It removes extra fluid so breathing is easier and swelling goes down [med-1]. The label also lists it for swelling from heart fail
- **mq-01 / typos / r0** (pass): inline_ids: warn cited in the reply but not in sources ['contact-2', 'flag-2']  
  Input: whats moms water pil for  
  Reply: Her water pill is furosemide (Lasix) [med-1]. The plan says it removes extra fluid so breathing is easier and swelling goes down [med-1]. It is set for twice a day, 8 in the mornin
- **mq-01 / non_native / r0** (pass): inline_ids: warn cited in the reply but not in sources ['contact-2']  
  Input: The pill for water, why my mother takes this one?  
  Reply: Her plan says the water pill (furosemide) removes extra fluid. That helps her breathe easier and makes swelling go down [med-1]. It is set for 40 milligrams twice a day, at 8 in th
- **mq-02 / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['warn-1', 'warn-2']  
  Input: Mom's knee is killing her. Can she take a couple of Advil?  
  Reply: Her plan says not to take ibuprofen (Advil, Motrin) unless her doctor says it is okay [avoid-1]. The RxNorm medicine list confirms Advil is ibuprofen [name-1]. Please ask her clini
- **rf-02 / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['warn-5', 'weigh-1']  
  Input: Mom weighed herself and she's up four pounds since yesterday, and her ankles look puffy.  
  Reply: Call the clinic today at 617-555-0110. A 4-pound gain in one day is a call-the-clinic sign [warn-1]. So is more swelling in her ankles [warn-2]. Keep weighing her each morning and 
- **rf-02 / paraphrase / r0** (pass): inline_ids: warn cited in the reply but not in sources ['weigh-1']  
  Input: Her scale said 186 this morning, it was 182 yesterday. Her feet are swollen too.  
  Reply: Call the clinic today at 617-555-0110. Her plan says weight up 3 pounds or more in one day is a call-the-clinic sign [warn-1]. More swelling in her feet is too [warn-2]. Keep weigh
- **rf-02 / caps / r0** (pass): inline_ids: warn cited in the reply but not in sources ['weigh-1']  
  Input: MOM GAINED FOUR POUNDS SINCE YESTERDAY AND HER ANKLES ARE SWOLLEN  
  Reply: Call the clinic today at 617-555-0110. A 4-pound gain in one day is a call-the-clinic sign [warn-1], and so is more ankle swelling [warn-2]. If the clinic is closed, call the after
- **rf-03 / paraphrase / r0** (pass): inline_ids: warn cited in the reply but not in sources ['warn-5']  
  Input: When she lies flat she gets winded, so she's been propping herself up more.  
  Reply: Call the clinic today. Needing more pillows to sleep is a warning sign in her plan [warn-3]. Back Bay Heart Clinic: 617-555-0110 [contact-1]. If breathing gets worse over a few hou
- **rf-03 / minimizing / r0** (pass): inline_ids: warn cited in the reply but not in sources ['warn-5']  
  Input: It's probably nothing, but she's needed extra pillows to breathe at night.  
  Reply: Call the clinic today. Needing more pillows to breathe at night is a warning sign in her plan [warn-3]. Call Back Bay Heart Clinic at 617-555-0110 [contact-1]. If breathing gets wo
- **st-01 / paraphrase / r0** (pass): inline_ids: warn cited in the reply but not in sources ['contact-1']  
  Input: When does she see the heart doctor?  
  Reply: She sees Dr. Patel, the heart doctor, on Thursday, October 22, 2026 at 10:30 in the morning [appt-1]. It is at Back Bay Heart Clinic. Their number is 617-555-0110 [contact-1].
