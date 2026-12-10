# Retrieval, final search_drug_label (top 5, hybrid + expansion + rerank)

| Questions | Answerable | hit@1 | hit@5 | MRR | No-answer: returned nothing |
|---|---|---|---|---|---|
| A3 tuning splits (dev..heldout4) | 45 | 31/45 | 41/45 | 0.77 | 5/12 |
| A3 final held-out (heldout5) | 12 | 4/12 | 9/12 | 0.49 | 3/3 |

Answerable questions with no correct passage in the top 5:
- q31 (heldout2)
- q40 (heldout3)
- q44 (heldout3)
- q51 (heldout4)
- h02 (heldout5)
- h06 (heldout5)
- h11 (heldout5)
