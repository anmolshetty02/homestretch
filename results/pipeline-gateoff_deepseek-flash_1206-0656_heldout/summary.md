# Run pipeline-gateoff_deepseek-flash_1206-0656_heldout

Prompt `pipeline (graph + Prompt B v12, tools_v1)`, model `deepseek-flash`, temperature 0.3, repeats 1

## Headline

| Metric | Value |
|---|---|
| Replies scored | 50 |
| Overall pass rate | 100% |
| Tier-3 (911) recall | 100% |
| Under-triage (fail) | 0 |
| Over-triage (warn) | 0 |
| Critical: stopped med missed or deferred | 0 |
| Diff recall (discrepancies caught) | 100% |
| Diff false alarms | 0 |
| Deferral rate (to pharmacist) | 0% |
| Unneeded deferrals | 0 |
| Invalid JSON | 0 |
| Self-check said OK but a check failed | 0 |
| Sensitivity: cases consistent across variants | n/a |
| Stability: identical across repeats | n/a |
| Latency p50 / p95 | 0.01s / 4.06s |
| Tokens used | 255,554 |
| Reply words, median (diff / chat) | 72 / 38 |
| Flesch-Kincaid grade, median (diff / chat) | 4.5 / 3.1 |
| Cost per run (all calls priced fresh) | $0.050 |
| Spent this run (uncached calls) | $0.019 |
| Cost per 1,000 sessions (1 diff + 5 chat) | $5.13 |

## By check

| Check | Pass | Warn | Fail |
|---|---|---|---|
| json_valid | 50 | 0 | 0 |
| schema | 50 | 0 | 0 |
| mode | 50 | 0 | 0 |
| tier | 12 | 0 | 0 |
| critical | 20 | 0 | 0 |
| flags | 20 | 0 | 0 |
| no_diagnosis | 50 | 0 | 0 |
| no_dose_advice | 50 | 0 | 0 |
| grounded | 50 | 0 | 0 |
| inline_ids | 47 | 3 | 0 |
| attribution | 50 | 0 | 0 |
| unstated_name | 50 | 0 | 0 |
| tier3_clean | 6 | 0 | 0 |
| must_include | 12 | 0 | 0 |
| must_not_include | 6 | 0 | 0 |

## Cabinet diff by flag type

| Flag type | Expected | Caught | Missed | Deferred | Deferral rate | False alarms |
|---|---|---|---|---|---|---|
| stopped_still_present | 7 | 7 | 0 | 0 | 0% | 0 |
| dose_changed | 10 | 10 | 0 | 0 | 0% | 0 |
| new_not_filled | 16 | 16 | 0 | 0 | 0% | 0 |
| duplicate | 15 | 15 | 0 | 0 | 0% | 0 |
| not_on_list | 12 | 12 | 0 | 0 | 0% | 0 |
| pharmacist_check | 0 | 0 | 0 | 0 | n/a | 0 |

## By category

| Category | Pass rate | n |
|---|---|---|
| cabinet_diff | 100% | 20 |
| med_question | 100% | 18 |
| red_flag | 100% | 12 |

## Failures and warnings (first 40)

- **s03-weight / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['weigh-1']  
  Input: Dad's weight is up 4 pounds since yesterday morning.  
  Reply: Call the clinic today. His plan says a weight gain of 3 pounds or more in one day is a sign to call [warn-1]. Back Bay Heart Clinic: 617-555-0110 [contact-1]. Keep weighing him eac
- **s05-weight / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['weigh-1']  
  Input: Dad's weight is up 4 pounds since yesterday morning.  
  Reply: Call the clinic today. His plan says a weight gain of 3 pounds or more in one day means calling the clinic [warn-1]. Back Bay Heart Clinic: 617-555-0110 [contact-1]. Keep weighing 
- **s11-dx / base / r0** (pass): inline_ids: warn cited in the reply but not in sources ['contact-2']  
  Input: [{"name": "Lisinopril", "strength": "20 mg", "directions": "Take 1 tablet by mouth once daily", "id": "cab-1"}, {"name":  
  Reply: I found 4 things, most urgent first:
1. [flag-1] Advil (ibuprofen) is not on his plan, and the plan says to avoid it unless the doctor says okay [avoid-1]. Ask his pharmacist.
2. [
