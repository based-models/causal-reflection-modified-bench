# Modified-bench comparison

Model family: `glm` (GLM 5.3 Flash base vs the same model with Causal Reflection).
Scores are mean reward on Terminal-Bench and Pass^1 on τ² airline. Absolute drop is original minus modified. Lift is Causal Reflection minus Base. Lift retention is modified lift divided by original lift.

Numbers are from the `deep-swe-bench-run` jobs. Terminal-Bench is one trial per task. Airline is 14 tasks × 4 trials. The airline rows use seed 421 for the original tasks and seed 422 for the modified tasks.

## Terminal-Bench 2.1

Tasks in the subset: **16**. Original is 16/16 scored. Modified is 15/16: `fix-git` has no reward because the local image build failed on `git clone https://github.com/TheMikeMerrill/personal-site.git` before the agent started. The modified percentages below are the mean of the other 15 tasks.

| Condition | Original Score | Modified Score | Absolute Drop | Lift vs Base (Original) | Lift vs Base (Modified) | Lift Retention |
|---|---|---|---|---|---|---|
| Base | 93.8% | 73.3% | 20.4% | 0.0% | 0.0% | — |
| Causal Reflection | 93.8% | 86.7% | 7.1% | 0.0% | 13.3% | — |

Terminal-Bench here is one trial per task (Pass@1). On the original set the two arms pass and fail the same tasks, so the original lift is 0 and lift retention is blank. The modified lead is `nginx-request-logging` and `configure-git-webserver`: Base fails those after the rename, Causal Reflection still passes. `git-leak-recovery` goes from pass to fail for both. `raman-fitting` fails for both on both surfaces.

## τ²-bench Airline

Tasks in the subset: **14**. All four arms are 14/14 scored, 4 trials each. Original scores are seed 421. Modified scores are seed 422.

| Condition | Original Score | Modified Score | Absolute Drop | Lift vs Base (Original) | Lift vs Base (Modified) | Lift Retention |
|---|---|---|---|---|---|---|
| Base | 91.1% | 73.2% | 17.9% | 0.0% | 0.0% | — |
| Causal Reflection | 92.9% | 78.6% | 14.3% | 1.8% | 5.4% | 3.000 |

Pass^1 is the mean over tasks of (successes / trials). On seed 421 the original arms are 51/56 and 52/56. On seed 422 the modified arms are 41/56 and 44/56.

Pass^4 is the mean over tasks of 1 only when all 4 trials succeed. Those results are in the same runs:

| Variant | Seed | Arm | Pass^1 | Pass^4 | Clean sweeps | Scored |
|---|---|---|---|---|---|---|
| original | 421 | Base | 91.1% | 78.6% | 11/14 | 14/14 |
| original | 421 | Causal Reflection | 92.9% | 78.6% | 11/14 | 14/14 |
| modified | 422 | Base | 73.2% | 50.0% | 7/14 | 14/14 |
| modified | 422 | Causal Reflection | 78.6% | 64.3% | 9/14 | 14/14 |

On this pairing the Pass^4 lift is 0 on the original set and 14.3 points on the modified set (7/14 clean sweeps to 9/14). Tasks 17 and 40 are 0/4 for both modified arms.
