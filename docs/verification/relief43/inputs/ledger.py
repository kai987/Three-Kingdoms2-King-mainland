"""Build a portable opening ledger, with no live game or network dependencies."""
import gzip
import json
from pathlib import Path
import sys
src = Path(sys.argv[1])
names = json.loads((src/'names.json').read_text())
wide = json.load(gzip.open(src/'openings.json.gz'))
local = json.load(gzip.open(src/'local-openings.json.gz'))
pay = json.load(gzip.open(src/'pay-openings'/'local-openings.json.gz'))
table = {}
for case, n in names.items():
    rows = []
    for key, r in local[case].items():
        cash = pay[case][key]
        other = wide[case][key]
        assert cash['before']==r['before']
        assert other['before']==r['before']
        rows.append([n['cities'][key], n['owners'].get(r['owner'],r['owner']), r['size'],r['months'],
                     *r['monthly'],*r['floor'],*r['before'][:2],*r['after'][:2],*other['after'][:2],r['capacity'],*cash['after'][:2],*cash['floor']])
    table[case] = [n['title'], rows]
page = """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>各城开局金粮对照</title><style>
*{box-sizing:border-box}body{margin:0;background:#f6f2e9;color:#29291f;font:15px/1.6 system-ui,sans-serif}
main{padding:1.5em clamp(12px,4vw,64px);max-width:1550px;margin:auto}
h1{font:600 1.8rem serif;margin:.3em 0}strong{color:#844620}header{border-bottom:2px solid #c29759}
.controls{display:flex;flex-wrap:wrap;gap:10px;padding:.8em 0;align-items:center}
select,input{font:inherit;padding:.42em .55em;border:1px solid #a49675;border-radius:5px;background:#fffcf5;color:inherit;max-width:100%}
input[type=search]{width:12em} label{white-space:nowrap}#tally{font-weight:600;padding:5px 0 10px}
section{overflow:auto;max-height:62vh;border:1px solid #c9bea5;border-radius:5px}
table{border-collapse:separate;border-spacing:0;width:100%;white-space:nowrap;font-variant-numeric:tabular-nums;font-size:14px}
th,td{padding:9px 12px;text-align:right;border-bottom:1px solid #d9d3c5}
th{position:sticky;top:0;background:#203e39;color:#fff7e1;z-index:1}td{background:#fffdf9}
tr:nth-child(even) td{background:#f2ebdd}tr:hover td{background:#ffedc6}
td:first-child,th:first-child{position:sticky;left:0;text-align:left;font-weight:600}
th:first-child{z-index:2}td:nth-child(2){text-align:left}.gain{color:#16614b;font-weight:700}.minus{color:#ac452a;font-weight:700}
p{max-width:80em;margin:.6em 0}small{color:#675938}
</style><main>
<header><small>三国 · 开局经济验收　/　随机种子 18402</small><h1>各城开局金粮对照</h1>
<p>比较调储前后的金钱与粮食。<strong>所列方案均为试算，正式新局继续使用原分配。</strong> 数量取自开局编成、粮龄登记之后，尚未计入首旬灾害及后续收支。</p></header>
<div class="controls"><select id="mode" aria-label="地图"><option value="full">全域</option><option value="core">核心</option></select>
<select id="case" aria-label="剧本"></select><select id="scheme" aria-label="试算方案"><option value="10">邻城补足三个月</option><option value="12">按预计净需求分摊</option><option value="15">仅调俸金 · 八个月</option></select>
<input id="query" type="search" placeholder="搜索城池、势力" aria-label="搜索"><label><input id="changed" type="checkbox">只看调拨城池</label></div>
<div id="tally"></div><section><table><thead><tr>
<th>城池</th><th>势力</th><th>原粮</th><th>粮食变化</th><th>调整后粮</th><th>月需粮</th><th>可供月数</th>
<th>原金</th><th>金钱变化</th><th>调整后金</th><th>月俸金</th><th>调出留粮线</th><th>调出留金线</th><th>官仓容量</th><th>连通城数</th>
</tr></thead><tbody></tbody></table></section>
<p>调出留存线用于限制供给方。扣除已有承诺后，首府保留 24 个月、前线和单一出口城保留 18 个月、其他城市保留 12 个月，另计安全余量。仅调俸金方案不动任何粮食，供给城须保留至少八个月俸金和 500 金两者中的较高值，另保留已承诺支出。低于留存线的城市仍可接收物资。可供月数以调整后总粮除以当前月需粮，未计未来收入、库存损耗和在途物资。</p>
<p>邻城方案只影响 191 年 10 月和 279 年 11 月。可切到 209 年 6 月，选择“仅调俸金”并搜索“刘备”，查看桂阳、零陵、武陵的俸金与存粮。</p>
</main><script>
const data=DATA, $=id=>document.getElementById(id), pick=$('case'), num=x=>x.toLocaleString('zh-CN');
function list(){
 const id=pick.value.split('/')[1]||'279-11';
 pick.replaceChildren();
 for(const [key,[name]] of Object.entries(data))if(key.startsWith($('mode').value+'/')){
 const opt=new Option(key.split('/')[1]+' · '+name,key);pick.add(opt);
 if(key.endsWith('/'+id))opt.selected=true;}
 show();
}
function show(){
 const all=data[pick.value][1], t=Number($('scheme').value), q=$('query').value.trim().toLowerCase();
 const rows=all.filter(r=>(r[0]+r[1]).toLowerCase().includes(q)&&(!$('changed').checked||r[t]!=r[8]||r[t+1]!=r[9]));
 const diff=r=>Math.abs(r[t]-r[8])+Math.abs(r[t+1]-r[9]);
 rows.sort((a,b)=>diff(b)-diff(a)||a[1].localeCompare(b[1],'zh-CN'));
 const table=document.querySelector('tbody');table.replaceChildren();
 const sum=i=>rows.reduce((n,r)=>n+r[i],0);
 $('tally').textContent='显示 '+rows.length+' / '+all.length+' 城　　粮 '+num(sum(9))+' → '+num(sum(t+1))+'　　金 '+num(sum(8))+' → '+num(sum(t));
 for(const r of rows){
 const tr=table.insertRow(), a=r[t], b=r[t+1];
 [r[0],r[1],r[9],b-r[9],b,r[5],r[5]?(b/r[5]).toFixed(1):'—',r[8],a-r[8],a,r[4],t===15?'不调粮':r[7],t===15?r[17]:r[6],r[14],r[2]].forEach((v,i)=>{
 const cell=tr.insertCell(),delta=i===3||i===8;cell.textContent=(delta&&v>0?'+':'')+num(v);
 if(delta&&v)cell.className=v>0?'gain':'minus';});
 }
 document.querySelector('section').scrollTop=0;
}
$('mode').onchange=list;pick.onchange=$('scheme').onchange=$('changed').onchange=$('query').oninput=show;list()
</script></html>"""
Path(sys.argv[2]).write_text(page.replace('DATA',json.dumps(table,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')))
