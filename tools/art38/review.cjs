// Offline contact sheets for review only. The game assets are read directly by Chromium.
const {chromium}=require('../browser-tests/node_modules/playwright')
const fs=require('node:fs'),{pathToFileURL}=require('node:url')
const b='build/art38/'
fs.mkdirSync(b,{recursive:true})
const data=require('../../docs/verification/art38/scan.json')
const review=require('../../docs/verification/art38/review.json')
const base=require('../../docs/verification/art37/base.json')
const detail=process.argv.includes('--detail')
const full=process.argv.includes('--full')
const ids=process.argv.slice(2).filter(s=>!s.startsWith('--')).map(Number)
const cols=full?5:detail?4:8,perPage=full?35:detail?28:96,size=full?143:detail?164:85,box=size*2+8
const all=ids.length?ids:full?review.bust:detail?review.detail:data.pairs.map((_,i)=>i+1)
const label=full?'whole':detail?'detail':'faces'
const url=pathToFileURL(process.cwd()+'/game/').href
function face(i){
 const [x,y,w,yaw]=full?[0,0,1,0]:data.cards[i]
 const flip=full?base[i].mirror:yaw<0
 return '<div style="transform:scaleX('+(flip?-1:1)+')"><img src="'+url+base[i].path+'" style="width:'+100/w+'%;left:'+-100*x/w+'%;top:'+-100*y/w+'%"></div>'
}
async function run(){
 const browser=await chromium.launch({channel:'chromium'})
 try{
 const page=await browser.newPage({viewport:{width:box*cols,height:(size+18)*perPage/cols}})
 await page.goto(url+'portraits.css')
 for(let i=0;i<all.length;i+=perPage){
  const rows=all.slice(i,i+perPage)
  await page.setContent('<style>body{margin:0;display:grid;grid-template-columns:repeat('+cols+',1fr);background:#112422;color:#fff;font: bold 14px/18px monospace} article{text-align:center}div{width:'+size+'px;height:'+size+'px;display:inline-block;position:relative;overflow:hidden;vertical-align:top;margin-right:1px}img{position:absolute} article:nth-child(even){background:#203437}</style>'+rows.map(n=>{
   const [a,b]=data.pairs[n-1]
   return '<article>'+face(a)+face(b)+'<br>'+n+'</article>'
  }).join(''))
  await page.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())))
  await page.screenshot({path:b+label+Math.floor(i/perPage)+'.jpg',quality:94})
 }
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
