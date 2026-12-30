// Render every family slot with the production registry and actual game styles.
const {chromium}=require('../browser-tests/node_modules/playwright')
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const site='build/art36/site'
const css=Array.from(fs.readFileSync(site+'/index.html','utf8').matchAll(/rel="stylesheet" href="\/?([\w-]+)\.css(?:\?[^"]*)?"/g),m=>m[1])
async function run(){
 assert(css.includes('portraits'))
 const browser=await chromium.launch({channel:'chromium'})
 try{
  const page=await browser.newPage()
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.route('**/*',r=>{
   const p=new URL(r.request().url()).pathname
   if(p==='/')return r.fulfill({contentType:'text/html',body:'<!doctype html><meta charset="utf-8">'+
    css.map(x=>'<link rel="stylesheet" href="/'+x+'.css">').join('')+
    ['court-rulers','officer-paintings','portraits'].map(x=>'<script src="/'+x+'.js"></script>').join('')+'<main id="strategy"></main>'})
   const file=path.join(site,p)
   return fs.existsSync(file)?r.fulfill({path:file}):r.abort()
  })
  await page.goto('http://kin.test/')
  const count=await page.evaluate(async()=>{
   const portraits=Array.from({length:328},(_,i)=>'kin-'+(i+33))
   const people=portraits.map((portrait,i)=>({portrait,id:'clerk-'+String(i+1).padStart(6,'0')}))
   GamePortraits.registerGenerated({people})
   const all=people.map(({portrait,id})=>{
    const role=(size)=>GamePortraits.html(id,'子女',{size})
    return '<div class="family-child">'+GamePortraits.civilHtml(portrait,'子女')+'</div>'+
     '<div class="event-person">'+GamePortraits.civilHtml(portrait,'子女',{className:'event-staff-face'})+'</div>'+
     ['roster','library','detail','duel','battle'].map(role).join('')
   })
   document.querySelector('main').innerHTML=all.join('')
   const imgs=[...document.images]
   for(const img of imgs)img.loading='eager'
   await Promise.all(imgs.map(i=>i.decode()))
   if(imgs.some((i,j)=>i.naturalWidth!==274||i.naturalHeight!==274||
    !i.src.endsWith('/'+portraits[Math.floor(j/7)]+'.webp')))throw Error('portrait mismatch')
   return imgs.length
  })
  assert.equal(count,328*7)
  for(const width of [1440,390]){
   await page.setViewportSize({width,height:900})
   const info=await page.evaluate(()=>[...new Set([...document.images].map(i=>[i.width,i.height].join('x')))])
   assert(info.includes(width>600?'160x160':'120x120'))
   assert(info.every(s=>{const [x,y]=s.split('x');return x===y&&+x>0}))
   console.log(width,info)
  }
  assert.deepEqual(errors,[])
  console.log('All 328 roles, seven views each, decoded with production CSS')
  // Preserve actual card sizes and image frames in the visual review.
  for(const width of [1440,390]){
   await page.setViewportSize({width,height:900})
   await page.evaluate(async columns=>{
    const main=document.querySelector('main')
    const faces=[33,34,39,42,173,184,225,246,257,262,303,304]
    const tile=n=>GamePortraits.html('clerk-'+String(n-32).padStart(6,'0'),'子女',{size:'detail'})
    main.innerHTML='<section id="proof" style="display:grid;width:max-content;grid-template-columns:repeat('+columns+',auto)">'+faces.map(tile).join('')+'</section>'
    await Promise.all([...document.images].map(i=>i.decode()))
   },width>600?6:3)
   await page.locator('#proof').screenshot({path:'build/art36/frames-'+width+'.png'})
  }
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
