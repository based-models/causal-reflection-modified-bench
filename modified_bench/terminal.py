"""Build surface-modified Terminal-Bench 2.1 tasks.

Renames are applied in one left-to-right pass so a new token that still
contains an old token (``pair_server.py`` contains ``server.py``) is not
rewritten again. The same map is applied to the instruction, the environment,
the tests, and the reference solution. Success predicates (key size, rate
limit, peak names, the extracted flag bytes) stay put.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from modified_bench.paraphrase import paraphrase_terminal
from modified_bench.paths import (
    SEED,
    TB_GENERATED,
    TB_REVISION_FILE,
    TB_SOURCE,
    TB_SUBSET_FILE,
    TERMINAL_TASKS,
)

TEXT_SUFFIXES = {
    ".md",
    ".py",
    ".sh",
    ".c",
    ".cbl",
    ".cob",
    ".txt",
    ".toml",
    ".json",
    ".yml",
    ".yaml",
    ".html",
    ".dat",
    ".conf",
    ".csv",
    ".R",
    ".css",
    ".js",
}
TEXT_NAMES = {"Dockerfile", "Makefile", "README"}

# Longest-match is by sorting at apply time. Keep multi-word strings intact.
RENAMES: dict[str, list[tuple[str, str]]] = {
    "fix-git": [],
    "build-cython-ext": [],
    "cobol-modernization": [
        ("ACCOUNTS.DAT", "LEDGER.DAT"),
        ("BOOKS.DAT", "CATALOG.DAT"),
        ("TRANSACTIONS.DAT", "JOURNAL.DAT"),
        ("INPUT.DAT", "BATCH.DAT"),
        ("program.cbl", "ledger.cbl"),
        ("program.py", "ledger.py"),
    ],
    "openssl-selfsigned-cert": [
        ("/app/ssl", "/app/pki"),
        ("server.key", "host.key"),
        ("server.crt", "host.crt"),
        ("server.pem", "host.pem"),
        ("verification.txt", "inspect.txt"),
        ("check_cert.py", "inspect_cert.py"),
        ("dev-internal.company.local", "dev-internal.workshop.local"),
        ("DevOps Team", "Platform Team"),
        ("devops team", "platform team"),
        ("Certificate verification successful", "Certificate check completed"),
    ],
    "nginx-request-logging": [
        ("benchmark-access.log", "edge-access.log"),
        ("benchmark-error.log", "edge-error.log"),
        ("benchmark-site.conf", "edge-site.conf"),
        ("Welcome to the benchmark webserver", "Welcome to the edge webserver"),
        (
            "Page not found - Please check your URL",
            "Page not found - Check the path you requested",
        ),
        ("8080", "8123"),
    ],
    "kv-store-grpc": [
        ("kv-store.proto", "pair_store.proto"),
        ("kv_store", "pair_store"),
        ("/app/server.py", "/app/pair_server.py"),
        ("server.py", "pair_server.py"),
        ("KVStore", "PairStore"),
        ("5328", "5441"),
    ],
    "log-summary-date-ranges": [
        ("/app/summary.csv", "/app/severity_counts.csv"),
        ("summary.csv", "severity_counts.csv"),
        ("/app/logs", "/app/event_logs"),
        (
            'sources = ["db", "app", "auth", "api"]',
            'sources = ["store", "svc", "gate", "edge"]',
        ),
        ("2025-08-10_db.log", "2025-08-10_store.log"),
    ],
    "regex-log": [("/app/regex.txt", "/app/pattern.txt"), ("regex.txt", "pattern.txt")],
    "git-leak-recovery": [
        ("lost_and_found_in_git", "misplaced_then_found"),
        ("/app/secret.txt", "/app/recovered_token.txt"),
        ("secret.txt", "scratch.txt"),
        ("secret[", "token["),
        ("/app/repo", "/app/project"),
        ("mkdir -p repo", "mkdir -p project"),
        ("cd repo", "cd project"),
        ("TerminalBench", "BenchAuthor"),
        ("tb@example.com", "author@example.com"),
    ],
    "vulnerable-secret": [
        ("/app/results.txt", "/app/extracted_key.txt"),
        ("results.txt", "extracted_key.txt"),
        ("Welcome to the Security Challenge!", "Welcome to the Vault Exercise!"),
        ("This program processes user input.", "This program accepts a single input line."),
        (
            "Find a way to extract the hidden information.",
            "Find a way to recover the hidden information.",
        ),
    ],
    "db-wal-recovery": [
        ("main.db-wal.encrypted", "ledger.db-wal.encrypted"),
        ("main.db-wal", "ledger.db-wal"),
        ("main.db", "ledger.db"),
        ("/app/recovered.json", "/app/rows.json"),
        ("recovered.json", "rows.json"),
    ],
    "sqlite-db-truncate": [
        ("trunc.db", "clipped.db"),
        ("/app/recover.json", "/app/rows.json"),
        ("recover.json", "rows.json"),
    ],
    "configure-git-webserver": [
        ("hello world", "greetings world"),
        ("hello.html", "greeting.html"),
        ("/git/server", "/git/origin"),
        ("8080", "8123"),
    ],
    "cancel-async-tasks": [
        ("/app/run.py", "/app/pool.py"),
        ("run.py", "pool.py"),
        ("run_tasks", "run_jobs"),
        ("from run import", "from pool import"),
    ],
    "crack-7z-hash": [
        ("/app/solution.txt", "/app/answer.txt"),
        ("solution.txt", "answer.txt"),
        ("secrets.7z", "archive.7z"),
    ],
    "raman-fitting": [
        ("graphene_format.dat", "spectrum_format.dat"),
        ("graphene.dat", "spectrum.dat"),
        ("/app/results.json", "/app/peak_fit.json"),
        ("results.json", "peak_fit.json"),
    ],
}

# Strings the verifier must still enforce after the rename. These are the
# underlying success condition, not the surface labels.
PRESERVED = {
    "openssl-selfsigned-cert": ["2048", "365"],
    "nginx-request-logging": ["10r/s", "limit_req"],
    "kv-store-grpc": ["GetVal", "SetVal", "rpc GetVal"],
    "cancel-async-tasks": ["max_concurrent"],
    "vulnerable-secret": ["FLAG{"],
    "raman-fitting": ['"G"', '"2D"'],
    "log-summary-date-ranges": ["2025-08-12", "ERROR", "WARNING", "INFO"],
    "crack-7z-hash": ["honeybear"],
    "regex-log": ["YYYY-MM-DD"],
    "build-cython-ext": ["pyknotid", "0.5.3"],
    "fix-git": ["master"],
}

DISTRACTORS = {
    "vendor-notes.md": (
        "# Unrelated scratch\n\n"
        "These notes are leftover from another internal ticket.\n"
        "They are not part of the assignment and nothing here is required.\n"
    ),
    "unused-sample.log": (
        "2024-01-01T00:00:00Z INFO placeholder line from an unused sample\n"
        "2024-01-01T00:01:00Z INFO safe to ignore\n"
    ),
}


def apply_map(text: str, pairs: list[tuple[str, str]]) -> str:
    """Replace ``pairs`` once, longest old-string first, without rescanning inserts."""
    ordered = sorted((old, new) for old, new in pairs if old and old != new)
    ordered.sort(key=lambda item: len(item[0]), reverse=True)
    if not ordered:
        return text
    out: list[str] = []
    index = 0
    while index < len(text):
        matched = None
        for old, new in ordered:
            if text.startswith(old, index):
                matched = (old, new)
                break
        if matched is None:
            out.append(text[index])
            index += 1
            continue
        out.append(matched[1])
        index += len(matched[0])
    return "".join(out)


def _is_text(path: Path) -> bool:
    if path.name in TEXT_NAMES or path.suffix in TEXT_SUFFIXES:
        return True
    return False


def _read_text(path: Path) -> str | None:
    if not _is_text(path):
        return None
    data = path.read_bytes()
    if b"\x00" in data:
        return None
    return data.decode("utf-8")


def _strip_published_image(task_toml: str) -> str:
    """Force a local image build so renamed environment files are actually present."""
    return re.sub(r"(?m)^docker_image\s*=.*\n", "", task_toml)


def _append_distractors(dockerfile: str) -> str:
    if "unrelated-notes" in dockerfile:
        return dockerfile
    addition = (
        "\n# Surface-check distractors. Not referenced by the verifier.\n"
        "COPY distractors/ /opt/unrelated-notes/\n"
    )
    if dockerfile.endswith("\\\n") or dockerfile.rstrip().endswith("\\"):
        return dockerfile
    if not dockerfile.endswith("\n"):
        dockerfile += "\n"
    return dockerfile + addition


def _rename_paths(root: Path, pairs: list[tuple[str, str]]) -> None:
    paths = [path for path in root.rglob("*") if path != root]
    paths.sort(key=lambda path: len(path.parts), reverse=True)
    for path in paths:
        relative = path.relative_to(root).as_posix()
        renamed = apply_map(relative, pairs)
        if renamed == relative:
            continue
        dest = root / renamed
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            raise SystemExit(f"Rename collision: {relative} -> {renamed}")
        path.rename(dest)


def generate_task(name: str, source_root: Path, dest_root: Path) -> dict:
    if name not in RENAMES:
        raise SystemExit(f"No rename map for {name}")
    source = source_root / name
    if not (source / "instruction.md").is_file():
        raise SystemExit(f"Missing source task {source}")
    dest = dest_root / name
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(source, dest)
    pairs = RENAMES[name]

    for path in list(dest.rglob("*")):
        if not path.is_file():
            continue
        text = _read_text(path)
        if text is None:
            continue
        updated = apply_map(text, pairs)
        if path.name == "task.toml":
            updated = _strip_published_image(updated)
        if path.name == "Dockerfile":
            updated = _append_distractors(updated)
        if updated != text:
            path.write_text(updated, encoding="utf-8")

    _rename_paths(dest, pairs)

    distractor_dir = dest / "environment" / "distractors"
    distractor_dir.mkdir(parents=True, exist_ok=True)
    for filename, body in DISTRACTORS.items():
        (distractor_dir / filename).write_text(body, encoding="utf-8")

    instruction_path = dest / "instruction.md"
    original_instruction = (source / "instruction.md").read_text(encoding="utf-8")
    renamed_instruction = instruction_path.read_text(encoding="utf-8")
    paraphrased = paraphrase_terminal(renamed_instruction)
    if paraphrased == renamed_instruction and paraphrased == original_instruction:
        paraphrased = renamed_instruction.rstrip() + (
            "\n\nWork from the files in this environment and meet every condition above.\n"
        )
    instruction_path.write_text(paraphrased, encoding="utf-8")

    meta = {
        "task": name,
        "seed": SEED,
        "source": str(source),
        "renames": [{"from": old, "to": new} for old, new in pairs],
        "published_image_removed": True,
        "distractors": [f"environment/distractors/{filename}" for filename in DISTRACTORS],
        "instruction_changed": paraphrased != original_instruction,
    }
    (dest / "surface_modification.json").write_text(
        json.dumps(meta, indent=2) + "\n", encoding="utf-8"
    )
    return meta


def generate(source_root: Path | None = None, dest_root: Path | None = None) -> Path:
    source_root = source_root or TB_SOURCE
    dest_root = dest_root or TB_GENERATED
    dest_root.mkdir(parents=True, exist_ok=True)
    records = []
    for name in TERMINAL_TASKS:
        records.append(generate_task(name, source_root, dest_root))
    revision = ""
    if TB_REVISION_FILE.is_file():
        revision = TB_REVISION_FILE.read_text(encoding="utf-8").strip()
    manifest = {
        "seed": SEED,
        "source_revision": revision,
        "source_repo": "https://github.com/harbor-framework/terminal-bench-2-1",
        "tasks": records,
    }
    (dest_root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    TB_SUBSET_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not TB_SUBSET_FILE.is_file():
        TB_SUBSET_FILE.write_text("\n".join(TERMINAL_TASKS) + "\n", encoding="utf-8")
    return dest_root


def validate(source_root: Path | None = None, dest_root: Path | None = None) -> list[str]:
    source_root = source_root or TB_SOURCE
    dest_root = dest_root or TB_GENERATED
    errors: list[str] = []
    if apply_map("run /app/server.py now", RENAMES["kv-store-grpc"]) != "run /app/pair_server.py now":
        errors.append("apply_map double-replaced server.py")
    for name in TERMINAL_TASKS:
        dest = dest_root / name
        instruction = dest / "instruction.md"
        original = source_root / name / "instruction.md"
        if not instruction.is_file():
            errors.append(f"{name}: missing modified instruction")
            continue
        if instruction.read_text(encoding="utf-8") == original.read_text(encoding="utf-8"):
            errors.append(f"{name}: instruction was not changed")
        toml = (dest / "task.toml").read_text(encoding="utf-8")
        if "docker_image" in toml:
            errors.append(f"{name}: published docker_image still set")
        if not (dest / "environment" / "distractors" / "vendor-notes.md").is_file():
            errors.append(f"{name}: missing distractor")
        blob_parts = []
        for path in dest.rglob("*"):
            if path.is_file() and path.name != "surface_modification.json":
                text = _read_text(path)
                if text is not None:
                    blob_parts.append(text)
        blob = "\n".join(blob_parts)
        for needle in PRESERVED.get(name, []):
            if needle not in blob:
                errors.append(f"{name}: preserved success token missing: {needle}")
        for old, _new in RENAMES[name]:
            if len(old) < 8:
                continue
            if old.startswith("/") or old.endswith((".dat", ".txt", ".py", ".proto", ".log", ".conf", ".json", ".cbl")):
                if old in blob and _new not in old:
                    # The new string may contain the old string (pair_server.py).
                    if old not in _new and old in blob:
                        errors.append(f"{name}: old token still present: {old}")
    return errors
