"""Review the shipped, locally served artwork and its in-game identity keys."""
import html
import json
from pathlib import Path
import sys

sys.path.insert(0,'source')
from remake.local_staff import NAMES
from remake.world_campaign import SITES, POLITIES

web=Path('build/web').resolve()
out=Path('build/verify')
out.mkdir(parents=True,exist_ok=True)
cards=[]
portraits={}

def group(title,entries):
    pieces=[]
    for key,name in entries:
        assert key not in portraits
        file=web/'assets/frontier'/(key+'.webp')
        assert file.is_file(),key
        pieces.append(f'<figure><img width="144" height="144" alt="{html.escape(name)}" src="{file.as_uri()}"><figcaption>{html.escape(name)}</figcaption></figure>')
        portraits[key]=pieces[-1]
    cards.append('<section><h2>'+html.escape(title)+'</h2><div>'+''.join(pieces)+'</div></section>')

factions=dict(wuhuan='烏桓',goguryeo='高句麗')
for k in (*factions,*(name for name in NAMES if name not in factions)):
    label=factions[k] if k in factions else POLITIES.get(k,SITES[k][0])
    group(label+' · 文吏',[(f'local-{k}-{i+1}',n) for i,n in enumerate(NAMES[k])])
chiefs=[]
for k,(name,*_) in SITES.items():
    chiefs.extend([(f'world-{k}-chief',name+'主' if k in NAMES else name+'守'),(f'world-{k}-guard',name+'尉')])
for i in range(0,len(chiefs),10):
    group('全域 · 君長與守將',chiefs[i:i+10])
people=json.loads(Path('game/config/campaigns/people.json').read_text())['people']
for k,label in factions.items():
    entries=[]
    for pid,person in people.items():
        key={'san14-candidate-0201':'north-wuhuan-qiuliju','san14-candidate-0740':'north-wuhuan-tadun'}.get(pid,pid.replace('historical-','north-'))
        if key.startswith('north-'+k+'-'):
            entries.append((key,person['name']))
    group(label+' · 人物',entries)
assert len(portraits)==340
# The first two comparison rows start in the west, matching the original sheet.
redrawn = ('yueban wusun cheshi shule qiuci yanqi xiyu yutian wucha shanshan '
           'wuhuan danhan buyeo yilou goguryeo okjeo dongye baekje mokji saro '
           'gaya tsushima iki matsura ito').split()
comparison = [portraits[f'local-{key}-4'] for key in redrawn]
assert len(comparison)==25
(out/'faces.html').write_text("""<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<title>三國 · 正面肖像</title>
<style>
body{max-width:820px;margin:32px auto;background:#132124;color:#eee6ce;font:16px 'Songti TC',serif}
h1{font-weight:normal;color:#f4ce89;letter-spacing:.12em}h2{font:18px serif;color:#e8c584;letter-spacing:.1em}
section{border-top:1px solid #64563c;padding:6px 0 24px}div{display:flex;flex-wrap:wrap;gap:14px}
figure{width:150px;text-align:center;margin:0}img{border:1px solid #91734d;border-radius:4px}figcaption{margin-top:6px}
button{padding:10px 16px;border:1px solid #ac864b;background:#25363a;color:#ffeab9;font:16px serif;cursor:pointer;border-radius:4px;margin:0 12px 16px 0}
button[aria-pressed=true]{background:#e5c88d;color:#252017}
#compare{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px 4px}
#compare figure{width:auto}#compare img{display:block;width:100%;height:auto;box-sizing:border-box}
#compare.mask img{clip-path:ellipse(32% 33% at 50% 49%)}
[hidden]{display:none!important}
</style><h1>三國 · 正面肖像</h1><p>四十四組文吏與全域人物　／　共 340 幅原創角色繪像</p>
<nav><button type="button" aria-pressed="true">全部人物</button><button type="button">重繪 25 人</button><button type="button">只看五官</button></nav>
<main id="all">"""+''.join(cards)+"""</main><main id="compare" hidden>"""+''.join(comparison)+"""</main>
<script>
const list=document.querySelector('#all'),grid=document.querySelector('#compare');
const buttons=Array.from(document.querySelectorAll('button'));
buttons.forEach((button,i)=>button.onclick=()=>{
 buttons.forEach(b=>b.setAttribute('aria-pressed',String(b===button)));
 list.hidden=i>0;grid.hidden=i===0;grid.classList.toggle('mask',i===2);
});
</script>""",encoding='utf-8')
