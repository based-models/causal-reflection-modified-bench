#!/usr/bin/env python3
"""Check that modified tasks still encode the same solution structure."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modified_bench.airline import validate as validate_airline  # noqa: E402
from modified_bench.terminal import validate as validate_terminal  # noqa: E402


def main() -> int:
    errors = validate_terminal() + validate_airline()
    if errors:
        print(f"{len(errors)} problem(s):", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print("modified tasks preserve tool sequences, prices, policy rules, and verifier predicates")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
