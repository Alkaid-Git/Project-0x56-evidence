#!/usr/bin/env python3
"""gate.py — the review gate for the whack-a-mole answers (the 药监检).

Before anything from this loop is claimed as a result, check it:

    python3 tools/gate.py

It reads the durable artifacts and prints a verdict:
  - runs.jsonl: the last recorded boot
  - the device log's last boot: refusals, and whether the GSP phase reached Running
  - answers.tsv: how many answers were used

Exit code 0 = the claim is supported by the artifacts, 1 = not.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import whack  # noqa: E402


def main() -> int:
    s = whack.scan()
    runs = []
    if whack.RUNS.exists():
        runs = [json.loads(l) for l in whack.RUNS.read_text().splitlines() if l.strip()]
    last = runs[-1] if runs else None
    lines = whack.last_boot()
    booted = any('ProtectedRegionUp -> Booted' in l for l in lines)
    running = any('Booted -> Running' in l for l in lines)
    answers = whack.read_answers()
    ok = (s['total_refusals'] == 0) and running and last is not None
    print('refusals: %d  (last: %s)' % (s['total_refusals'], s['last_refusal']))
    print('phases: %s' % s['phases'])
    print('booted: %s  running: %s' % (booted, running))
    print('answers: %d' % len(answers))
    if last:
        print('last run: %s  refusals %s  last %s' % (last.get('ts'), last.get('total_refusals'), last.get('last_refusal')))
    print('VERDICT:', 'SUPPORTED' if ok else 'NOT-SUPPORTED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
