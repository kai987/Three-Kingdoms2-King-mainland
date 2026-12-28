"""Create a standalone review page. Always pair by the original asset, never by sheet order."""
from collect import read,sha,b,d,base,collect
from pathlib import Path
import json,shutil,subprocess
out=Path('build/art31/local/officers37')
out.mkdir(exist_ok=True,parents=True)
for part in ['old','new']:(out/part).mkdir(exist_ok=True)
if (d/'installed.json').exists():
    best={row['id']:row for row in read(d/'installed.json').values()}
else:_,best,_=collect()
manifest=[]
who={base[str(i)]['key'] for i in best}
for uid,r in base.items():
    if r['key'] not in who:continue
    p=out/'old'/f'{uid}.webp'
    if not p.exists():
        src=b/'old'/uid
        if src.exists():shutil.copyfile(src,p)
        else:p.write_bytes(subprocess.check_output(['git','show','24f7a1bdc18b4fa65e2ce7fc0e1d053da56f791c:game/'+r['path']]))
    t=best.get(int(uid))
    assert sha(p)==r['sha']
    if t:
        src=Path('game')/r['path']
        if sha(src)!=t['sha']:src=b/'chips'/(t['source']+'.webp')
        assert sha(src)==t['sha']
        shutil.copyfile(src,out/'new'/f'{uid}.webp')
    manifest.append(dict(i=uid,key=r['key'],name=r['name'],look=r['look'],old=r['out'],flip=int(r['mirror']),same=r['advice']=='暂留',
      side=t['side'] if t else 0,yaw=round(t['yaw'],1) if t else 0,pitch=round(t['pitch'],1) if t else 0))
html="""<!doctype html><html lang=zh-Hans><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>武将图鉴 · 新旧对照</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#091d1c;color:#fbefd2;font:16px system-ui,sans-serif;--s:160px}
header{position:sticky;top:0;z-index:1;padding:12px 3vw;background:#0d2b28f7;border-bottom:1px solid #947648}
h1{font: bold 24px 'Songti SC',serif;margin:0}small{font:14px system-ui;color:#d7b985}nav,h1,footer{display:flex;gap:9px;align-items:center;flex-wrap:wrap}nav{margin-top:10px}
input,select,button{font:inherit;background:#183834;border:1px solid #886e44;border-radius:4px;padding:6px 10px;color:inherit;max-width:100%}
button{cursor:pointer}button:disabled{opacity:.4}input{width:12em}
main{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,calc(2 * var(--s) + 34px)),1fr));gap:16px;padding:18px 3vw}
article{min-width:0;text-align:center;background:#102c2a;border:1px solid #38524c;padding:10px}h2{font: bold 19px 'Songti SC',serif;margin:0 0 8px}
figcaption{font-size:13px;color:#e4cfaa;line-height:1.9}
section{display:flex;justify-content:center;gap:7px}
figure{margin:0;min-width:0}figure a{display:block;cursor:zoom-in}img{display:block;max-width:100%;width:var(--s);height:auto;aspect-ratio:1;object-fit:contain}
footer{padding:0 3vw 24px;justify-content:center}
@media(max-width:590px){h1{font-size:18px}input,button,select{font-size:14px;padding:4px}main{gap:8px}}
</style>
<header><h1>武将图鉴 <small>新旧对照 · 已选 __TOTAL__ / 1,282 张</small></h1>
<nav><input id=q placeholder="姓名或编号" aria-label="姓名或编号" type=search>
<select id=filter aria-label="版本"><option value="">全部版本</option><option>同人不同版本</option><option>大典冕服</option><option>晚年</option><option>常服</option><option>朝服</option></select>
<select id=scale aria-label="显示尺寸"><option>40</option><option selected>160</option><option>274</option></select>
<button id=prev>上一页</button><span id=total></span><button id=next>下一页</button></nav></header>
<main></main><footer><button id=more>下一页</button></footer>
<script>
const rows=__ROWS__, $=id=>document.getElementById(id), counts=new Map()
for(const r of rows)counts.set(r.key,(counts.get(r.key)||0)+1)
rows.sort((a,b)=>(counts.get(b.key)-counts.get(a.key))||a.key.localeCompare(b.key)||a.i-b.i)
let page=0
function draw(delta=0){
 const q=$('q').value.trim().toLowerCase(),f=$('filter').value
 const items=rows.filter(r=>(r.name+r.key).includes(q)&&(!f||(f==='同人不同版本'?counts.get(r.key)>1:f==='大典冕服'?r.look.includes('冕服'):r.look.includes(f))))
 const n=Math.max(1,Math.ceil(items.length/30))
 page=Math.max(0,Math.min(n-1,delta?page+delta:0))
 $('total').textContent=(page+1)+' / '+n+' · '+items.length+' 张'
 $('prev').disabled=!page;$('next').disabled=$('more').disabled=page===n-1
 document.querySelector('main').innerHTML=items.slice(30*page,30*page+30).map(r=>{
  const fig=(folder,caption)=>'<figure><a target="_blank" rel="noopener" href="'+folder+'/'+r.i+'.webp" title="查看原尺寸"><img alt="'+r.name+r.look+'" src="'+folder+'/'+r.i+'.webp" style="transform:scaleX('+(r.flip?-1:1)+')"></a><figcaption>'+caption+'</figcaption></figure>'
  return '<article><h2>'+r.name+' <small>'+r.look+'</small></h2><section>'+fig('old','原图 · '+r.old+' px')+(r.side?fig('new','重绘 · '+r.side+' px'):'')+'</section><small>'+(r.side?'水平 '+r.yaw+'°　俯仰 '+r.pitch+'°':r.same?'保留原图':'待复核')+'</small></article>'
 }).join('')
 window.scrollTo(0,0)
}
$('q').oninput=$('filter').onchange=()=>draw()
$('scale').onchange=()=>document.body.style.setProperty('--s',$('scale').value+'px')
$('next').onclick=$('more').onclick=()=>draw(1)
$('prev').onclick=()=>draw(-1)
draw()
</script></html>"""
(out/'index.html').write_text(html.replace('__TOTAL__',f'{len(best):,}').replace('__ROWS__',json.dumps(manifest,ensure_ascii=False).replace('</','<\\/')))
print(out,len(best))
