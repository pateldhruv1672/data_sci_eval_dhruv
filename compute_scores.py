#!/usr/bin/env python3
from __future__ import annotations
from pathlib import Path
import argparse, csv, datetime, json

parser = argparse.ArgumentParser()
parser.add_argument('--trials', type=int, default=3)
args = parser.parse_args()

root = Path('.')
logs = root / 'logs'
report = root / 'report'
report.mkdir(exist_ok=True)

def read_reward(task: str, mode: str, trial: int) -> str:
    base = logs / task / 'work' / f'{mode}_trial_{trial}'
    rewards = sorted(base.glob('jobs/**/verifier/reward.txt'))
    if len(rewards) == 1:
        val = rewards[0].read_text(errors='replace').strip()
        return val if val in {'0', '1'} else 'bad'
    if len(rewards) > 1:
        vals = sorted(set(p.read_text(errors='replace').strip() for p in rewards))
        return vals[0] if len(vals) == 1 and vals[0] in {'0', '1'} else 'multi'
    exitf = logs / task / 'command_logs' / f'{mode}_trial_{trial}.exit'
    if exitf.exists() and exitf.read_text(errors='replace').strip() not in {'0', ''}:
        return 'cmdfail'
    return 'missing'

tasks = sorted(p.name for p in (root / 'samples').glob('task-*'))
rows = []
for task in tasks:
    row = {'Task': task, 'Oracle': read_reward(task, 'oracle', 1), 'Nop': read_reward(task, 'nop', 1)}
    gem = []
    for i in range(1, args.trials + 1):
        val = read_reward(task, 'gemini', i)
        row[f'Gemini t{i}'] = val
        gem.append(val)
    row['pass@1'] = '1' if gem and gem[0] == '1' else ('0' if gem and gem[0] == '0' else gem[0] if gem else 'missing')
    if args.trials > 1:
        row[f'pass@{args.trials}'] = '1' if '1' in gem else ('0' if any(v == '0' for v in gem) else 'missing')
    rows.append(row)

def count(col: str, val: str) -> int:
    return sum(1 for r in rows if r.get(col) == val)

pass1 = count('pass@1', '1')
passk_col = f'pass@{args.trials}' if args.trials > 1 else 'pass@1'
passk = count(passk_col, '1')
obs = sum(1 for r in rows for i in range(1, args.trials + 1) if r.get(f'Gemini t{i}') in {'0', '1'})
succ = sum(1 for r in rows for i in range(1, args.trials + 1) if r.get(f'Gemini t{i}') == '1')

ts = datetime.datetime.now(datetime.UTC).isoformat(timespec='seconds').replace('+00:00', 'Z')
md = ['# Eval Score Summary\n', f'Generated: {ts}\n', '## Aggregate\n']
md.append(f'- Tasks: **{len(tasks)}**')
md.append(f'- Gemini trials per task expected: **{args.trials}**')
md.append(f'- Oracle checks passing: **{count("Oracle", "1")} / {len(tasks)}**')
md.append(f'- Nop checks passing: **{count("Nop", "0")} / {len(tasks)}**')
md.append(f'- pass@1: **{pass1} / {len(tasks)} = {pass1 / len(tasks) * 100 if tasks else 0:.1f}%**')
if args.trials > 1:
    md.append(f'- pass@{args.trials}: **{passk} / {len(tasks)} = {passk / len(tasks) * 100 if tasks else 0:.1f}%**')
md.append(f'- Trial-level Gemini success rate: **{succ} / {obs} observed trials = {succ / obs * 100 if obs else 0:.1f}%**\n')

invalid = [r['Task'] for r in rows if not (r['Oracle'] == '1' and r['Nop'] == '0')]
if invalid:
    md.append('## Validity warning\n')
    md.append('These tasks do not currently satisfy oracle=1 and nop=0: ' + ', '.join(invalid) + '\n')

cols = ['Task', 'Oracle', 'Nop'] + [f'Gemini t{i}' for i in range(1, args.trials + 1)] + ['pass@1']
if args.trials > 1:
    cols.append(f'pass@{args.trials}')
md.append('## Per-task results\n')
md.append('| ' + ' | '.join(cols) + ' |')
md.append('|' + '|'.join(['---'] * len(cols)) + '|')
for r in rows:
    md.append('| ' + ' | '.join(str(r.get(c, '')) for c in cols) + ' |')
md.append('\nLegend: `1` = reward pass, `0` = reward fail, `missing` = no reward found, `cmdfail` = command exited nonzero, `multi` = conflicting reward files.\n')

(report / 'eval_scores.md').write_text('\n'.join(md), encoding='utf-8')
with (report / 'eval_scores.csv').open('w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=cols)
    w.writeheader()
    w.writerows(rows)
(report / 'eval_scores.json').write_text(json.dumps({'rows': rows}, indent=2), encoding='utf-8')
print('\n'.join(md))
print('Wrote report/eval_scores.*')
