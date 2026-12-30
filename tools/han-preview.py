"""Local visual review. Stage only public outputs in the preview directory."""
import json,shutil
from html import escape
from pathlib import Path
from remake.historical_women import ROWS, PREFIX

source=Path('docs/verification/han-autonomy')
out=Path('build/han-autonomy/preview')
out.mkdir(exist_ok=True,parents=True)
for f in [source/'compare.html',*source.glob('*.jpg')]:
    shutil.copyfile(f,out/f.name)
head="""<!doctype html>
<html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>史傳女性 · 三國人物誌</title>
<style>
*{box-sizing:border-box}body{background:#101d1b;color:#efead8;font:16px/1.65 system-ui,sans-serif;margin:0 auto;max-width:1230px;padding:clamp(10px,3vw,32px)}
header,nav{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px}
h1,h2,h3{font-family:serif;margin:0;font-weight:600}h1{font-size:clamp(22px,4vw,34px)}
a{color:#e7c27e;text-underline-offset:4px}nav{justify-content:flex-start;gap:18px;margin:16px 0}
h2{margin:2rem 0 1rem;border-bottom:1px solid #52655b;padding-bottom:5px}h3{font-size:21px}
p{margin:.3rem 0;color:#c8d3c9;font-size:15px}small{color:#d3bf94;font-size:14px}
section{display:grid;grid-template-columns:repeat(4,1fr);gap:28px 18px}
img{display:block;aspect-ratio:1;width:100%;max-width:274px;border:1px solid #93713c;margin:0 0 .6rem}
article a{font-size:14px}@media(max-width:790px){section{grid-template-columns:repeat(3,1fr)}}
@media(max-width:560px){section{grid-template-columns:repeat(2,1fr);gap:20px 12px}h3{font-size:18px}p{font-size:14px}nav{gap:10px}}
</style><header><h1>史傳女性 · 二十四人</h1><a href="compare.html">地圖邊界對照</a></header>
<p>新增人物的遊戲原圖，可點圖放大。生卒年帶問號者為遊戲推估，容貌為美術創作。</p>"""
groups=[('漢末與地方',0,6),('曹魏與司馬氏',6,13),('蜀漢',13,15),('孫吳',15,24)]
html=head+'<nav>'+''.join(f'<a href="#group{start}">{label}</a>' for label,start,_ in groups)+'</nav>'
for label,start,end in groups:
    html+=f'<h2 id="group{start}">{label}</h2><section>'
    for name,text,city,b,d,*stats,book,note,aliases in ROWS[start:end]:
        fn=PREFIX+name+'.webp'
        shutil.copyfile(Path('game/assets/officers')/fn,out/fn)
        title=book.rstrip('0123456789下')
        url='https://zh.wikisource.org/wiki/'+title+'/卷'+book[len(title):]
        html+=f'<article><a href="{fn}"><img alt="{text}" src="{fn}"></a><h3>{text}</h3><small>{b} — {d}</small><p>{escape(note)}</p><a href="{url}">《{title}》卷{book[len(title):]}</a></article>'
    html+='</section>'
(out/'portraits.html').write_text(html+'</html>\n')
# The checked-in comparison can be opened directly from a local checkout.
(source/'portraits.html').write_text((html+'</html>\n').replace('"historical-lady-', '"../../../game/assets/officers/historical-lady-'))
