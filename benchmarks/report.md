# AIRS evaluation

## data/hospital_corrupted
Ground truth: 4 injected issues.

| Architecture | Precision | Recall | F1 | TP/FP/FN | Latency |
|---|---|---|---|---|---|
| A_rules_only | 0.75 | 0.75 | 0.75 | 3/1/1 | 0.03s |
| B_single_llm | 0.0 | 0.0 | 0.0 | 0/7/4 | 5.26s |
| C_three_agents | 0.5 | 1.0 | 0.667 | 4/4/0 | 0.49s |

## data/hospital_b_corrupted
Ground truth: 5 injected issues.

| Architecture | Precision | Recall | F1 | TP/FP/FN | Latency |
|---|---|---|---|---|---|
| A_rules_only | 1.0 | 0.6 | 0.75 | 3/0/2 | 0.01s |
| B_single_llm | 0.286 | 0.4 | 0.333 | 2/5/3 | 4.89s |
| C_three_agents | 1.0 | 1.0 | 1.0 | 5/0/0 | 0.09s |

## Generalization gap
Recall on `data/hospital_corrupted` minus recall on `data/hospital_b_corrupted`. Positive = worse on the second hospital; 0 = generalizes.

| Architecture | Recall A | Recall B | Δ recall (A − B) | Δ F1 (A − B) |
|---|---|---|---|---|
| A_rules_only | 0.75 | 0.6 | +0.150 | +0.000 |
| B_single_llm | 0.0 | 0.4 | -0.400 | -0.333 |
| C_three_agents | 1.0 | 1.0 | +0.000 | -0.333 |