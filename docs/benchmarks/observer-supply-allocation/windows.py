"""Descriptive analysis of progress over five commands. No additional measurements."""
import json
from statistics import median

from study import ARMS, TURNS, RAW, check
from matched import describe


def summarize():
    result = describe()
    check(result, 'matched')
    picked = {(b['turn'], b['index']): b['selected']
              for b in result['blocks'] if b['kind']=='window' and b['selected'] is not None}
    windows = {key:{} for key in picked}
    for item in map(json.loads, (RAW/'matched.jsonl').read_text().splitlines()):
        key = item['turn'], item['block']
        if item['kind']=='window' and picked.get(key)==item['attempt']:
            values = [r['ms'] for r in item['data']['rows']]
            assert len(values)==5 and item['arm'] not in windows[key]
            windows[key][item['arm']] = values
    data = {}
    for t in TURNS:
        group = [row for (turn,_),row in windows.items() if turn==t]
        if not group:
            continue
        totals = {k:[sum(r[k]) for r in group] for k in ARMS}
        steps = {}
        for i in range(5):
            steps[t+i] = dict(median_ms={k:median(r[k][i] for r in group) for k in ARMS},
                              candidate_minus_control_ms=[r['C'][i]-r['A'][i] for r in group])
        for k in ARMS:
            assert median(v for r in group for v in r[k])==result['matched']['window'][t]['builds'][k]['median']
        data[t] = dict(block_total_ms=totals,median_total_ms={k:median(v) for k,v in totals.items()},
                       paired_total_change_ms=[c-a for c,a in zip(totals['C'],totals['A'],strict=True)],
                       by_turn=steps)
    return data


if __name__=='__main__':
    print(json.dumps(summarize(),indent=2))
