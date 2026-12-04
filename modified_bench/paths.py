"""Paths and the locked subset for the surface-form check."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent

TB_REPO = WORKSPACE / "causal-reflection-terminal-bench"
TAU_REPO = WORKSPACE / "causal-reflection-tau2-bench"
TAU_DATA_ORIGINAL = WORKSPACE / "tau2-bench" / "data"

TB_SOURCE = ROOT / "source" / "terminal-bench-2-1" / "tasks"
TB_REVISION_FILE = ROOT / "source" / "terminal-bench-2-1" / "REVISION"

GENERATED = ROOT / "generated"
TB_GENERATED = GENERATED / "terminal"
AIRLINE_DATA = GENERATED / "airline" / "data"
AIRLINE_DOMAIN = AIRLINE_DATA / "tau2" / "domains" / "airline"

SUBSET_DIR = ROOT / "subset"
TB_SUBSET_FILE = SUBSET_DIR / "terminal_tasks.txt"
AIRLINE_SUBSET_FILE = SUBSET_DIR / "airline_tasks.txt"

JOBS = ROOT / "jobs"
RESULTS = ROOT / "results"

# Locked so a regeneration rewrites the same ids, names, and date shift.
SEED = 21
AIRLINE_DATE_SHIFT_DAYS = 1
AIRLINE_EVAL_SEED = 421

TERMINAL_TASKS = [
    "fix-git",
    "cobol-modernization",
    "openssl-selfsigned-cert",
    "nginx-request-logging",
    "kv-store-grpc",
    "log-summary-date-ranges",
    "regex-log",
    "git-leak-recovery",
    "vulnerable-secret",
    "db-wal-recovery",
    "sqlite-db-truncate",
    "configure-git-webserver",
    "cancel-async-tasks",
    "crack-7z-hash",
    "raman-fitting",
    "build-cython-ext",
]

# Diverse tool sequences from the airline base split. Ids stay stable.
AIRLINE_TASKS = [
    "0",
    "1",
    "3",
    "5",
    "8",
    "9",
    "11",
    "12",
    "13",
    "14",
    "17",
    "19",
    "23",
    "40",
]
