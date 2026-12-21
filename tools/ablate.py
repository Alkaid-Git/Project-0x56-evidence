#!/usr/bin/env python3
"""ablate.py — echo -> zero-fill ablation for the 53 answers.

For each line in answers.tsv: set that control's reply to a zero-filled hex of its params
size (from the RMCTL log), boot once, record (refusals, last_refusal, running, halted),
then restore echo.  If the outcome differs from the baseline (0 refusals, running, halted)
that reply's CONTENT matters -> CHANGED.
"""
import json
import re
import time
import whack

OUT = whack.STATE / 'ablate.jsonl'
BASE = whack.STATE / 'answers.tsv.baseline-echo'


def sizes_from_log():
    sizes = {}
    for l in whack.last_boot():
        m = re.search(r'RMCTL cmd=(0x[0-9a-f]+) size=(\d+)', l)
        if m:
            sizes.setdefault(m.group(1), []).append(int(m.group(2)))
    return {k: max(set(v), key=v.count) for k, v in sizes.items()}


def running_reached():
    return any('Booted -> Running' in l for l in whack.last_boot())


def main():
    lines = whack.read_answers()
    if not BASE.exists():
        BASE.write_text('\n'.join(lines) + '\n')
    sizes = sizes_from_log()
    done = set()
    if OUT.exists():
        for l in OUT.read_text().splitlines():
            try: done.add(json.loads(l)['cmd'])
            except Exception: pass
    print('total', len(lines), 'done', len(done), 'sizes', len(sizes), flush=True)
    for line in lines:
        cmd = line.split()[0]
        if cmd in done:
            continue
        sz = sizes.get(cmd)
        if not sz:
            print('NO SIZE for', cmd, flush=True); continue
        variant = [('%s %x hex %s' % (cmd, sz, '00' * sz)) if x.split()[0] == cmd else x for x in lines]
        whack.write_answers(variant)
        t0 = time.time()
        try:
            r = whack.boot()
            run = running_reached()
            rec = {'cmd': cmd, 'size': sz, 'refusals': r['total_refusals'], 'last': r['last_refusal'],
                   'running': run, 'halted': r['halted'], 'secs': round(time.time() - t0)}
            if rec['refusals'] or not run:
                rec['CHANGED'] = True
            with OUT.open('a') as f:
                f.write(json.dumps(rec) + '\n')
            print(('CHANGED ' if rec.get('CHANGED') else 'same    ') + cmd + ' ' + json.dumps(rec), flush=True)
        finally:
            whack.write_answers(lines)


if __name__ == '__main__':
    main()
