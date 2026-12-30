// Decode the real shipping images and exercise all five officer portrait slots.
const {chromium}=require('../browser-tests/node_modules/playwright')
const {pathToFileURL}=require('node:url')
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path')
const dir='build/art31/local/officers39/'
const site='build/art39/site'
const base=require('../../docs/verification/art37/base.json')
const rows=Object.values(base)
async function gallery(page,url){
 await page.goto(url)
 for(const [index,n] of [42,10,19].entries()){
  await page.locator('nav button').nth(index).click()
  assert.equal(await page.locator('article').count(),n)
  await page.evaluate(()=>Promise.all([...document.querySelectorAll('main img')].map(i=>i.decode())))
  for(const width of [1280,390]){
   await page.setViewportSize({width,height:860})
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&
    [...document.querySelectorAll('main img')].every(i=>i.width>0&&i.naturalWidth===i.naturalHeight&&Math.abs(i.width-i.height)<2)))
   if(width===1280&&url.startsWith('file:')){
    const capture=file=>page.locator('main').screenshot({path:'build/art39/'+file+'.jpg',quality:90})
    if(index!==0)await capture(index===1?'wardrobe':'crowns')
    else{
     for(let start=0;start<n;start+=12){
      await page.locator('article').evaluateAll((list,offset)=>list.forEach((a,i)=>{
       a.hidden=i<offset||i>=offset+12
      }),start)
      await capture('pairs-'+(1+start/12))
     }
     await page.locator('article').evaluateAll(list=>list.forEach(a=>a.hidden=false))
    }
   }
  }
  await page.locator('figure button').first().click()
  assert(await page.locator('dialog').isVisible())
  await page.keyboard.press('Escape')
 }
 await page.fill('#q','刘协')
 assert.equal(await page.locator('article').count(),2)
 await page.selectOption('select','40')
 assert.equal(await page.locator('main img').first().evaluate(i=>i.width),40)
 console.log('Gallery',url,'42 / 10 / 19, 1280 & 390')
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
  const ids=[4,7,11,12,1254,1258,1261,1257,1255,1259,1076,1206,352,336,126,922,1150,1127]
  await page.evaluate(async people=>{
   document.body.setAttribute('style','margin:0;background:#0b2220;display:block')
   document.documentElement.setAttribute('style','height:auto;overflow:visible')
   const main=document.createElement('div')
   main.id='portrait-preview'
   document.body.replaceChildren(main)
   main.setAttribute('style','display:grid;grid-template-columns:repeat(auto-fit,164px);gap:10px;justify-content:center;padding:12px;box-sizing:border-box;width:100vw;height:auto')
   main.innerHTML=people.map(({key,group,name})=>{
    const rank=key==='san14-candidate-0529'?239:260
    GamePortraits.registerReigns({factions:group==='daily'?[{id:'wei',ruler_person_id:key,standard:['魏',220,10]}]:[]},{year:rank,month:1})
    const art=GamePortraits.entry(key)[group]
    return GamePortraits.html(key,name,{size:'detail',year:group==='daily'?rank:art?.from||180,enthroned:group.toLowerCase().includes('royal')})
   }).join('')
   for(const [j,img] of [...document.images].entries()){
    if(img.getAttribute('src')!=='/'+people[j].path)throw Error('wrong detail costume '+people[j].key)
    img.loading='eager'
   }
   await Promise.all([...document.images].map(img=>img.decode()))
  },ids.map(i=>base[i]))
  for(const width of [1080,390]){
   await page.setViewportSize({width,height:680})
   const preview=page.locator('#portrait-preview')
   assert((await preview.boundingBox()).height>500)
   await preview.screenshot({path:'build/art39/frames-'+width+'.png'})
  }
  assert.deepEqual(errors,[])
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
