"""Produce a portable review page using only shipping WebPs. No JS fetch or server."""
import json
from pathlib import Path
from remake import local_staff,world_campaign
root=Path('docs/verification/art31')
other=dict(xiongnu='南匈奴',wuhuan='烏桓',goguryeo='高句麗',arsacid='安息',sasan='薩珊波斯')
groups={'home':['本土通用',[]]}
for key in local_staff.NAMES:
    label=other.get(key) or world_campaign.SITES[key][0]
    groups[key]=[label,[]]
groups['kin']=['子女專用',[]]
groups['court']=['朝會與大典',[]]
court=dict(ling='劉宏',shao='劉辯',xian='劉協')
court.update(zip('0032 0345 0501 0503 0521 0526 0529 0530 0548 0553 0554 0578 0945 0952'.split(),
                 '袁術 司馬炎 曹叡 曹奐 曹操 曹丕 曹芳 曹髦 孫休 孫權 孫皓 孫亮 劉禪 劉備'.split(),strict=True))
for path,key,x,y,*rest in json.loads((root/'portraits.json').read_text()).values():
    parts=Path(path).stem.split('-')
    n=parts[-1]
    if parts[0]=='local':
        tag=parts[1]
        i=len(groups[tag][1])
        gender='男' if i<6 else '女'
        slot=local_staff.SLOTS['male' if i<6 else 'female'][i if i<6 else i-6]
        desc=gender+' · '+local_staff.NAMES[tag][slot-1]
    elif parts[0]=='clerk':
        tag='home'
        desc=('男' if int(n)<=7 else '女')+' · '+n
    elif parts[0]=='kin':
        tag='kin'
        desc='子女 · '+n
    else:
        tag='court'
        desc=court[n]+(' 後期' if '/later/' in path else '')+(' · 大典' if '/ceremony/' in path else ' · 朝會')
    groups[tag][1].append([path,desc,round(x,1),round(y,1)])
for row in json.loads((root.parent/'map-564/portraits.json').read_text()):
    path=row['path'].removeprefix('/assets/')
    groups['court'][1].append([path,court[row['id'].split('@')[0][-4:]]+(' 後期' if '/later/' in path else '')+' · 大典',None,None])
groups['court'][1].sort(key=lambda x:x[1])
html="""<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>人物胸像校閱</title>
<style>
body{color:#fce6b6;background:#0c211e;font:17px/1.6 serif;max-width:1260px;margin:24px auto;padding:0 18px}
h1{font-size:26px;letter-spacing:.14em;margin:0 0 10px}
nav{display:flex;gap:8px;flex-wrap:wrap;align-items:center;border-block:1px solid #816d49;padding:12px 0}
button,select{font:inherit;border:1px solid #b79456;padding:5px 14px;background:#13332f;color:inherit;border-radius:4px;cursor:pointer}
button:hover,button:focus,select:focus{background:#28554a}
main{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:16px;margin-top:20px}
@media(max-width:780px){main{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:520px){main{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}}
h2{grid-column:1/-1;font-size:18px;margin:2px 0}
figure{margin:0}figcaption{text-align:center}small{display:block;color:#c3c8b0;font:14px/1.5 sans-serif}
img{width:100%;height:auto;aspect-ratio:1;outline:1px solid #a4874d;display:block;margin-bottom:6px}
#count{margin-left:auto;font:15px sans-serif}input{accent-color:#968456}
</style><h1>人物胸像校閱</h1><nav><select aria-label="人物組別"></select>
<button id="prev">上一組</button><button id="next">下一組</button>
<label><input id="angles" type="checkbox">顯示角度</label>
<label><input id="compare" type="checkbox">本土同尺寸對照</label>
<span id="count" aria-live="polite"></span></nav><main></main>
<script>
const groups=DATA;
const menu=document.querySelector('select'),main=document.querySelector('main'),angles=document.getElementById('angles')
const compare=document.getElementById('compare')
compare.checked=new URLSearchParams(location.search).get('compare')==='1'
for(const [key,[title]] of Object.entries(groups))menu.add(new Option(title,key))
function draw(){
 const [label,rows]=groups[menu.value]
 document.getElementById('count').textContent=label+' · '+rows.length+' 張'
 main.replaceChildren()
 compare.disabled=['home','court','kin'].includes(menu.value)
 function heading(text){
  const h=document.createElement('h2')
  h.textContent=text
  main.append(h)
 }
 if(compare.checked&&!compare.disabled){
  heading('本土通用 · 取景參照')
  for (const i of [0,4,7,11,19])add(groups.home[1][i])
  heading(label)
 }
 for(const row of rows)add(row)
 function add([file,title,x,y]){
  const el=document.createElement('figure'),img=new Image(),caption=document.createElement('figcaption')
  img.src='../../../game/assets/'+file;img.alt=title;caption.textContent=title
  if(angles.checked&&x!==null){
   const note=document.createElement('small');note.textContent='水平 '+x+'°　俯仰 '+y+'°';caption.append(note)
  }
  el.append(img,caption);main.append(el)
 }
}
menu.onchange=angles.onchange=compare.onchange=draw
for(const [id,step] of [['next',1],['prev',-1]])document.getElementById(id).onclick=()=>{
 menu.selectedIndex=(menu.selectedIndex+step+menu.length)%menu.length;draw()
}
if(Object.hasOwn(groups,location.hash.slice(1)))menu.value=location.hash.slice(1)
draw()
</script></html>
"""
(root/'gallery.html').write_text(html.replace('DATA',json.dumps(groups,ensure_ascii=False,separators=(',',':')).replace('],[','],\n[')))
