"""Score Base vs Causal Reflection on the original and modified subsets."""

from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path

from modified_bench.paths import (
    AIRLINE_SUBSET_FILE,
    AIRLINE_TASKS,
    JOBS,
    RESULTS,
    TB_SUBSET_FILE,
    TERMINAL_TASKS,
)

REFLECT_KEY = re.compile(r"reflect|causal.?reflection|recover", re.IGNORECASE)
MARKER = re.compile(r"causal-reflection|reflect_tok|reflection_event", re.IGNORECASE)


def read_ids(path: Path, fallback: list[str]) -> list[str]:
    if not path.is_file():
        return list(fallback)
    names = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        name = raw.strip()
        if name and not name.startswith("#"):
            names.append(name)
    return names or list(fallback)


def pass_hat_k(num_trials: int, success_count: int, k: int) -> float | None:
    if num_trials < k:
        return None
    return math.comb(success_count, k) / math.comb(num_trials, k)


def _walk_keys(obj, hits: list[str]) -> None:
    if isinstance(obj, dict):
        for key, value in obj.items():
            if REFLECT_KEY.search(str(key)):
                hits.append(str(key))
            _walk_keys(value, hits)
    elif isinstance(obj, list):
        for item in obj:
            _walk_keys(item, hits)


def reflection_counts(payload) -> dict:
    hits: list[str] = []
    _walk_keys(payload, hits)
    text = json.dumps(payload) if not isinstance(payload, str) else payload
    markers = MARKER.findall(text)
    return {
        "reflection_key_hits": len(hits),
        "reflection_keys": sorted(set(hits))[:20],
        "reflection_marker_hits": len(markers),
        "exposed": bool(hits or markers),
    }


def _trial_reward(result: dict) -> float | None:
    verifier = result.get("verifier_result") or {}
    rewards = verifier.get("rewards") if isinstance(verifier, dict) else None
    if isinstance(rewards, dict) and "reward" in rewards:
        try:
            return float(rewards["reward"])
        except (TypeError, ValueError):
            return None
    return None


def _latest_terminal_reward(job_dir: Path) -> tuple[float | None, dict | None]:
    if not job_dir.is_dir():
        return None, None
    candidates = sorted(job_dir.glob("**/result.json"), key=lambda path: path.stat().st_mtime)
    scored: tuple[float, dict] | None = None
    for path in candidates:
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(result, dict):
            continue
        reward = _trial_reward(result)
        if reward is not None:
            scored = (reward, result)
    if scored is None:
        return None, None
    return scored


def terminal_arm(jobs: Path, variant: str, model: str, arm: str, tasks: list[str]) -> dict:
    rows = []
    for task in tasks:
        reward, result = _latest_terminal_reward(jobs / "terminal" / variant / model / arm / task)
        reflect = reflection_counts(result) if result else {
            "reflection_key_hits": 0,
            "reflection_keys": [],
            "reflection_marker_hits": 0,
            "exposed": False,
        }
        rows.append({"task": task, "reward": reward, "success": reward is not None and reward >= 1.0, **reflect})
    scored = [row for row in rows if row["reward"] is not None]
    score = sum(row["reward"] for row in scored) / len(scored) if scored else None
    return {
        "tasks": rows,
        "n": len(tasks),
        "n_scored": len(scored),
        "complete": len(scored) == len(tasks),
        "score": score,
    }


def _sim_reward(sim: dict) -> float:
    info = sim.get("reward_info") or {}
    reward = info.get("reward")
    if reward is None:
        reward = sim.get("reward")
    try:
        return float(reward)
    except (TypeError, ValueError):
        return 0.0


def airline_arm(jobs: Path, variant: str, model: str, arm: str, tasks: list[str]) -> dict:
    path = jobs / "airline" / variant / model / arm / "results.json"
    if not path.is_file():
        return {"tasks": [], "n": len(tasks), "n_scored": 0, "complete": False, "score": None, "pass_1": None, "pass_4": None, "missing_results": True}
    data = json.loads(path.read_text(encoding="utf-8"))
    grouped: dict[str, list[dict]] = {task: [] for task in tasks}
    reflect_rows = []
    for sim in data.get("simulations") or []:
        if not isinstance(sim, dict):
            continue
        task_id = str(sim.get("task_id"))
        if task_id not in grouped:
            continue
        reward = _sim_reward(sim)
        grouped[task_id].append(sim)
        reflect_rows.append({"task": task_id, "reward": reward, **reflection_counts(sim)})
    task_rows = []
    pass1_values = []
    pass4_values = []
    for task in tasks:
        sims = grouped[task]
        successes = sum(1 for sim in sims if _sim_reward(sim) >= 1.0)
        n = len(sims)
        p1 = pass_hat_k(n, successes, 1) if n else None
        p4 = pass_hat_k(n, successes, 4) if n else None
        if p1 is not None:
            pass1_values.append(p1)
        if p4 is not None:
            pass4_values.append(p4)
        task_rows.append({
            "task": task,
            "n_trials": n,
            "n_success": successes,
            "pass_1": p1,
            "pass_4": p4,
        })
    def _mean(values: list[float]) -> float | None:
        return sum(values) / len(values) if values else None
    scored = [row for row in task_rows if row["n_trials"]]
    return {
        "tasks": task_rows,
        "reflections": reflect_rows,
        "n": len(tasks),
        "n_scored": len(scored),
        "complete": len(scored) == len(tasks) and all(row["n_trials"] >= 1 for row in task_rows),
        "score": _mean(pass1_values) if len(pass1_values) == len(tasks) else None,
        "pass_1": _mean(pass1_values) if len(pass1_values) == len(tasks) else None,
        "pass_4": _mean(pass4_values) if len(pass4_values) == len(tasks) else None,
        "pass_4_ready": all(row["n_trials"] >= 4 for row in task_rows) and len(task_rows) == len(tasks),
    }


def _fmt(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{value * 100:.1f}%"


def _delta(left: float | None, right: float | None) -> float | None:
    if left is None or right is None:
        return None
    return left - right


def _ratio(numer: float | None, denom: float | None) -> float | None:
    if numer is None or denom is None or abs(denom) < 1e-12:
        return None
    return numer / denom


def condition_row(name: str, original: dict, modified: dict, base_original: dict, base_modified: dict) -> dict:
    orig = original.get("score")
    mod = modified.get("score")
    lift_orig = _delta(orig, base_original.get("score")) if name != "Base" else 0.0 if orig is not None else None
    lift_mod = _delta(mod, base_modified.get("score")) if name != "Base" else 0.0 if mod is not None else None
    if name == "Base":
        lift_orig = 0.0 if orig is not None else None
        lift_mod = 0.0 if mod is not None else None
        retention = None
    else:
        retention = _ratio(lift_mod, lift_orig)
    return {
        "condition": name,
        "original": orig,
        "modified": mod,
        "absolute_drop": _delta(orig, mod),
        "lift_original": lift_orig,
        "lift_modified": lift_mod,
        "lift_retention": retention,
        "original_complete": original.get("complete"),
        "modified_complete": modified.get("complete"),
    }


def _markdown_table(rows: list[dict]) -> str:
    header = (
        "| Condition | Original Score | Modified Score | Absolute Drop | "
        "Lift vs Base (Original) | Lift vs Base (Modified) | Lift Retention |"
    )
    rule = "|---|---|---|---|---|---|---|"
    lines = [header, rule]
    for row in rows:
        retention = "—" if row["lift_retention"] is None else f"{row['lift_retention']:.3f}"
        lines.append(
            "| {condition} | {original} | {modified} | {drop} | {lift_o} | {lift_m} | {retention} |".format(
                condition=row["condition"],
                original=_fmt(row["original"]),
                modified=_fmt(row["modified"]),
                drop=_fmt(row["absolute_drop"]),
                lift_o=_fmt(row["lift_original"]),
                lift_m=_fmt(row["lift_modified"]),
                retention=retention,
            )
        )
    return "\n".join(lines)


def _collapsed_tasks(base_o, causal_o, base_m, causal_m, key: str = "reward") -> list[str]:
    """Tasks where causal beat base on the original set and did not on the modified set."""
    def index(arm):
        return {row["task"]: row for row in arm.get("tasks") or []}

    notes = []
    bo, co, bm, cm = index(base_o), index(causal_o), index(base_m), index(causal_m)
    for task in bo:
        if task not in co or task not in bm or task not in cm:
            continue
        def success(row, field):
            value = row.get(field)
            if value is None:
                return None
            if field == "reward":
                return value >= 1.0
            return value > 0
        orig_base = success(bo[task], "pass_1" if "pass_1" in bo[task] else key)
        orig_causal = success(co[task], "pass_1" if "pass_1" in co[task] else key)
        mod_base = success(bm[task], "pass_1" if "pass_1" in bm[task] else key)
        mod_causal = success(cm[task], "pass_1" if "pass_1" in cm[task] else key)
        if None in (orig_base, orig_causal, mod_base, mod_causal):
            continue
        if orig_causal and not orig_base and not (mod_causal and not mod_base):
            notes.append(task)
    return notes


def _bench_section(title: str, rows: list[dict], extra: list[str], collapsed: list[str], n: int) -> str:
    parts = [f"## {title}", "", f"Tasks in the subset: **{n}**.", "", _markdown_table(rows), ""]
    parts.extend(extra)
    if collapsed:
        listed = ", ".join(f"`{task}`" for task in collapsed)
        parts.append(
            "Causal Reflection's pass/fail advantage over Base disappeared on the modified "
            f"surface for: {listed}."
        )
    elif all(row["original"] is not None and row["modified"] is not None for row in rows):
        parts.append(
            "No subset task lost a pass/fail advantage for Causal Reflection when only the surface form changed."
        )
    else:
        parts.append("Per-task collapse notes wait until every condition has a score.")
    parts.append("")
    return "\n".join(parts)


def build_report(jobs: Path, model: str = "glm") -> dict:
    tb_tasks = read_ids(TB_SUBSET_FILE, TERMINAL_TASKS)
    air_tasks = read_ids(AIRLINE_SUBSET_FILE, AIRLINE_TASKS)
    terminal = {
        variant: {
            arm: terminal_arm(jobs, variant, model, arm, tb_tasks)
            for arm in ("baseline", "causal")
        }
        for variant in ("original", "modified")
    }
    airline = {
        variant: {
            arm: airline_arm(jobs, variant, model, arm, air_tasks)
            for arm in ("baseline", "causal")
        }
        for variant in ("original", "modified")
    }
    tb_rows = [
        condition_row(
            "Base",
            terminal["original"]["baseline"],
            terminal["modified"]["baseline"],
            terminal["original"]["baseline"],
            terminal["modified"]["baseline"],
        ),
        condition_row(
            "Causal Reflection",
            terminal["original"]["causal"],
            terminal["modified"]["causal"],
            terminal["original"]["baseline"],
            terminal["modified"]["baseline"],
        ),
    ]
    air_rows = [
        condition_row(
            "Base",
            airline["original"]["baseline"],
            airline["modified"]["baseline"],
            airline["original"]["baseline"],
            airline["modified"]["baseline"],
        ),
        condition_row(
            "Causal Reflection",
            airline["original"]["causal"],
            airline["modified"]["causal"],
            airline["original"]["baseline"],
            airline["modified"]["baseline"],
        ),
    ]
    tb_collapsed = _collapsed_tasks(
        terminal["original"]["baseline"],
        terminal["original"]["causal"],
        terminal["modified"]["baseline"],
        terminal["modified"]["causal"],
    )
    air_collapsed = _collapsed_tasks(
        airline["original"]["baseline"],
        airline["original"]["causal"],
        airline["modified"]["baseline"],
        airline["modified"]["causal"],
    )
    return {
        "model": model,
        "terminal": {"n": len(tb_tasks), "rows": tb_rows, "arms": terminal, "collapsed": tb_collapsed},
        "airline": {"n": len(air_tasks), "rows": air_rows, "arms": airline, "collapsed": air_collapsed},
    }


def _airline_extra(arms: dict) -> list[str]:
    lines = ["Pass^1 is the mean over tasks of (successes / trials). Pass^4 is the mean over tasks of 1 only when all 4 trials succeed.", ""]
    lines.append("| Variant | Arm | Pass^1 | Pass^4 | Scored |")
    lines.append("|---|---|---|---|---|")
    for variant in ("original", "modified"):
        for arm, label in (("baseline", "Base"), ("causal", "Causal Reflection")):
            block = arms[variant][arm]
            p4 = _fmt(block.get("pass_4")) if block.get("pass_4_ready") else "— (need 4 trials)"
            lines.append(
                f"| {variant} | {label} | {_fmt(block.get('pass_1'))} | {p4} | {block.get('n_scored')}/{block.get('n')} |"
            )
    lines.append("")
    exposed = []
    for variant in ("original", "modified"):
        reflections = arms[variant]["causal"].get("reflections") or []
        hits = sum(1 for row in reflections if row.get("exposed"))
        if reflections:
            exposed.append(f"{variant} causal trials with a reflection marker in the result file: {hits}/{len(reflections)}")
    if exposed:
        lines.append("Reflection markers are counted only when the saved τ² result actually contains them. " + " ".join(exposed) + ".")
    else:
        lines.append(
            "τ² result files do not include Causal Reflection graph events until a run is saved. "
            "The runner records a marker count from those files; dashboard-only reflect events stay outside the score."
        )
    lines.append("")
    return lines


def render_markdown(report: dict) -> str:
    model = report["model"]
    parts = [
        "# Modified-bench comparison",
        "",
        f"Model family: `{model}` (GLM 5.3 Flash base vs the same model with Causal Reflection).",
        "Scores are mean reward on Terminal-Bench and Pass^1 on τ² airline. "
        "Absolute drop is original minus modified. "
        "Lift is Causal Reflection minus Base. "
        "Lift retention is modified lift divided by original lift.",
        "",
        _bench_section(
            "Terminal-Bench 2.1",
            report["terminal"]["rows"],
            [
                "Terminal-Bench here is one trial per task (Pass@1). "
                "A cell stays blank until every task in that condition has a verifier reward.",
                "",
            ],
            report["terminal"]["collapsed"],
            report["terminal"]["n"],
        ),
        _bench_section(
            "τ²-bench Airline",
            report["airline"]["rows"],
            _airline_extra(report["airline"]["arms"]),
            report["airline"]["collapsed"],
            report["airline"]["n"],
        ),
    ]
    return "\n".join(parts).rstrip() + "\n"


def write_report(jobs: Path | None = None, model: str = "glm", dest: Path | None = None) -> Path:
    jobs = jobs or JOBS
    dest = dest or RESULTS
    dest.mkdir(parents=True, exist_ok=True)
    report = build_report(jobs, model=model)
    markdown = render_markdown(report)
    (dest / "COMPARISON.md").write_text(markdown, encoding="utf-8")
    (dest / "comparison.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    csv_path = dest / "comparison.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "bench",
                "condition",
                "original_score",
                "modified_score",
                "absolute_drop",
                "lift_vs_base_original",
                "lift_vs_base_modified",
                "lift_retention",
            ],
        )
        writer.writeheader()
        for bench, block in (("terminal-bench-2.1", report["terminal"]), ("tau2-airline", report["airline"])):
            for row in block["rows"]:
                writer.writerow({
                    "bench": bench,
                    "condition": row["condition"],
                    "original_score": row["original"],
                    "modified_score": row["modified"],
                    "absolute_drop": row["absolute_drop"],
                    "lift_vs_base_original": row["lift_original"],
                    "lift_vs_base_modified": row["lift_modified"],
                    "lift_retention": row["lift_retention"],
                })
    return dest / "COMPARISON.md"
