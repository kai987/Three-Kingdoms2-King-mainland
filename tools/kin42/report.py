"""Render the inspected roster lists from check.py. No save files or test marriages."""
from html import escape
import json
from pathlib import Path
import re

from remake.marriage_register import BY_PAIR

work = Path('build/kin42')
audit = [json.loads(line) for line in (work/'audit.jsonl').read_text().splitlines()]
data = json.loads(Path('game/lineage-data.js').read_text().split('GameLineageData=')[1].strip().rstrip(';'))
stages = json.loads(Path('game/locales/zh-hant.json').read_bytes())['stages']


def display(text):
    for stage in stages:
        text = stage['phrases'].get(text,''.join(stage['characters'].get(c,c) for c in text))
    return escape(text)


names = {k:display(n) for k,n,*_ in data['people']}


def source(note):
    def cite(m):
        book = {'S':'三國志','H':'後漢書','J':'晉書','K':'三國史記'}[m[1]]
        vol = m[2].zfill(3 if m[1]=='J' else 2)
        return f'<a href="https://zh.wikisource.org/zh-hant/{book}/卷{vol}{m[3]}">{book}卷{int(m[2])}{m[3]}</a>'
    return re.sub(r'([SHJK])(\d+)(下?)',cite,escape(note))


def table(row):
    entries=[]
    for a,b,side in row['pairs']:
        rank = '側室' if side else '正妻'
        entries.append(f'<tr><td>{names[a]}</td><td>{names[b]}</td><td>{rank}</td>'
                       f'<td>{source(BY_PAIR[a,b].basis)}</td></tr>')
    omitted = ''.join(f'<li>{names[a]}與{names[b]}（{"、".join(names[k] for k in missing)}未在冊）</li>'
                      for a,b,*missing in row['missing'])
    return (f'<p><b>{row["imported"]} 人</b>已婚，共 {row["wives"]} 段正妻、{row["secondary"]} 段側室關係。</p>'
            '<table><thead><tr><th>夫</th><th>妻妾</th><th>身分</th><th>依據與推定</th></tr></thead><tbody>'
            +''.join(entries)+'</tbody></table>'
            +('<h3>本局未登記</h3><ul>'+omitted+'</ul>' if omitted else ''))


options, sections = [], []
for a,b in zip(audit[::2],audit[1::2]):
    assert not a['full'] and b['full'] and a['scenario']==b['scenario']
    assert a['pairs']==b['pairs'] and a['missing']==b['missing']
    code = a['scenario']
    path = Path('game/data')/('supplements' if code=='279-11' else 'campaigns')/(code+'.json')
    title = display(json.loads(path.read_bytes())['title'])
    options.append(f'<option value="{code}"{" selected" if code=="208-10" else ""}>{title}</option>')
    sections.append(f'<article id="{code}"{"" if code=="208-10" else " hidden"}><h2>{title}</h2>{table(a)}</article>')

(work/'marriages.html').write_text('''<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>開局婚姻核對簿</title><style>
*{box-sizing:border-box}body{background:#f9f4e9;color:#272117;margin:0;font:16px/1.65 system-ui}
main{max-width:980px;width:94%;margin:2rem auto}h1,h2,h3,b{font-family:serif}h1{margin:.25rem 0}
b{font-size:1.5em;color:#95371c}select{font:inherit;color:#fff4db;background:#143630;padding:.6rem;max-width:100%;border:0}
a{color:#256052;text-underline-offset:3px}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:10px;border-bottom:1px solid #cfbe9a}
td:nth-child(-n+3){font-weight:600;white-space:nowrap}th{background:#e7dcc2}td:last-child,aside{font-size:.93em;color:#5e513d}
aside{margin-top:22px;padding-top:12px;border-top:2px solid #b9a477}label{display:block;margin:.9rem 0 .3rem}
@media(max-width:630px){td,th{padding:.5rem .2rem}td:nth-child(-n+3){white-space:normal;min-width:3.2rem}
body{font-size:14px}th:nth-child(2){min-width:4.6rem}}
@media print{select,label{display:none}article[hidden]{display:block}article{break-before:page}tr{break-inside:avoid}}
</style><main><h1>開局婚姻核對簿</h1>
<p>30 個劇本均已比對核心與全域兩張地圖，同劇本的開局名單一致。人數已扣除重複計入的丈夫。</p>
<label for="choice">選擇劇本</label><select id="choice">'''+''.join(options)+'</select>'+''.join(sections)+'''
<aside>按開局年月與在冊人物判定，已解除、尚未發生或僅見於文學的婚姻不列入。本局不會按年表自動成婚、解婚或扶正。
史書未載明的月份、部分婚期和名分採遊戲推定。卷次連至史料及注文，表中推定並非原文。</aside></main>
<script>
const choice=document.querySelector('select');
function show(){for(const a of document.querySelectorAll('article'))a.hidden=a.id!==choice.value;}
choice.addEventListener('change',show);show();
</script></html>''')
