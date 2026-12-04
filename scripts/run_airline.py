#!/usr/bin/env python3
"""Run Base or Causal Reflection on original or modified τ² airline tasks.

This is the same harness as ``causal-reflection-tau2-bench/scripts/run_arm.py``:
same agent, same headers, same trial count. The only switch is ``TAU2_DATA_DIR``.
Original data is the workspace ``tau2-bench/data`` tree. Modified data is the
generated copy. The user-simulator seed is the same for both variants so the
RNG is not an extra confound; the causal run id includes the variant so the
two graphs do not share a session.

``cr_tau2.run.apply_process_env`` points ``TAU2_DATA_DIR`` back at the bench
repo's vendor checkout. This runner sets the directory before τ² is imported,
then restores it after that helper runs.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
TAU_REPO = WORKSPACE / "causal-reflection-tau2-bench"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(TAU_REPO))

from modified_bench.paths import (  # noqa: E402
    AIRLINE_DATA,
    AIRLINE_EVAL_SEED,
    AIRLINE_SUBSET_FILE,
    AIRLINE_TASKS,
    JOBS,
    TAU_DATA_ORIGINAL,
)
from modified_bench.report import reflection_counts  # noqa: E402


def read_ids(path: Path) -> list[str]:
    names = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        name = raw.strip()
        if name and not name.startswith("#"):
            names.append(name)
    return names


def data_dir_for(variant: str) -> Path:
    if variant == "original":
        return TAU_DATA_ORIGINAL
    return AIRLINE_DATA


def write_events(results_path: Path, dest: Path) -> None:
    if not results_path.is_file():
        return
    data = json.loads(results_path.read_text(encoding="utf-8"))
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", encoding="utf-8") as handle:
        for sim in data.get("simulations") or []:
            if not isinstance(sim, dict):
                continue
            info = sim.get("reward_info") or {}
            reward = info.get("reward", sim.get("reward"))
            event = {
                "task_id": sim.get("task_id"),
                "trial": sim.get("trial"),
                "reward": reward,
                "success": reward is not None and float(reward) >= 1.0,
                **reflection_counts(sim),
            }
            handle.write(json.dumps(event) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run one τ² airline surface-check arm.")
    parser.add_argument("--variant", required=True, choices=["original", "modified"])
    parser.add_argument("--arm", required=True, choices=["baseline", "causal"])
    parser.add_argument("--model", default="glm")
    parser.add_argument("--tasks", type=Path, default=AIRLINE_SUBSET_FILE)
    parser.add_argument("--task", help="Run one task id from the subset.")
    parser.add_argument("--env-file", type=Path, default=TAU_REPO / ".env")
    parser.add_argument("--jobs-root", type=Path, default=JOBS / "airline")
    parser.add_argument("--num-trials", type=int, default=4)
    parser.add_argument("--max-steps", type=int, default=200)
    parser.add_argument("--seed", type=int, default=AIRLINE_EVAL_SEED)
    parser.add_argument("--max-concurrency", type=int, default=1)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    names = read_ids(args.tasks) if args.tasks.is_file() else list(AIRLINE_TASKS)
    if args.task:
        if args.task not in names:
            raise SystemExit(f"{args.task} is not in {args.tasks}")
        names = [args.task]
    data_dir = data_dir_for(args.variant)
    tasks_file = data_dir / "tau2" / "domains" / "airline" / "tasks.json"
    if args.variant == "modified" and not tasks_file.is_file():
        raise SystemExit(f"Missing {tasks_file}. Run: python3 scripts/generate.py")
    if args.variant == "original" and not tasks_file.is_file():
        raise SystemExit(f"Missing original airline data at {tasks_file}")

    from cr_tau2.arm import causal_headers
    from cr_tau2.campaign import AGENT_NAME, AIRLINE_TASK_SPLIT, arm_config, load_env, redact
    from cr_tau2.models import MODELS
    from cr_tau2.openrouter import validate_user_credentials

    if args.model not in MODELS:
        raise SystemExit(f"Unknown model {args.model}. Choose from: {', '.join(sorted(MODELS))}")
    secrets = load_env(args.env_file)
    if not args.dry_run and not args.env_file.is_file():
        raise SystemExit(f"Missing {args.env_file}. Copy the tau2 bench .env.example and fill in the keys.")
    config = arm_config(model=args.model, arm=args.arm, secrets=secrets, seed=args.seed)
    if args.arm == "causal":
        config["run_id"] = f"tau2-airline-{args.model}-causal-modcheck-{args.variant}-s{args.seed}"
    config["save_to"] = f"{args.model}-{args.arm}-{args.variant}-s{args.seed}"
    if not args.dry_run and not config["agent_api_key"]:
        raise SystemExit(f"Set {config['agent_key_name']} in {args.env_file}")
    if not args.dry_run:
        user_err = validate_user_credentials(
            {
                "user_llm": config["user_llm"],
                "user_provider": config["user_provider"],
                "user_api_key": config["user_api_key"],
            },
            secrets,
        )
        if user_err:
            raise SystemExit(user_err)

    shown = redact(config)
    shown["task_ids"] = names
    shown["variant"] = args.variant
    shown["data_dir"] = str(data_dir)
    shown["num_trials"] = args.num_trials
    shown["max_steps"] = args.max_steps
    shown["seed"] = args.seed
    shown["task_split"] = AIRLINE_TASK_SPLIT
    shown["domain"] = "airline"
    shown["agent"] = AGENT_NAME
    if config["arm"] == "causal":
        shown["headers_per_trial"] = causal_headers(config["run_id"], "<task_id>", trial_id="<trial>")
    print(json.dumps(shown, indent=2), flush=True)
    if args.dry_run:
        return 0

    # Bind airline paths to this variant before apply_process_env rewrites the env var.
    os.environ["TAU2_DATA_DIR"] = str(data_dir)
    import tau2.domains.airline.utils  # noqa: F401

    from cr_tau2.run import apply_process_env, install_fresh_trial_sessions, install_message_cleaner, register_agent, silence_cost_lookup, write_config

    apply_process_env(config, secrets)
    os.environ["TAU2_DATA_DIR"] = str(data_dir)

    job_dir = args.jobs_root / args.variant / args.model / args.arm
    write_config(job_dir / "config.json", shown)
    register_agent()
    install_fresh_trial_sessions()
    install_message_cleaner()
    silence_cost_lookup(config["agent_llm"], config["user_llm"])

    from tau2.data_model.simulation import TextRunConfig
    from tau2.runner import run_domain

    run = TextRunConfig(
        domain="airline",
        agent=AGENT_NAME,
        llm_agent=config["agent_llm"],
        llm_args_agent=config["agent_llm_args"],
        user="user_simulator",
        llm_user=config["user_llm"],
        llm_args_user=config["user_llm_args"],
        task_ids=names,
        num_trials=args.num_trials,
        max_steps=args.max_steps,
        max_concurrency=args.max_concurrency,
        seed=args.seed,
        save_to=config["save_to"],
        auto_resume=True,
        task_split_name="base",
    )
    try:
        run_domain(run)
    finally:
        src = data_dir / "simulations" / config["save_to"] / "results.json"
        if src.is_file():
            job_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, job_dir / "results.json")
            write_events(job_dir / "results.json", job_dir / "events.jsonl")
            print(f"copied results to {job_dir / 'results.json'}", flush=True)
        else:
            print(f"no results at {src}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
