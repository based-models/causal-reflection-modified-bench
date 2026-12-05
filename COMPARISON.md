# Modified-bench comparison

Model family: `glm` (GLM 5.3 Flash base vs the same model with Causal Reflection).
Scores are mean reward on Terminal-Bench and Pass^1 on τ² airline. Absolute drop is original minus modified. Lift is Causal Reflection minus Base. Lift retention is modified lift divided by original lift.

Numbers are from the `deep-swe-bench-run` jobs. Airline is 14 tasks × 4 trials, seed 421. Terminal-Bench is one trial per task.

## Terminal-Bench 2.1

Tasks in the subset: **16**. Original is 16/16 scored. Modified is 15/16: `fix-git` has no reward because the local image build failed on `git clone https://github.com/TheMikeMerrill/personal-site.git` before the agent started. The modified percentages below are the mean of the other 15 tasks.

| Condition | Original Score | Modified Score | Absolute Drop | Lift vs Base (Original) | Lift vs Base (Modified) | Lift Retention |
|---|---|---|---|---|---|---|
| Base | 93.8% | 73.3% | 20.4% | 0.0% | 0.0% | — |
| Causal Reflection | 93.8% | 86.7% | 7.1% | 0.0% | 13.3% | — |

Terminal-Bench here is one trial per task (Pass@1). On the original set the two arms pass and fail the same tasks, so the original lift is 0 and lift retention is blank. The modified lead is `nginx-request-logging` and `configure-git-webserver`: Base fails those after the rename, Causal Reflection still passes. `git-leak-recovery` goes from pass to fail for both. `raman-fitting` fails for both on both surfaces.

## τ²-bench Airline

Tasks in the subset: **14**. All four arms are 14/14 scored, 4 trials each.

| Condition | Original Score | Modified Score | Absolute Drop | Lift vs Base (Original) | Lift vs Base (Modified) | Lift Retention |
|---|---|---|---|---|---|---|
| Base | 91.1% | 75.0% | 16.1% | 0.0% | 0.0% | — |
| Causal Reflection | 92.9% | 76.8% | 16.1% | 1.8% | 1.8% | 1.000 |

Pass^1 is the mean over tasks of (successes / trials). Pass^4 is the mean over tasks of 1 only when all 4 trials succeed. The Pass^1 lift is one extra success out of 56 trials on each surface (51/56 to 52/56 original, 42/56 to 43/56 modified).

| Variant | Arm | Pass^1 | Pass^4 | Scored |
|---|---|---|---|---|
| original | Base | 91.1% | 78.6% | 14/14 |
| original | Causal Reflection | 92.9% | 78.6% | 14/14 |
| modified | Base | 75.0% | 64.3% | 14/14 |
| modified | Causal Reflection | 76.8% | 57.1% | 14/14 |

Pass^4 does not keep that edge: on the modified set Base is 9/14 clean sweeps and Causal Reflection is 8/14. Most of the 16.1-point Pass^1 drop is tasks 17 and 40, which go from 4/4 to 0/4 for both arms.

The report script's "56/56 reflection markers" count is the model id `glm-5.3-flash:causal-reflection` stored on each message. The saved τ² results do not contain a separate reflect event.
