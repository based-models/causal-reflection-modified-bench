#!/usr/bin/env python3
"""Run Base or Causal Reflection on the original or modified Terminal-Bench subset.

Original tasks use Harbor's published dataset, the same way
``causal-reflection-terminal-bench/scripts/run_arm.py`` does.
Modified tasks are a local Harbor path so the renamed instruction, environment,
and tests are the ones that run. This script does not start a run unless you
execute it.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
TB_REPO = WORKSPACE / "causal-reflection-terminal-bench"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(TB_REPO))
sys.path.insert(0, str(TB_REPO / "scripts"))

from modified_bench.paths import JOBS, TB_GENERATED, TB_SUBSET_FILE, TERMINAL_TASKS  # noqa: E402
from modified_bench.report import reflection_counts  # noqa: E402

from benchmarks import causal_run_id, get_suite  # noqa: E402
from run_arm import (  # noqa: E402
    archive_job_dir,
    arm_api_key_name,
    causal_agent_kwargs,
    extra_llm_agent_kwargs,
    find_harbor,
    harbor_process_env,
    harbor_retry_flags,
    harbor_task_name,
    load_env,
    read_tasks,
    redact,
    task_scored,
    uses_native_anthropic,
)


def run_task(
    *,
    harbor_bin: str,
    variant: str,
    task: str,
    model_slug: str,
    arm: str,
    job_dir: Path,
    base_url: str,
    model: str,
    api_key: str,
    run_id: str | None,
    timeout_mult: float,
    dry_run: bool,
    secrets: dict[str, str],
    extra_agent_kwargs: list[str],
    agent_name: str,
    dataset: str,
) -> int:
    import subprocess

    job_dir.mkdir(parents=True, exist_ok=True)
    command = [harbor_bin, "run"]
    if variant == "modified":
        task_dir = TB_GENERATED / task
        if not (task_dir / "task.toml").is_file():
            raise SystemExit(f"Missing modified task {task_dir}. Run scripts/generate.py first.")
        command.extend(["-p", str(task_dir)])
    else:
        command.extend(["-d", dataset, "--include-task-name", harbor_task_name(task)])
    command.extend(
        [
            "--agent",
            agent_name,
            "--model",
            model,
            "-k",
            "1",
            "-n",
            "1",
            "--agent-timeout-multiplier",
            str(timeout_mult),
            "-o",
            str(job_dir),
            "-y",
        ]
    )
    if not uses_native_anthropic(model):
        command.extend(["--ak", f"api_base={base_url}"])
    command.extend(harbor_retry_flags(secrets))
    if run_id:
        for ak in causal_agent_kwargs(task=task, run_id=run_id):
            command.extend(["--ak", ak])
    for ak in extra_agent_kwargs:
        command.extend(["--ak", ak])
    if uses_native_anthropic(model):
        command.extend(["--ae", f"ANTHROPIC_API_KEY={api_key}"])
    else:
        command.extend(
            [
                "--ae",
                f"OPENAI_API_KEY={api_key}",
                "--ae",
                f"OPENAI_BASE_URL={base_url}",
                "--ae",
                f"OPENAI_API_BASE={base_url}",
            ]
        )
    print(redact(command, api_key), flush=True)
    if dry_run:
        return 0
    completed = subprocess.run(
        command,
        check=False,
        env=harbor_process_env(
            api_key=api_key,
            base_url=base_url,
            model=model,
            pythonpath_root=TB_REPO if ":" in agent_name else None,
        ),
    )
    if completed.returncode != 0:
        print(f"{model_slug} {arm} {variant} {task}: harbor exited {completed.returncode}", file=sys.stderr)
        return completed.returncode
    if not task_scored(job_dir):
        print(f"{model_slug} {arm} {variant} {task}: harbor finished without a scored trial", file=sys.stderr)
        return 1
    _write_event(job_dir, task=task, arm=arm, variant=variant, model=model_slug)
    return 0


def _write_event(job_dir: Path, **fields) -> None:
    reward = None
    reflect = {"exposed": False, "reflection_key_hits": 0, "reflection_marker_hits": 0}
    result_path = None
    candidates = sorted(job_dir.glob("**/result.json"), key=lambda path: path.stat().st_mtime)
    for path in reversed(candidates):
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        verifier = (result.get("verifier_result") or {}) if isinstance(result, dict) else {}
        rewards = verifier.get("rewards") if isinstance(verifier, dict) else None
        if isinstance(rewards, dict) and "reward" in rewards:
            reward = rewards["reward"]
            reflect = reflection_counts(result)
            result_path = str(path)
            break
    event = {"reward": reward, "result": result_path, **fields, **reflect}
    log = job_dir.parent / "events.jsonl"
    with log.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run one Terminal-Bench surface-check arm.")
    parser.add_argument("--variant", required=True, choices=["original", "modified"])
    parser.add_argument("--arm", required=True, choices=["baseline", "causal"])
    parser.add_argument("--model", default="glm")
    parser.add_argument("--tasks", type=Path, default=TB_SUBSET_FILE)
    parser.add_argument("--task", help="Run one task id from the subset.")
    parser.add_argument("--env-file", type=Path, default=TB_REPO / ".env")
    parser.add_argument("--jobs-root", type=Path, default=JOBS / "terminal")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--run-id", help="Causal X-Run-Id. Defaults to a modcheck id so it does not reuse a campaign graph.")
    args = parser.parse_args()

    names = read_tasks(args.tasks) if args.tasks.is_file() else list(TERMINAL_TASKS)
    if args.task:
        if args.task not in names:
            raise SystemExit(f"{args.task} is not in {args.tasks}")
        names = [args.task]
    if args.variant == "modified":
        missing = [name for name in names if not (TB_GENERATED / name / "task.toml").is_file()]
        if missing:
            raise SystemExit(
                "Modified tasks are missing (" + ", ".join(missing) + "). Run: python3 scripts/generate.py"
            )

    secrets = load_env(args.env_file)
    if not args.dry_run and not args.env_file.is_file():
        raise SystemExit(f"Missing {args.env_file}. Copy the terminal-bench .env.example and fill in the keys.")
    settings_path = TB_REPO / "configs" / args.model / f"{args.arm}.env.example"
    settings = load_env(settings_path)
    if not settings:
        raise SystemExit(f"Missing arm config: {settings_path}")

    suite = get_suite("tb21")
    run_id = None
    if args.arm == "causal":
        merged = {**settings, **secrets}
        merged["CRA_RUN_ID"] = (args.run_id or f"tb21-modcheck-{args.variant}-{args.model}-causal").strip()
        run_id = causal_run_id(suite, args.model, merged)
        print(f"causal run_id={run_id}", flush=True)

    key_name = arm_api_key_name(settings, args.arm)
    api_key = secrets.get(key_name, "")
    if not args.dry_run and not api_key:
        raise SystemExit(f"Set {key_name} in {args.env_file}")
    dataset = secrets.get("CRA_HARBOR_DATASET") or suite.harbor_dataset
    timeout_mult = 1.0
    raw_timeout = secrets.get("CRA_AGENT_TIMEOUT_MULTIPLIER")
    if raw_timeout:
        timeout_mult = max(0.1, float(raw_timeout))
    harbor_bin = "harbor" if args.dry_run else find_harbor()
    failures = 0
    for task in names:
        job_dir = args.jobs_root / args.variant / args.model / args.arm / task
        if task_scored(job_dir) and not args.force:
            print(f"skip {args.model} {args.arm} {args.variant} {task}: already scored")
            continue
        if task_scored(job_dir) and args.force and not args.dry_run:
            archive_job_dir(job_dir)
        code = run_task(
            harbor_bin=harbor_bin,
            variant=args.variant,
            task=task,
            model_slug=args.model,
            arm=args.arm,
            job_dir=job_dir,
            base_url=settings["OPENAI_BASE_URL"],
            model=settings["OPENAI_MODEL"],
            api_key=api_key or "missing",
            run_id=run_id,
            timeout_mult=timeout_mult,
            dry_run=args.dry_run,
            secrets=secrets,
            extra_agent_kwargs=extra_llm_agent_kwargs(settings),
            agent_name=(settings.get("HARBOR_AGENT") or "").strip() or "terminus-2",
            dataset=dataset,
        )
        if code != 0:
            failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
