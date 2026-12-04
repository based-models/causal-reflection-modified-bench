#!/usr/bin/env python3
"""Generate the modified Terminal-Bench and τ² airline tasks. No model calls."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modified_bench.airline import generate as generate_airline  # noqa: E402
from modified_bench.terminal import generate as generate_terminal  # noqa: E402


def main() -> int:
    terminal = generate_terminal()
    airline = generate_airline()
    print(f"terminal tasks: {terminal}")
    print(f"airline data: {airline}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
