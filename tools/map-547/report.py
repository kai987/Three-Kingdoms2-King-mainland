"""Build the self-contained local review from checked TSVs, without a game server."""
import csv
import html
import json
from pathlib import Path

docs = Path('docs/verification/map-547')
out = Path('build/m547/review.html')


def rows(name):
    with (docs/f'{name}.tsv').open() as f:
        return list(csv.DictReader(f,delimiter='\t'))


def score(before,after):
    return before+'→'+after if before!=after else before


effects = {r['id']:r for r in rows('effects')}
people = []
for vote in rows('review'):
    if vote['group'].startswith('B'):
        continue
    effect = effects[vote['id']]
    stats = [score(a,b) for a,b in zip(vote['original'].split(),vote['reviewed'].split(),strict=True)]
    people.append([vote['name'],*stats,*[effect[k] for k in (
        'new_tactics','agriculture','commerce','grain_per_3000','gift_pct','pact_pct','school(gold/min/max)')]])
assert len(people)==36
modes = {'regional':'普通地图','world':'全图'}
scenarios = {}
for s,o in zip(rows('scenarios'),rows('openings'),strict=True):
    mode = o['mode']
    assert mode==s['模式']
    scenarios[o['scenario']+' '+mode] = dict(title=s['劇本']+' · '+modes[mode], data=[],
        summary=[s[k] for k in ('涉及人數','太守變動城數','六旬城主差','六旬關係差','六旬抽數差')])
for r in rows('balance'):
    sample = scenarios[r['scenario']+' '+r['mode']]
    data = [r[k] for k in ('name','reviewed','civil','military','topLand','topTrade','topGift','topPact','tactical')]
    for n in ('0','3','6'):
        data.append([r[n+'_'+k] for k in ('count','strength','gold','grain','land','industry')])
    data.append([False,r['flags_3'] not in ('','-'),r['flags_6'] not in ('','-')])
    sample['data'].append(data)
assert len(scenarios)==60
checks = {}
for r in rows('follow-up'):
    if r['elapsed']=='6':
        key = r['scenario']+' '+r['mode']
        checks.setdefault(key,[scenarios[key]['title'],r['nickname']]).append(r['cities'])
assert len(checks)==8 and all(len(v)==5 for v in checks.values())
payload = json.dumps([people,scenarios,list(checks.values())],ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
options = ''.join(f'<option value="{html.escape(key)}">{html.escape(row["title"])}</option>'
                  for key,row in scenarios.items())
markup = r'''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>武将复议与势力对照 · Map 5.47</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#faf8f0;color:#16302d;font:15px/1.55 system-ui,sans-serif}
main,header div{max-width:1480px;margin:auto;padding:22px clamp(16px,4vw,64px)}
header{background:#123935;color:#fff4d7;border-bottom:3px solid #c3934d}
h1,h2{font-family:serif;letter-spacing:.03em;margin:.25em 0}h1{font-size:clamp(24px,4vw,35px)}
h2{font-size:22px}p{margin:.35em 0 .9em}header p{color:#e3ddc5;margin:0}
small{color:#f6cc8d;letter-spacing:.15em}nav{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:12px 0}
select,input{accent-color:#175246;font:inherit;padding:6px 9px;border:1px solid #bcb6a6;color:inherit;background:white;border-radius:5px;max-width:100%}
input[type=search]{width:175px}.scroll{overflow:auto;max-height:58vh;border:1px solid #d5d1c1;margin:10px 0 18px;background:white}
table{white-space:nowrap;width:100%;border-spacing:0;font-variant-numeric:tabular-nums}
td,th{padding:9px 12px;text-align:right;border-bottom:1px solid #e6e4d9;font-size:14px}
th{position:sticky;top:0;z-index:1;color:white;background:#205148}
td:first-child,th:first-child{position:sticky;left:0;text-align:left}th:first-child{z-index:2}
td:first-child{background:#f1eee3;font-weight:bold}tr:nth-child(even){background:#f9f9f5}
tr:hover td{background:#fff2d3}.delta{font-weight:600;color:#994c12}.muted{font-size:14px;color:#526560}
#stats{padding:10px 13px;background:#eee9da;line-height:1.9}#stats b{color:#935126;margin-right:1.5em}
#a td:nth-child(2){white-space:normal;min-width:145px;text-align:left;max-width:255px}
</style>
<header><div><small>MAP 5.47　/　史实校订</small><h1>武将复议与势力对照</h1>
<p>36 人采用复议值，43 项能力变化。另 36 名争议人物保留原值。箭头左侧为原版，右侧为校订版。</p></div></header>
<main><h2>剧本观战</h2>
<nav><select id="scenario" aria-label="剧本和地图">OPTIONS</select>
<select id="time" aria-label="对比时间"><option value="0">开局</option><option value="1">三旬后</option><option selected value="2">六旬后</option></select>
<label><input id="direct" type="checkbox"> 仅看开局有校订武将的势力</label>
<label><input id="flag" type="checkbox"> 仅看城数变化或兵粮波动较大</label></nav>
<p id="stats"></p>
<div class="scroll"><table id="a"></table></div>
<p class="muted">城数、兵源、库金、库粮、农业和商业为所选时点数据。兵源含在册武将所部和城内预备兵。筛选标记包括城数改变、兵源或库粮相对原版相差至少 10%，以及从零变为正数。横向滚动可看开局官职、最佳能力与可学至第 7 号或以上战术的人数。</p>
<p class="muted">两版均用种子 2026，默认规则，普通难度，史实寿命。决策改变可能影响后续随机数和未涉及武将的势力。六旬结果不能预测长期胜率。</p>
<h2>换种子复跑</h2><p class="muted">选取全图城数相差至少 5 城的三例，以及普通地图曹操城数有变化的五例。以下均为第六旬城数，单值表示原版与校订版相同。</p>
<div class="scroll"><table id="c"></table></div>
<h2>个人能力与同条件效果</h2><nav><input id="search" type="search" placeholder="按姓名筛选" aria-label="武将姓名"><label><input type="checkbox" id="cross"> 仅看战术跨档</label></nav>
<div class="scroll"><table id="b"></table></div>
<p class="muted">农商为开发能力，旬粮为满勤、粮仓有空间且基础粮为 3000 时的额外数量。亲善和同盟均取关系 50。修学习得栏依次为费用、学后最低智力和最高智力，短横表示无法入学。战术列仅表示新达到的学习门槛，施放仍受战况限制。</p></main>
<script>
const [people,scenarios,checks]=PAYLOAD;
const el=id=>document.getElementById(id);
function draw(id,heads,data){
 const table=el(id);table.replaceChildren();
 const head=table.createTHead().insertRow();
 for(const h of heads.split(' ')){const th=document.createElement('th');th.textContent=h;head.append(th);}
 const body=table.createTBody();
 for(const row of data){
   const tr=body.insertRow();
   for(const v of row){const td=tr.insertCell();td.textContent=v||'—';if(String(v).includes('→'))td.className='delta';}
 }
 if(!data.length){const td=body.insertRow().insertCell();td.colSpan=head.cells.length;td.textContent='没有符合筛选条件的记录';}
}
function render(){
 const item=scenarios[el('scenario').value],n=Number(el('time').value);
 el('stats').innerHTML=['开局涉及人数','自动太守变化','六旬城主差异','六旬关系差异','六旬随机调用次数差'].map((k,i)=>k+' <b>'+Number(item.summary[i])+'</b>').join(' ');
 const data=item.data.filter(r=>(!el('direct').checked||r[1])&&(!el('flag').checked||r[12][n]));
 data.sort((a,b)=>Number(!!b[1])-Number(!!a[1])||Number(b[9][0])-Number(a[9][0]));
 draw('a','势力 开局校订武将 城数 兵源 库金 库粮 农业 商业 开局民政 开局军事 农业最高 商业最高 亲善% 同盟% 战术≥7',data.map(r=>[...r.slice(0,2),...r[9+n],...r.slice(2,9)]));
}
function filter(){
 draw('b','姓名 统率 武力 智力 政治 魅力 新增可学战术 农业 商业 旬粮 亲善% 同盟% 修学习得',
  people.filter(r=>r[0].includes(el('search').value.trim())&&(!el('cross').checked||r[6]!=='-')));
}
el('scenario').value='208-10 regional';
for(const id of ['scenario','time','direct','flag'])el(id).onchange=render;
el('search').oninput=el('cross').onchange=filter;
draw('c','剧本 势力 种子2026 种子2027 种子2028',checks);
render();filter();
</script></html>'''
out.parent.mkdir(exist_ok=True,parents=True)
out.write_text(markup.replace('OPTIONS',options).replace('PAYLOAD',payload)+'\n')
print(out)
