#!/usr/bin/env python3
"""Write the Base vs Causal Reflection comparison table from saved runs."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modified_bench.paths import JOBS, RESULTS  # noqa: E402
from modified_bench.report import write_report  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the modified-bench comparison table.")
    parser.add_argument("--jobs", type=Path, default=JOBS)
    parser.add_argument("--model", default="glm")
    parser.add_argument("--out", type=Path, default=RESULTS)
    args = parser.parse_args()
    path = write_report(jobs=args.jobs, model=args.model, dest=args.out)
    visible = ROOT / "COMPARISON.md"
    if path.resolve() != visible.resolve():
        visible.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    print(path.read_text(encoding="utf-8"))
    print(f"wrote {path}", file=sys.stderr)
    print(f"wrote {visible}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
