#!/usr/bin/env python3
"""whack.py — auto-driver for the 0x56 whack-a-mole (kayfabe AD106 x Windows).

The loop this automates:

  boot the VM with the experiment flags -> scan the kayfabe device log ->
  take the last GSP REFUSED control -> add a candidate answer (a line in the
  KF3_AD106_ANSWERS table read by the patched policy) -> reboot -> measure.

Subcommands:
  scan               print the last boot's state (phases, refusal count, last refused control)
  run                boot once with the current answers file, append the result to runs.jsonl
  auto -n N          try candidate answers for the last refusal (echo, then zero-fill), up to N boots
  report             print runs.jsonl as a markdown table
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

KVM_DIR = Path(os.environ.get('KF_KVM_DIR', '/opt/kf/ops/obj/kvm/app'))
RUN_DIR = KVM_DIR.resolve().parent / 'run'
VM = os.environ.get('KF_VM', 'win11-kf')
LOG = RUN_DIR / (VM + '.log')
STATE = Path(os.environ.get('KF_WHACK_DIR', '/opt/kf/ops/obj/kvm/_whack'))
ANSWERS = STATE / 'answers.tsv'
RUNS = STATE / 'runs.jsonl'
DOCS = Path(os.environ.get('KF_DOCS', '/opt/kf/ops/obj/research/kayfabe/docs/design/V3_CONSTANT_INVENTORY_20261011.md'))
FLAGS = {
    'KF3_GFX_POOL_PROBE': '1',
    'KF3_DISPLAY_CTRL_PROBE': '1',
    'KF3_SW_RUNLIST_PROBE': '1',
    'KF3_SW_RUNLIST_HOST_OWNED': '1',
}

RE_REFUSED = re.compile(r'GSP REFUSED fn\d+/(0x[0-9a-f]+)=0x[0-9a-f]+')
RE_OTHER = re.compile(r'GSP REFUSED fn(\d+)=0x[0-9a-f]+')
RE_PHASE = re.compile(r'phase=([A-Za-z]+)')


def last_boot():
    lines = LOG.read_text(errors='ignore').splitlines()
    start = 0
    for i, l in enumerate(lines):
        if 'guest driver ' in l:
            start = i
    return lines[start:]


def scan() -> dict:
    lines = last_boot()
    refused, other, phases = [], [], {}
    for l in lines:
        m = RE_REFUSED.search(l)
        if m:
            refused.append(m.group(1)); continue
        m = RE_OTHER.search(l)
        if m:
            other.append('fn' + m.group(1)); continue
        m = RE_PHASE.search(l)
        if m:
            phases[m.group(1)] = phases.get(m.group(1), 0) + 1
    return {
        'guest_driver': lines[0].strip()[:160] if lines else None,
        'refusals': refused,
        'other_refusals': other,
        'total_refusals': len(refused),
        'last_refusal': refused[-1] if refused else None,
        'phases': phases,
        'halted': 'Halted' in phases,
        'unloading': any('UnloadingGuestDriver' in l for l in lines),
    }


def doc_size(cmd: str):
    '''Look the params size up in kayfabe's constant inventory table (e.g. "24 B").'''
    key = 'ctl-' + cmd[2:].lower()
    try:
        for l in DOCS.read_text(errors='ignore').splitlines():
            if key in l:
                m = re.search(r'(\d+) B(?:;| |$)', l)
                if m:
                    return int(m.group(1))
    except OSError:
        pass
    return None


def vmctl(*args, env=None):
    return subprocess.run([sys.executable, str(KVM_DIR / 'vmctl.py'), *args],
                          capture_output=True, text=True, env=env, timeout=180)


def _boot_once(timeout=120) -> dict:
    env = os.environ.copy()
    env.update(FLAGS)
    if ANSWERS.exists():
        env['KF3_AD106_ANSWERS'] = str(ANSWERS)
    vmctl('stop', VM)
    for n in (VM + '.qmp', VM + '.pid'):
        try: (RUN_DIR / n).unlink()
        except FileNotFoundError: pass
    before = LOG.stat().st_size if LOG.exists() else 0
    vmctl('start', VM, env=env)
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(3)
        new = LOG.read_text(errors='ignore')[before:] if LOG.exists() else ''
        if 'guest driver ' in new and 'phase=Halted' in new:
            break
    return scan()


def boot(timeout=120) -> dict:
    # A Cold-only phase means the VM landed on the Windows recovery screen (the previous
    # vmctl stop was a hard power-off) - retry the same boot once.
    s = _boot_once(timeout)
    if not s['halted'] and s['phases'].get('Cold') and not s['phases'].get('ProtectedRegionUp'):
        print('recovery screen (Cold only) - retry', file=sys.stderr)
        s = _boot_once(timeout)
    return s


def read_answers():
    if not ANSWERS.exists(): return []
    return [l.rstrip('\n') for l in ANSWERS.read_text().splitlines() if l.strip() and not l.startswith('#')]


def write_answers(lines):
    STATE.mkdir(parents=True, exist_ok=True)
    ANSWERS.write_text('\n'.join(lines) + ('\n' if lines else ''))


def record(note: str, result: dict):
    STATE.mkdir(parents=True, exist_ok=True)
    rec = {'ts': time.strftime('%Y-%m-%d %H:%M:%S'), 'note': note, 'answers': read_answers(), **result}
    with RUNS.open('a') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')


def cmd_scan(_a):
    s = scan()
    print(json.dumps(s, ensure_ascii=False, indent=1) if _a.json else (
        'driver: %s\nphases: %s\nrefusals: %d (last: %s)' % (
            s['guest_driver'], s['phases'], s['total_refusals'], s['last_refusal'])))


def cmd_run(a):
    if a.answer:
        lines = read_answers()
        for x in a.answer:
            if x not in lines: lines.append(x)
        write_answers(lines)
    s = boot()
    record(a.note or 'run', s)
    print('refusals: %d  last: %s  halted: %s' % (s['total_refusals'], s['last_refusal'], s['halted']))


def cmd_auto(a):
    for i in range(a.n):
        s = scan()
        if not s['halted']:
            print('not halted — stop'); return
        cmd = s['last_refusal']
        if not cmd:
            print('no refusal left — stop'); return
        size = doc_size(cmd)
        tried = read_answers()
        if any(x.split()[0].lower() == cmd for x in tried):
            print('%s already in answers.tsv — stop (add the next candidate by hand)' % cmd); return
        candidates = ['%s 0 echo' % cmd]
        if size: candidates.append('%s %d hex %s' % (cmd, size, '00' * size))
        ok = False
        for cand in candidates:
            write_answers(read_answers() + [cand])
            r = boot()
            record('auto: try ' + cand, r)
            same = (r['last_refusal'] == cmd and r['total_refusals'] == s['total_refusals'])
            print('try [%s] -> refusals %d (was %d), last %s' % (cand, r['total_refusals'], s['total_refusals'], r['last_refusal']))
            if not same:
                ok = True; break
            write_answers(read_answers()[:-1])  # that answer did nothing: drop it
        if not ok:
            print('no candidate worked for %s — needs a real answer' % cmd); return


def cmd_report(_a):
    if not RUNS.exists(): print('no runs'); return
    print('| time | refusals | last refused | note |')
    print('|---|---|---|---|')
    for l in RUNS.read_text().splitlines():
        r = json.loads(l)
        print('| %s | %s | %s | %s |' % (r.get('ts'), r.get('total_refusals'), r.get('last_refusal'), r.get('note')))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('scan'); p.add_argument('--json', action='store_true'); p.set_defaults(fn=cmd_scan)
    p = sub.add_parser('run'); p.add_argument('--answer', action='append'); p.add_argument('--note'); p.set_defaults(fn=cmd_run)
    p = sub.add_parser('auto'); p.add_argument('-n', type=int, default=4); p.set_defaults(fn=cmd_auto)
    p = sub.add_parser('report'); p.set_defaults(fn=cmd_report)
    a = ap.parse_args(); a.fn(a)


if __name__ == '__main__':
    main()
