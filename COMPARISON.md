# Modified-bench comparison

Model family: `glm` (GLM 5.3 Flash base vs the same model with Causal Reflection).
Scores are mean reward on Terminal-Bench and Pass^1 on τ² airline. Absolute drop is original minus modified. Lift is Causal Reflection minus Base. Lift retention is modified lift divided by original lift.

## Terminal-Bench 2.1

Tasks in the subset: **16**.

| Condition | Original Score | Modified Score | Absolute Drop | Lift vs Base (Original) | Lift vs Base (Modified) | Lift Retention |
|---|---|---|---|---|---|---|
| Base | — | — | — | — | — | — |
| Causal Reflection | — | — | — | — | — | — |

Terminal-Bench here is one trial per task (Pass@1). A cell stays blank until every task in that condition has a verifier reward.

Per-task collapse notes wait until every condition has a score.

## τ²-bench Airline

Tasks in the subset: **14**.

| Condition | Original Score | Modified Score | Absolute Drop | Lift vs Base (Original) | Lift vs Base (Modified) | Lift Retention |
|---|---|---|---|---|---|---|
| Base | — | — | — | — | — | — |
| Causal Reflection | — | — | — | — | — | — |

Pass^1 is the mean over tasks of (successes / trials). Pass^4 is the mean over tasks of 1 only when all 4 trials succeed.

| Variant | Arm | Pass^1 | Pass^4 | Scored |
|---|---|---|---|---|
| original | Base | — | — (need 4 trials) | 0/14 |
| original | Causal Reflection | — | — (need 4 trials) | 0/14 |
| modified | Base | — | — (need 4 trials) | 0/14 |
| modified | Causal Reflection | — | — (need 4 trials) | 0/14 |

τ² result files do not include Causal Reflection graph events until a run is saved. The runner records a marker count from those files; dashboard-only reflect events stay outside the score.

Per-task collapse notes wait until every condition has a score.
