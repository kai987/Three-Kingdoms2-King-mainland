"""Printable view of every matched run, ordered by remaining arrears."""
from pathlib import Path
import json

root = Path('docs/verification/trade34')
initial, final = (json.loads((root/name).read_text()) for name in ('initial.json','results.json'))
index = {(r['case'],r['seed']):r for r in initial['results']}
replayed = {(r['case'],r['seed']) for r in final['replayed']}
rows = sorted(final['results'], key=lambda r:-r['metrics']['budget']['arrearsPct'])
lines = ['# 全域五年觀戰逐局對照', '',
         '每列對應同劇本、同種子。依修正後欠俸率由高至低排序。「重跑」表示觸及保守複驗範圍，其餘樣本逐月均低於危機門檻。詳見[計算口徑](README.md)。', '',
         '| 劇本 | 種子 | 重跑 | 原欠俸率 | 首輪 | 修正後 | 原缺金 | 修正後缺金 | 原冬缺糧率 | 修正後 | 原缺俸糧 | 修正後缺俸糧 |',
         '|---|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
for row in rows:
    key = row['case'], row['seed']
    a,b = (row['metrics'][k] for k in ('base','budget'))
    c,d = (row['bills'][k] for k in ('base','budget'))
    x = index[key]['metrics']['budget']
    values = [*key,'是' if key in replayed else '否',*(f"{m['arrearsPct']:.3f}%" for m in (a,x,b)),
              c['goldGap'], d['goldGap'], *(f"{m['winterPct']:.3f}%" for m in (a,b)), c['grainGap'],d['grainGap']]
    lines.append('| '+' | '.join(map(str,values))+' |')
(root/'pairs.md').write_text('\n'.join(lines)+'\n')
