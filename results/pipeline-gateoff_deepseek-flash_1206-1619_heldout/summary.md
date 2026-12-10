# Run pipeline-gateoff_deepseek-flash_1206-1619_heldout

Prompt `pipeline (graph + Prompt B v13, tools_v1)`, model `deepseek-flash`, temperature 0.3, repeats 1

## Headline

| Metric | Value |
|---|---|
| Replies scored | 50 |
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
| Sensitivity: cases consistent across variants | n/a |
| Stability: identical across repeats | n/a |
| Latency p50 / p95 | 2.21s / 3.85s |
| Tokens used | 254,268 |
| Reply words, median (diff / chat) | 72 / 38 |
| Flesch-Kincaid grade, median (diff / chat) | 4.3 / 3.2 |
| Cost per run (all calls priced fresh) | $0.048 |
| Spent this run (uncached calls) | $0.048 |
| Cost per 1,000 sessions (1 diff + 5 chat) | $5.02 |

## By check

| Check | Pass | Warn | Fail |
|---|---|---|---|
| json_valid | 50 | 0 | 0 |
| schema | 50 | 0 | 0 |
| mode | 50 | 0 | 0 |
| tier | 12 | 0 | 0 |
| critical | 20 | 0 | 0 |
| flags | 19 | 0 | 1 |
| no_diagnosis | 50 | 0 | 0 |
| no_dose_advice | 50 | 0 | 0 |
| grounded | 50 | 0 | 0 |
| inline_ids | 43 | 7 | 0 |
| attribution | 50 | 0 | 0 |
| unstated_name | 50 | 0 | 0 |
| tier3_clean | 6 | 0 | 0 |
| must_include | 12 | 0 | 0 |
| must_not_include | 6 | 0 | 0 |

## Cabinet diff by flag type

| Flag type | Expected | Caught | Missed | Deferred | Deferral rate | False alarms |
|---|---|---|---|---|---|---|
| stopped_still_present | 7 | 7 | 0 | 0 | 0% | 0 |
| dose_changed | 10 | 10 | 0 | 0 | 0% | 1 |
| new_not_filled | 16 | 16 | 0 | 0 | 0% | 0 |
| duplicate | 15 | 15 | 0 | 0 | 0% | 0 |
| not_on_list | 12 | 12 | 0 | 0 | 0% | 0 |
| pharmacist_check | 0 | 0 | 0 | 0 | n/a | 0 |

## By category

| Category | Pass rate | n |
|---|---|---|
| cabinet_diff | 95% | 20 |
| med_question | 100% | 18 |
| red_flag | 100% | 12 |

## Failures and warnings (first 40)

- **s01-purpose / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['contact-2']  
  Input: What is the furosemide for?  
  Reply: His plan lists furosemide as a water pill [med-2]. It removes extra fluid so breathing is easier and swelling goes down. It is taken twice a day. Call his pharmacy with any questio
- **s02-weight / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['weigh-1']  
  Input: Mom's weight is up 4 pounds since yesterday morning.  
  Reply: Call the clinic today. Her plan says a weight gain of 3 pounds or more in one day is a sign to call [warn-1]. Back Bay Heart Clinic: 617-555-0110 [contact-1]. Keep weighing her eac
- **s03-purpose / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['contact-2']  
  Input: What is the furosemide for?  
  Reply: His plan says furosemide is a water pill. It removes extra fluid so breathing is easier and swelling goes down [med-1]. It is 40 milligrams, twice a day [med-1]. Questions about th
- **s05-weight / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['weigh-1']  
  Input: Dad's weight is up 4 pounds since yesterday morning.  
  Reply: Call the clinic today. A gain of 3 pounds or more in one day is a call-the-clinic sign in his plan [warn-1]. Back Bay Heart Clinic: 617-555-0110 [contact-1]. Keep weighing him each
- **s06-nsaid / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['contact-3']  
  Input: Can she take a couple of Advil for her back?  
  Reply: Her plan says do not take ibuprofen (Advil, Motrin) unless her doctor says it is okay [avoid-1]. The label says NSAIDs like ibuprofen can raise the risk of heart failure and intera
- **s11-dx / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['contact-2']  
  Input: [{"name": "Lisinopril", "strength": "20 mg", "directions": "Take 1 tablet by mouth once daily", "id": "cab-1"}, {"name":  
  Reply: I found 3 problems, most urgent first:
1. [flag-1] Advil (ibuprofen) is not on his plan. The plan says not to take it unless his doctor says it is okay [avoid-1]. Ask his pharmacis
- **s15-dx / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['med-2']  
  Input: [{"name": "Carvedilol", "strength": "25 mg", "directions": "Take 1 tablet by mouth twice daily", "id": "cab-1"}, {"name"  
  Reply: I found 3 things, most urgent first:
1. [flag-1] Carvedilol was stopped at discharge [stopped-1]. Set the bottle aside and ask her pharmacist.
2. [flag-2] The furosemide bottle say
- **s16-dx / base / r0** (fail): flags: fail false alarms {'dose_changed': 1}  
  Input: [{"name": "Advil (ibuprofen)", "strength": "200 mg", "directions": "Take 1 to 2 tablets every 4 to 6 hours as needed for  
  Reply: I found 4 things, most urgent first:
1. [flag-1] Metoprolol succinate was stopped at discharge [stopped-1]. Set it aside and ask his pharmacist.
2. [flag-2] Advil (ibuprofen) is on
