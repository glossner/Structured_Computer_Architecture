"""Count groups from per-hart retirement timestamps, apart from the RTL counters."""
from collections import Counter
from pathlib import Path
import csv
import re
import sys


def check(ok, why):
    if not ok:
        raise ValueError(why)


def is_conditional(insn):
    # B-type or quadrant 1 C.BEQZ and C.BNEZ.
    return insn & 0x7f == 0x63 or (insn & 3 == 1 and (insn >> 13) & 7 in (6, 7))


def count(path):
    per_hart = [Counter(), Counter()]
    last = -1
    with path.open() as src:
        for line in src:
            time, h, priv, pc, word, rd, value, flags = line.split()
            tick, hart = int(time), int(h)
            check(tick >= last and hart in (0, 1), line)
            last = tick
            if is_conditional(int(word, 16)):
                per_hart[hart][tick] += 1
    return [Counter(h.values()) for h in per_hart]


def capture(path):
    out = []
    for memory in ('direct', 'terrace'):
        for predictor in (0, 1, 2):
            for prefer in (0, 1):
                stem = f'{memory}-g{predictor}-p{prefer}'
                groups = count(path / (stem + '.trace'))
                lines = (path / (stem + '.log')).read_text().splitlines()
                for hart, dist in enumerate(groups):
                    def stats(key):
                        row, = [line for line in lines if line.startswith(f'{key} h={hart} ')]
                        return {k: int(v) for k, v in re.findall(r'(\w+)=(\d+)', row)}
                    g, t = stats('grove'), stats('cairn')
                    check(g['policy'] == predictor and t['prefer'] == prefer, stem)
                    check(g['trained'] == t['edges'] and max(dist) <= 10, stem)
                    counts = {f'n{k}': dist[k] for k in range(1, 11)}
                    out.append(dict(memory=memory, policy=predictor, prefer=prefer, hart=hart,
                                    **counts, branches=g['branches'], wrong=g['wrong'],
                                    **{k: t[k] for k in ('edges', 'multi', 'missEdges',
                                                        'firstWrong', 'selectedWrong', 'changed')}))
    verify(out)
    return out


def verify(rows):
    seen = set()
    for raw in rows:
        row = {k: int(v) if k != 'memory' else v for k, v in raw.items()}
        key = row['memory'], row['policy'], row['prefer'], row['hart']
        check(key not in seen, key)
        seen.add(key)
        bins = [row[f'n{k}'] for k in range(1, 11)]
        check(min(bins) >= 0 and sum(bins) == row['edges'], (key, 'edge count'))
        check(sum(bins[1:]) == row['multi'] > 0, (key, 'multiple'))
        check(sum(k * n for k, n in enumerate(bins, 1)) == row['branches'], (key, 'branches'))
        check(0 <= row['firstWrong'] <= row['missEdges'] <= row['wrong'] <= row['branches'], key)
        later = row['prefer'] and row['policy']
        check(row['selectedWrong'] == row['missEdges' if later else 'firstWrong'], key)
        check(row['firstWrong'] + row['changed'] == row['selectedWrong'], key)
        check(0 <= row['changed'] <= row['multi'] and (not later or row['changed']), key)
    check(seen == {(m, g, w, h) for m in ('direct', 'terrace') for g in range(3)
                   for w in range(2) for h in range(2)}, 'coverage')


if __name__ == '__main__':
    results = capture(Path(sys.argv[1]))
    dest = csv.DictWriter(sys.stdout, fieldnames=results[0], lineterminator='\n')
    dest.writeheader()
    dest.writerows(results)
