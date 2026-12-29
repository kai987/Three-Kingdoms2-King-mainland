// Read-only local gallery. Every preview points to an unchanged game WebP or its baseline.
const fs=require('node:fs'),assert=require('node:assert/strict'),crypto=require('node:crypto')
const {execFileSync}=require('node:child_process')
const base=require('../../docs/verification/art37/base.json')
const {pairs}=require('../../docs/verification/art39/report.json')
const {commit}=require('../../docs/verification/art39/plan.json')
const latest=require('../../docs/verification/art46/installed.json')
const changes=require('../../docs/verification/art39/installed.json')
const dir='build/art31/local/officers39/'
for(const sub of ['new','old'])fs.mkdirSync(dir+sub,{recursive:true})
const name=i=>base[i].name.replace('𬘭','綝').replace('𫷷','廞')
function tile(id,old=false,label=''){
 const row=base[id],change=changes['/'+row.path]
 const src=(old?'old/':'new/')+id+'.webp'
 if(old)assert(change)
 const data=old?execFileSync('git',['show',commit+':game/'+row.path]):fs.readFileSync('game/'+row.path)
 if(change)assert.equal(crypto.createHash('sha256').update(data).digest('hex'),old?change.old:(latest['/'+row.path]?.sha??change.sha))
 fs.writeFileSync(dir+src,data)
 const title=name(id)+' · '+(label||(old?'原图':change?'重绘':'保留'))
 return `<figure><button aria-label="查看${title}"><img src="${src}" class="${row.mirror?'flip':''}" alt="${title}"></button><figcaption>${title}</figcaption></figure>`
}
function article(title,note,items){
 return `<article><header><b>${title}</b><small>${note}</small></header><div style="--count:${items.length}">${items.join('')}</div></article>`
}
const matches=pairs.map(({a,b,n,kin,keep},i)=>{
 const items=[]
 if(kin)items.push(tile(a),tile(b))
 else{
  if(keep===a||keep===b)items.push(tile(keep))
  for(const id of [a,b])if(id!==keep)items.push(tile(id,true),tile(id))
 }
 const note=kin?(n===1787?'宗亲保留 · 从《吴书》说':'宗亲保留'):'组内保留 '+name(keep)
 return article(`${String(i+1).padStart(2,'0')}　${name(a)} × ${name(b)}`,note,items)
})
const versions=[4,7,11,12,1261,1254,1258,1257,1259,1255].map(i=>article(name(i)+' · '+base[i].look,base[i].group.toLowerCase().includes('royal')?'冕板短边在前后':'同人对照',[tile(i,true),tile(i)]))
const groups=[matches,versions,Object.keys(base).filter(i=>base[i].group.toLowerCase().includes('royal')).map(i=>article(name(i),base[i].look,[tile(i)]))]
const html=`<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>武将画像 · 逐对复核</title>
<style>
*{box-sizing:border-box}body{margin:auto;padding:clamp(12px,3vw,38px);max-width:1420px;background:#0c1c1d;color:#f5e2bc;font:16px/1.55 system-ui,sans-serif}
h1,b{font-family:"Songti SC","Noto Serif CJK SC",serif}h1{margin:0;font-size:clamp(25px,4vw,39px)}p{margin:8px 0 22px;color:#c6c9bf}nav,header{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}nav{margin-bottom:20px;justify-content:flex-start}
input,select,nav button,dialog button{font:inherit;padding:6px 12px;border:1px solid #6c674d;color:#eadaba;background:#16302f;border-radius:4px;max-width:100%}input{width:180px}button{cursor:pointer}button.on{background:#f3d394;color:#183130}
main{display:grid;gap:15px;grid-template-columns:repeat(2,minmax(0,1fr))}main.crowns{grid-template-columns:repeat(auto-fit,minmax(min(100%,222px),1fr))}
article{padding:13px;background:#152928;border-top:1px solid #8d794e}header{margin-bottom:10px}small{color:#d8bd88}article div{display:grid;grid-template-columns:repeat(var(--count),minmax(0,1fr));gap:6px}figure{margin:0;text-align:center}
figure button,img{display:block;width:100%;padding:0;border:0;aspect-ratio:1}figure button{max-width:var(--s,274px);margin:auto}figcaption{font-size:13px;margin-top:6px}
.flip{transform:scaleX(-1)}dialog{color:inherit;background:#0c1c1d;border:1px solid #8d794e;padding:10px}dialog img{max-width:min(82vh,86vw);margin:8px auto}dialog::backdrop{background:#000c}
@media(max-width:930px){main{grid-template-columns:1fr}}@media(max-width:540px){article{padding:8px}figcaption{font-size:12px}article div[style="--count:4"]{grid-template-columns:1fr 1fr}}
</style><h1>武将画像 · 逐对复核</h1><p>39 人调整五官与脸型，另校正 5 张冕服。按游戏朝向显示，点图放大。</p>
<nav><button>相似画像 42 对</button><button>衣冠前后 10 张</button><button>大典全览 19 张</button><input id="q" type="search" aria-label="按姓名筛选" placeholder="按姓名筛选"><select aria-label="预览尺寸"><option value="274">大图</option><option value="160">详情 160</option><option value="40">名册 40</option></select></nav>
<main></main><p hidden id="empty">未找到这位武将，请换一个名字。</p><dialog><header><b></b><button>关闭</button></header><img alt=""></dialog>
<script>
const groups=${JSON.stringify(groups)}
const q=document.querySelector('#q'),main=document.querySelector('main'),dialog=document.querySelector('dialog'),nav=[...document.querySelectorAll('nav button')]
let section=Number(location.hash.slice(1))||0
function render(){
 if(!groups[section])section=0
 nav.forEach((b,i)=>b.classList.toggle('on',i===section))
 main.classList.toggle('crowns',section===2)
 main.innerHTML=groups[section].filter(t=>t.includes(q.value.trim().replace('𬘭','綝').replace('𫷷','廞'))).join('')
 document.querySelector('#empty').hidden=!!main.children.length
}
nav.forEach((b,i)=>b.onclick=()=>{section=i;q.value='';location.hash=i;render()})
q.oninput=render
document.querySelector('select').onchange=e=>main.style.setProperty('--s',e.target.value+'px')
main.onclick=e=>{
 const img=e.target.closest('button')?.querySelector('img')
 if(!img)return
 dialog.querySelector('b').textContent=img.alt+' · '+img.naturalWidth+' px'
 dialog.querySelector('img').replaceWith(img.cloneNode())
 dialog.showModal()
}
dialog.onclick=()=>dialog.close()
onhashchange=()=>{section=Number(location.hash.slice(1))||0;render()}
render()
</script></html>`
fs.writeFileSync(dir+'index.html',html)
console.log(dir,groups.map(list=>list.length))
