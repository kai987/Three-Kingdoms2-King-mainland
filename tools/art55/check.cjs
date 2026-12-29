// Decode the real shipping images and exercise all five officer portrait slots.
const {chromium}=require('../browser-tests/node_modules/playwright')
const {pathToFileURL}=require('node:url')
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path')
const dir='build/art31/local/officers55/'
const site=dir+'game'
const base=require('../../docs/verification/art37/base.json')
const rows=Object.values(base)
async function gallery(page,url){
 await page.goto(url)
 const failures=await page.evaluate(async()=>{
  const errors=[]
  let n=0
  for(;;){
   const imgs=Array.from(document.images)
   await Promise.all(imgs.map(i=>i.decode()))
   for(const img of imgs){
    if(!img.naturalWidth||img.naturalWidth!==img.naturalHeight||img.width!==img.height)errors.push(img.src)
    if(img.src.includes('/new/'))n++
   }
   if(document.getElementById('next').disabled)break
   document.getElementById('next').click()
  }
  return {n,errors}
 })
 console.log('Gallery',url,failures)
 assert.equal(failures.errors.length,0)
 if(!process.argv.includes('--preview'))assert.equal(failures.n,166)
 await page.selectOption('#filter','cover')
 assert.equal(await page.locator('article img[src*="refs/"]').count(),7)
 await page.selectOption('#filter','age')
 await page.fill('#q','王濬')
 await page.selectOption('#scale','274')
 for(const width of [1440,390]){
  await page.setViewportSize({width,height:900})
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&document.querySelectorAll('article').length===2))
 }
}
async function pairs(page,url){
 const {review}=require('./report.cjs')
 await page.goto(new URL('pairs.html',url).href)
 const counted=await page.evaluate(async()=>{
  let total=0
  for(;;){
   const images=Array.from(document.images)
   await Promise.all(images.map(i=>i.decode()))
   total+=document.querySelectorAll('article').length
   if(document.getElementById('next').disabled)break
   document.getElementById('next').click()
  }
  return total
 })
 assert.equal(counted,review.length)
 await page.selectOption('#result','remaining')
 assert.match(await page.locator('#total').innerText(),/^1033 /)
 assert.match(await page.locator('article').first().innerText(),/#1840/)
 await page.selectOption('#result','kin')
 assert.equal(await page.locator('article').count(),2)
 await page.selectOption('#result','redraw')
 assert.equal(await page.locator('article').count(),24)
 await page.selectOption('#version','new')
 assert.equal(await page.locator('article img').count(),48)
 await page.fill('#q','荀彧')
 assert((await page.locator('article').count())>0)
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 console.log('Similarity pairs',url,counted)
}
async function main(){
 const browser=await chromium.launch({channel:'chromium'})
 try{
  const page=await browser.newPage()
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await gallery(page,pathToFileURL(dir+'index.html').href)
  for(const url of process.argv.slice(2))if(url.startsWith('http'))await gallery(page,url)
  assert.deepEqual(errors,[])
  if(process.argv.includes('--preview'))return
  await pairs(page,pathToFileURL(dir+'index.html').href)
  for(const url of process.argv.slice(2))if(url.startsWith('http'))await pairs(page,url)
  const css=Array.from(fs.readFileSync(site+'/index.html','utf8').matchAll(/rel="stylesheet" href="\/?([\w-]+)\.css(?:\?[^"]*)?"/g),m=>m[1])
  assert(css.includes('portraits'))
  await page.route('**/*',r=>{
   const p=new URL(r.request().url()).pathname
   if(p==='/')return r.fulfill({contentType:'text/html',body:'<!doctype html><meta charset="utf-8">'+
    css.map(x=>'<link rel="stylesheet" href="/'+x+'.css">').join('')+
    ['court-rulers','officer-paintings','portraits'].map(x=>'<script src="/'+x+'.js"></script>').join('')+'<main id="strategy"></main>'})
   const file=path.join(site,p)
   return fs.existsSync(file)?r.fulfill({path:file}):r.abort()
  })
  await page.goto('http://portraits.test/')
  const result=await page.evaluate(async data=>{
   const api=GamePortraits
   const sizes=['roster','library','battle','duel','detail']
   const seen=new Set()
   let count=0
   for(let i=0;i<data.length;i+=50){
    const html=[]
    for(const {key,path,group} of data.slice(i,i+50)){
     const row=api.entry(key)
     const art=group==='mainRoyal'?row.painting:row[group]||row
     if(!art||art.path!=='/'+path)throw Error('wrong lookup '+key+' '+path)
     const image=new Image()
     image.src=art.path
     await image.decode()
     if(image.naturalWidth!==art.width||image.naturalHeight!==art.height)throw Error('dimension '+key+' '+path+' '+art.width+' '+image.naturalWidth)
     seen.add(path)
     // Register the same historical reigns as the court dress regression.
     if(group==='daily'||group==='laterDaily'){
      const n=key.slice(-4)
      const special={'0032':['yuan_shu','仲',197,2],'0345':['wei','晉',265,12],'0952':['shu','漢',221,4],'0945':['shu','漢',221,4]}
      const [id,mark,year,month]=special[n]||(key.startsWith('historical')?['han','漢',184,1]:
       n.startsWith('055')||n==='0548'||n==='0578'?['wu','吳',229,4]:['wei','魏',220,10])
      api.registerReigns({factions:[{id,ruler_person_id:key,standard:[mark,year,month]}]},{year:art.from||year,month})
     }else api.registerReigns({factions:[]},null)
     for(const size of sizes){
      const rendered=api.html(key,key,{size,enthroned:group.toLowerCase().includes('royal'),year:art.from||180})
      if(!rendered.includes('src="/'+path+'"'))throw Error('unreachable '+key+' '+path)
      html.push(rendered)
     }
    }
    document.querySelector('main').innerHTML=html.join('')
    const imgs=[...document.images]
    for(const img of imgs)img.loading='eager'
    await Promise.all(imgs.map(i=>i.decode()))
    for(const img of imgs)if(img.width!==img.height||img.width===0)throw Error('frame '+[img.src,img.width,img.height])
    count+=imgs.length
   }
   return [seen.size,count]
  },rows)
  console.log('Scenes decoded, rendered frames',result)
  assert.deepEqual(result,[rows.length,rows.length*5])
  // Show age and dress pairs with the same production markup as the profile.
  const ids=[147,148,186,354,729,735,512,410,411,625,626,952,953,1206,1143,1279,665,454]
  await page.evaluate(async people=>{
   document.body.setAttribute('style','margin:0;background:#0b2220;display:block')
   document.documentElement.setAttribute('style','height:auto;overflow:visible')
   const main=document.createElement('div')
   main.id='portrait-preview'
   document.body.replaceChildren(main)
   main.setAttribute('style','display:grid;grid-template-columns:repeat(auto-fit,164px);gap:10px;justify-content:center;padding:12px;box-sizing:border-box;width:100vw;height:auto')
   main.innerHTML=people.map(({key,group,name})=>{
    const art=GamePortraits.entry(key)[group]
    return GamePortraits.html(key,name,{size:'detail',year:art?.from||180,enthroned:group.toLowerCase().includes('royal')})
   }).join('')
   for(const img of document.images)img.loading='eager'
   await Promise.all([...document.images].map(img=>img.decode()))
  },ids.map(i=>base[i]))
  for(const width of [1080,390]){
   await page.setViewportSize({width,height:680})
   const preview=page.locator('#portrait-preview')
   assert((await preview.boundingBox()).height>500)
   await preview.screenshot({path:'build/art55/frames-'+width+'.png'})
  }
  const editions=Object.values(require('../../docs/verification/art55/installed.json'))
  await page.setViewportSize({width:988,height:760})
  await page.evaluate(async cards=>{
   const main=document.querySelector('#portrait-preview')
   main.style.gridTemplateColumns='repeat(14, 58px)'
   main.innerHTML=cards.map(({key,name,group,path})=>{
    const row=GamePortraits.entry(key)
    const art=row[group]||row.painting
    const markup=GamePortraits.html(key,name,{size:'roster',year:art?.from||180})
    if(!markup.includes('src="/'+path+'"'))throw Error('roster path '+key)
    return '<div style="text-align:center">'+markup+'<div style="font:12px sans-serif;color:#e4ce9a;overflow:hidden;white-space:nowrap;text-overflow:ellipsis">'+name+'</div></div>'
   }).join('')
   for(const img of document.images)img.loading='eager'
   await Promise.all([...document.images].map(img=>img.decode()))
   if(document.images.length!==cards.length||[...document.images].some(i=>i.width!==40||i.height!==40))throw Error('native roster frames')
  },editions.map(t=>base[t.id]))
  await page.locator('#portrait-preview').screenshot({path:'build/art55/roster.png'})
  console.log('Roster thumbnails at 40 px',editions.length)
  assert.deepEqual(errors,[])
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
