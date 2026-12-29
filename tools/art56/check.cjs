const {chromium}=require('../browser-tests/node_modules/playwright')
const fs=require('fs'),assert=require('node:assert/strict'),path=require('node:path')
const {pathToFileURL}=require('node:url')
const {b,d,get,rows,sha}=require('./plan.cjs')
const out='build/art31/local/officers56/',site=out+'game'
const picks=get(d+'chosen')
const css=Array.from(fs.readFileSync(site+'/index.html','utf8').matchAll(/rel="stylesheet" href="\/?([\w-]+)\.css(?:\?[^"]*)?"/g),m=>m[1])
async function gallery(page,url){
 await page.goto(url)
 const counts=await page.evaluate(async()=>{
  const sizes=new Set(),files=new Set()
  for(;;){
   const imgs=Array.from(document.images)
   await Promise.all(imgs.map(img=>img.decode()))
   for(const img of imgs){
    if(img.naturalWidth!==274||img.naturalHeight!==274||img.width!==img.height)throw Error(img.src)
    sizes.add(img.width);files.add(img.src)
   }
   const next=document.getElementById('next')
   if(next.disabled)break
   next.click()
  }
  return [files.size,...sizes]
 })
 assert.deepEqual(counts,[3136,160])
 await page.selectOption('#drift','1')
 assert.match(await page.locator('#total').innerText(),/^310 /)
 await page.selectOption('#drift','')
 await page.selectOption('#type','kin')
 await page.selectOption('#sex','1')
 assert.match(await page.locator('#total').innerText(),/^164 /)
 await page.fill('#q','kin-360')
 await page.selectOption('#size','274')
 for(const width of [1440,390]){
  await page.setViewportSize({width,height:900})
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&document.querySelectorAll('article').length===1))
 }
 console.log(url,counts)
}
async function run(){
 for(const [id,r] of Object.entries(rows)){
  for(const [dir,h] of [['old/'+id+'.webp',r.h],['new/'+id+'.webp',picks[id].sha],[r.path,picks[id].sha]])
   assert.equal(sha(fs.readFileSync(out+dir)),h,id)
 }
 assert(css.includes('portraits'))
 const browser=await chromium.launch({channel:'chromium'})
 try{
  const page=await browser.newPage({viewport:{width:1440,height:900}})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await gallery(page,pathToFileURL(out+'index.html').href)
  for(const url of process.argv.slice(2)){
   await page.setViewportSize({width:1440,height:900})
   await gallery(page,url)
  }
  await page.route('**/*',r=>{
   const p=new URL(r.request().url()).pathname
   if(p==='/')return r.fulfill({contentType:'text/html',body:'<!doctype html><meta charset="utf-8">'+
    css.map(x=>'<link rel="stylesheet" href="/'+x+'.css">').join('')+
    ['court-rulers','officer-paintings','portraits'].map(x=>'<script src="/'+x+'.js"></script>').join('')+'<main id="strategy"></main>'})
   const file=path.join(site,p)
   return fs.existsSync(file)?r.fulfill({path:file}):r.abort()
  })
  await page.goto('http://portrait.test/')
  const expected=Object.entries(rows).map(([portrait,r],n)=>({portrait,path:r.path.slice(4),id:'clerk-'+String(n+1).padStart(6,'0')}))
  let total=0
  for(let start=0;start<expected.length;start+=98){
   const sample=expected.slice(start,start+98)
   total+=await page.evaluate(async people=>{
    GamePortraits.registerGenerated({people})
    document.querySelector('main').innerHTML=people.map(({portrait,id})=>
     '<div class="family-child">'+GamePortraits.civilHtml(portrait,'文吏')+'</div>'+
     '<div class="event-person">'+GamePortraits.civilHtml(portrait,'文吏',{className:'event-staff-face'})+'</div>'+
     ['roster','library','detail','duel','battle'].map(size=>GamePortraits.html(id,'文吏',{size})).join('')).join('')
    const imgs=[...document.images]
    for(const img of imgs)img.loading='eager'
    await Promise.all(imgs.map(i=>i.decode()))
    imgs.forEach((i,j)=>{
     if(i.naturalWidth!==274||i.naturalHeight!==274||new URL(i.src).pathname!==people[Math.floor(j/7)].path)throw Error(i.src+' '+people[Math.floor(j/7)].path)
    })
    return imgs.length
   },sample)
   for(const width of [1440,390]){
    await page.setViewportSize({width,height:900})
    const info=await page.evaluate(()=>[...new Set([...document.images].map(i=>[i.width,i.height].join('x')))])
    if(!start)console.log(width,info)
    assert(info.every(s=>{const [x,y]=s.split('x');return x===y&&+x>0}))
    if([0,98,1274].includes(start))await page.screenshot({path:b+'frames-'+start+'-'+width+'.png'})
   }
  }
  assert.equal(total,1568*7)
  assert.deepEqual(errors,[])
  console.log('Rendered',total,'game slots at two viewport widths')
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
