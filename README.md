# Modified-bench check

Internal robustness check for Causal Reflection. It asks whether the lift of GLM 5.3 Flash + Causal Reflection over the same base model survives when the surface form of a task changes and the causal solution does not.

This directory does not submit anything to a public leaderboard. It does not call a model. Running an arm is a separate step.

## Scope and limitations

This is a small diagnostic. The scores are in `COMPARISON.md`.

- The subsets are 16 Terminal-Bench tasks and 14 airline tasks. The full suites are 89 and 50.
- Original scores sit near the ceiling, so there is little room for a lift before the surface change. Terminal-Bench is 93.8% for both arms. Airline Pass^1 is 91.1% and 92.9%.
- Terminal-Bench is one trial per task. One pass or fail moves the 16-task mean by about 6 points.
- Modified Terminal-Bench leaves out `fix-git`. The image build failed before the agent started, so those percentages are 15 tasks.
- Airline Pass^1 averages successes across 4 trials. Pass^4 counts a task only when all 4 succeed. On the reported pairing, Pass^1 lift is 1.8 points on the original set and 5.4 on the modified set. Pass^4 lift is 0 and 14.3 points on those same sets.
- The lift shows up under the surface shift. On the original Terminal-Bench tasks the arms pass and fail the same tasks. On the original airline tasks the Pass^1 gap is one success, 51/56 versus 52/56. Airline original scores are seed 421 and modified scores are seed 422.

## What is already generated

Regeneration is deterministic (`SEED = 21`).

| Bench | Subset | Where the modified tasks are |
|---|---|---|
| Terminal-Bench 2.1 | 16 tasks | `generated/terminal/<task>/` |
| τ² airline | 14 tasks | `generated/airline/data/` (`TAU2_DATA_DIR`) |

`scripts/validate.py` checks that tool sequences, prices, policy fees, and the verifier's success predicates still match the originals. It passed on the files in `generated/`.

`COMPARISON.md` is the score table from the finished runs.

## Subsets

Terminal-Bench tasks are from the campaign slice, with agent timeouts of at most 1800s. Categories cover software engineering, security, systems, data, debugging, file recovery, and scientific computing. Easy, medium, and hard are all present.

`fix-git`, `cobol-modernization`, `openssl-selfsigned-cert`, `nginx-request-logging`, `kv-store-grpc`, `log-summary-date-ranges`, `regex-log`, `git-leak-recovery`, `vulnerable-secret`, `db-wal-recovery`, `sqlite-db-truncate`, `configure-git-webserver`, `cancel-async-tasks`, `crack-7z-hash`, `raman-fitting`, `build-cython-ext`.

Airline tasks cover refusal, lookup, booking, cancellation, flight changes, baggage, and transfer:

`0`, `1`, `3`, `5`, `8`, `9`, `11`, `12`, `13`, `14`, `17`, `19`, `23`, `40`.

The airline database is relabeled in full, because flights and users are shared. Only these 14 ids are evaluated.

## What the surface edit changes

Terminal-Bench, per task, in one pass so a new name cannot be renamed again:

- Instruction wording.
- File names, directories, service names, ports, log paths, and incidental labels that the instruction and the verifier both name. The same map is written through `instruction.md`, `environment/`, `tests/`, and `solution/`.
- Two distractor files under `environment/distractors/`, copied to `/opt/unrelated-notes/` and not read by the tests.
- The published `docker_image` line is removed so Harbor builds the local Dockerfile. Otherwise the prebuilt image would still contain the old filenames.

Left alone on purpose: key sizes, certificate lifetime, nginx rate limits, gRPC field names (`val` / `value`), CSV columns, Raman peak names (`G`, `2D`), the XOR-encoded flag bytes, the pyknotid package, and the `master` branch in `fix-git`. Those are the solution, not the label.

τ² airline:

- User wording is paraphrased, and the first sentence of the reason and of the known facts moves to the end.
- Carrier designator `HAT` becomes `VXR`.
- The 20 airports rotate by 7 positions. City names and IATA codes move together, including `ORD`/`PHL` style mentions and the informal `sf to ny` phrases.
- Reservation ids, user ids, display names, and matching emails are remapped. Account-holder passenger records use the new name. Other passengers, such as an added traveler, keep theirs.
- Every ISO date, and every spoken `May N` / `May Nth`, moves forward by one day. The policy clock moves from `2024-05-15 15:00:00 EST` to `2024-05-16 15:00:00 EST`.
- Tool names, argument keys, action order, cabin, membership, insurance, flight status, and prices stay. `communicate_info` numbers stay, because those are the amounts the judge expects. Bag and insurance fees in the policy stay at $50 and $30.

The one-day shift is as far as the calendar can move without leaving May 2024. The airline tool looks up an overnight connection with a hardcoded `2024-05-` prefix, so a larger shift would make some solution paths unsolvable. Prices are not scaled for the same reason: the spoken totals in `communicate_info` are part of the checked end state.

## Layout

```text
source/terminal-bench-2-1/     vendored task trees (revision 12b7565679ce)
subset/                        task id lists
generated/terminal/            modified Harbor tasks
generated/airline/data/        modified τ² data directory
jobs/                          run output (gitignored)
results/                       comparison csv/json plus a copy of the table
COMPARISON.md                  the table
scripts/generate.py            rebuild generated/
scripts/validate.py            structural checks, no model calls
scripts/run_terminal.py        one Harbor arm
scripts/run_airline.py         one τ² arm
scripts/report.py              fill COMPARISON.md from jobs/
```

Original Terminal-Bench tasks stay on the Harbor dataset `terminal-bench/terminal-bench-2-1`. Original airline tasks are read from `../tau2-bench/data` in this workspace, which is the tree the modified copy was built from. Original and modified must stay paired to that tree.

The Terminal-Bench source revision is `12b7565679ce5006230b820666353673a133db93` from `harbor-framework/terminal-bench-2-1`.

## Regenerate

```bash
cd modified_bench_check
python3 scripts/generate.py
python3 scripts/validate.py
```

No API keys. `validate.py` exits non-zero if a tool sequence, a price, a policy rule, or a preserved verifier token drifted.

## Run

Do this from `modified_bench_check`. Keys live in the existing bench repos (`causal-reflection-terminal-bench/.env` and `causal-reflection-tau2-bench/.env`), the same files those benches already use.

GLM 5.3 Flash is the default model. Base is `--arm baseline` (Fireworks `glm-5p3-flash`). Causal Reflection is `--arm causal` (`glm-5.3-flash:causal-reflection` on the Based Models API). The agent loop is unchanged: Harbor `terminus-2` for Terminal-Bench, τ² `bench-agent` for airline.

Terminal-Bench needs `harbor` on `PATH` (`uv tool install 'harbor>=0.20'`) and Docker. Modified tasks build locally the first time, because they do not use the published image.

Airline needs the τ² bench venv from that repo's README (`pip install -e .` in `causal-reflection-tau2-bench`) and `OPENAI_API_KEY` for the `gpt-5.2` user simulator at temperature 0. Default is 4 trials, 200 steps, seed `421` on both variants. The causal session id includes `original` or `modified`, so the two graphs do not share a session. Save names also include the variant.

Dry-run prints the resolved command and does not call a model:

```bash
python3 scripts/run_terminal.py --variant original --arm baseline --dry-run --task fix-git
python3 scripts/run_airline.py --variant modified --arm causal --dry-run --task 0
```

The eight runs:

```bash
# Terminal-Bench 2.1, 16 tasks, one trial each
python3 scripts/run_terminal.py --variant original --arm baseline
python3 scripts/run_terminal.py --variant original --arm causal
python3 scripts/run_terminal.py --variant modified --arm baseline
python3 scripts/run_terminal.py --variant modified --arm causal

# τ² airline, 14 tasks, 4 trials (Pass^4)
python3 scripts/run_airline.py --variant original --arm baseline
python3 scripts/run_airline.py --variant original --arm causal
python3 scripts/run_airline.py --variant modified --arm baseline
python3 scripts/run_airline.py --variant modified --arm causal

python3 scripts/report.py
```

A finished Terminal-Bench task is skipped unless you pass `--force`. τ² resumes from its own save. Re-running a causal arm with the same run id continues that session; pass a new `--run-id` on the terminal runner, or change `--seed` on the airline runner, when you want an empty graph.

Jobs land in:

```text
jobs/terminal/{original|modified}/glm/{baseline|causal}/<task>/
jobs/airline/{original|modified}/glm/{baseline|causal}/results.json
jobs/airline/{original|modified}/glm/{baseline|causal}/events.jsonl
```

Each airline event row has the task id, reward, and whether the saved simulation contained a reflection marker. Terminal-Bench appends the same kind of row to `events.jsonl` next to the arm directory. The τ² and Harbor result files do not currently carry the API's reflect trace. Marker counts stay at zero unless a key or string in the saved result actually says so. Session graphs remain on the Causal Reflection dashboard, under run ids `tb21-modcheck-<variant>-glm-causal` and `tau2-airline-glm-causal-modcheck-<variant>-s421`.

## How the table is computed

`scripts/report.py` writes `COMPARISON.md`, `results/COMPARISON.md`, `results/comparison.csv`, and `results/comparison.json`.

For each bench the rows are Base and Causal Reflection.

| Column | Definition |
|---|---|
| Original Score | Mean reward on the original subset. Airline uses Pass^1. |
| Modified Score | The same mean on the modified subset. |
| Absolute Drop | Original minus modified. |
| Lift vs Base (Original) | Causal Reflection minus Base on the original subset. Base's lift is 0. |
| Lift vs Base (Modified) | Causal Reflection minus Base on the modified subset. |
| Lift Retention | Modified lift divided by original lift. Blank when the original lift is 0 or a score is missing. |

A score stays blank until every task in that condition has a reward. Missing tasks are not treated as zeros.

Airline Pass^1 is the mean, over tasks, of successes divided by trials. Pass^4 is the mean, over tasks, of 1 when all 4 trials succeeded and 0 otherwise. Both are reported for the original and modified subsets.

The qualitative note lists tasks where Causal Reflection passed and Base failed on the original surface, and that pass/fail gap is gone on the modified surface. That note is empty until the runs exist.
