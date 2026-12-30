// Use the built site's real selectors and runtime, including the narrow inspector.
const {chromium}=require('../browser-tests/node_modules/playwright')
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const site='build/art31/site',out='docs/verification/art31/'
const files=Object.values(require('../../docs/verification/art31/portraits.json'))
async function run(){
 const browser=await chromium.launch({channel:'chromium'})
 try{
  const page=await browser.newPage({viewport:{width:1120,height:900}})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.route('**/*',r=>{
   let p=new URL(r.request().url()).pathname
   if(p==='/')return r.fulfill({contentType:'text/html',body:'<!doctype html><meta charset="utf-8">'+
    ['style','portraits','events','court'].map(x=>'<link rel="stylesheet" href="/'+x+'.css">').join('')+
    ['court-rulers','officer-paintings','portraits'].map(x=>'<script src="/'+x+'.js"></script>').join('')+'<div id="sheet"></div>'})
   const file=path.join(site,p)
   return fs.existsSync(file)?r.fulfill({path:file}):r.abort()
  })
  await page.goto('http://court.test/')
  await page.addStyleTag({content:`
   body{height:auto;background:#102825;display:block;overflow:auto;margin:0}
   #sheet{container-type:normal;width:max-content;height:max-content;display:grid;gap:5px;margin:0;padding:16px;background:#0c2624;color:#ffebba}
   #sheet h2{font:600 22px/1.3 serif;letter-spacing:.1em;color:#fbe5af;grid-column:1/-1;margin:6px 0}
   #sheet figure{margin:0;display:grid;place-items:center}
   #sheet .event-staff-face{width:112px;height:112px;display:block;border:1px solid #b89553}
   #sheet figcaption{font:16px/1.6 serif;color:#ffe8b7}
  `})
  for(const [kind,cols] of [['civil',8],['dress',6]]){
   await page.evaluate(async({kind,cols})=>{
    let el=document.getElementById('sheet')
    el.style.gridTemplateColumns='repeat('+cols+',auto)'
    const faces=GamePortraits
    let rows=[]
    const title=t=>rows.push('<h2>'+t+'</h2>')
    if(kind==='civil'){
     title('本土文吏　七男 · 十三女')
     for(let i=1;i<=20;i++)rows.push(faces.civilHtml('clerk-'+String(i).padStart(2,'0'),'文吏',{className:'event-staff-face'}))
     title('域外文吏　選樣')
     for(const group of ['xiongnu','zhouhu','sogd','wuhuan','paithan','sasan','yilou','ito']){
      const keys=Object.keys(ClerkBusts).filter(k=>k.startsWith('local-'+group+'-'))
      for(const key of [keys.find(k=>/-[678]$/.test(k)),keys.find(k=>k.endsWith('-22'))]){
       rows.push(faces.civilHtml(key,'文吏',{className:'event-staff-face'}))
      }
     }
    }else{
     const names=['劉宏','曹丕','曹叡','劉禪','孫權','司馬炎']
     const ids=['historical-han-ling',...['0526','0501','0945','0553','0345'].map(n=>'san14-candidate-'+n)]
     const marks=['漢','魏','魏','漢','吳','晉'],owners=['han','wei','wei','shu','wu','wei']
     faces.registerReigns({factions:ids.map((ruler_person_id,i)=>({ruler_person_id,id:owners[i],standard:[marks[i],184,1]}))},{year:235,month:1})
     for(const formal of [false,true]){
      title(formal?'大典　冕服':'朝會　常服')
      ids.forEach((id,i)=>rows.push('<figure>'+faces.html(id,'',{size:'detail',enthroned:formal})+'<figcaption>'+names[i]+'</figcaption></figure>'))
     }
     title('名冊　實際尺寸')
     ids.forEach(id=>rows.push('<figure>'+faces.html(id,'')+'</figure>'))
    }
    el.innerHTML=rows.join('')
    await Promise.all([...document.images].map(img=>{img.loading='eager';return img.decode()}))
   },{kind,cols})
   await page.locator('#sheet').screenshot({path:out+kind+'.jpg',quality:94})
  }
  const cells=await page.evaluate(async()=>{
   const faces=GamePortraits,sheet=document.querySelector('#sheet')
   const people=['clerk-10','local-ito-2','kin-01'].map((portrait,i)=>({id:'clerk-00000'+(i+1),portrait}))
   faces.registerGenerated({people})
   sheet.innerHTML=people.map(p=>['roster','detail','duel','library','battle'].map(size=>
    '<figure>'+faces.html(p.id,'',{size})+'</figure>').join('')).join('')
   return Promise.all([...sheet.querySelectorAll('img')].map(async img=>{
    img.loading='eager'
    await img.decode()
    const r=img.getBoundingClientRect()
    const css=getComputedStyle(img)
    return [r.width,r.height,css.objectFit,css.objectPosition]
   }))
  })
  assert.equal(cells.length,15)
  for(const [w,h,fit,pos] of cells)assert(w>=32&&h>=32&&fit==='contain'&&w===h,JSON.stringify({w,h,fit,pos}))
  for(const [width,height] of [[320,130],[170,210],[430,320]]){
   const results=await page.evaluate(async([width,height])=>{
    const sheet=document.querySelector('#sheet')
    sheet.innerHTML='<section id="inspector"><div id="setup-summary"></div></section>'
    const holder=document.getElementById('setup-summary')
    for(const id of Object.keys(CourtCostumes)){
     holder.innerHTML+='<div class="setup-ruler-portrait" style="width:'+width+'px;height:'+height+'px">'+GamePortraits.html(id,'',{size:'detail',enthroned:true})+'</div>'
    }
    return await Promise.all([...holder.querySelectorAll('img')].map(async img=>{
     img.loading='eager'
     await img.decode()
     const css=getComputedStyle(img),rect=img.getBoundingClientRect()
     // Bounds of the square remaining inside an object-fit:cover viewport.
     const horizontal=img.src.includes('/ceremony/')?.97:.68
     const fits=css.objectFit==='contain'||(rect.width/rect.height>=horizontal&&rect.height/rect.width>=.76)
     return [css.objectPosition,css.objectFit,fits&&rect.y>=img.parentElement.getBoundingClientRect().y-.5]
    }))
   },[width,height])
   for(const [pos,fit,top] of results)assert(top&&(pos.endsWith(' 0%')||pos.endsWith(' 0px'))&&['contain','cover'].includes(fit),JSON.stringify({pos,fit,top}))
  }
  for(let i=0;i<files.length;i+=48){
   await page.evaluate(async rows=>Promise.all(rows.map(async ([file,,,,,,,,,side])=>{
    let img=new Image();img.src='/assets/'+file;await img.decode()
    if(img.naturalWidth!==side||img.naturalHeight!==side)throw Error(file)
   })),files.slice(i,i+48))
  }
  assert.deepEqual(errors,[])
  console.log(files.length+' static images decoded. 15 generated officer frames and all 51 inspector cases kept the board inside the frame.')
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
