// Measure inner image boxes with the actual style cascade. No screenshot-only overrides.
const {chromium}=require('../browser-tests/node_modules/playwright')
const fs=require('node:fs'),assert=require('node:assert/strict')
const {pathToFileURL}=require('node:url')
const css=Array.from(fs.readFileSync('game/index.html','utf8').matchAll(/rel="stylesheet" href="\/([\w-]+\.css)"/g),m=>m[1])
async function run(){
 const browser=await chromium.launch({channel:'chromium'})
 try{
  const page=await browser.newPage()
  const url=f=>pathToFileURL('game/'+f).href
  await page.goto(url('portraits.css'))
  await page.setContent('<!doctype html>'+css.map(f=>'<link rel="stylesheet" href="'+url(f)+'">').join('')+
   ['court-rulers','officer-paintings','portraits'].map(f=>'<script src="'+url(f+'.js')+'"></script>').join('')+'<main id="samples"></main>')
  await page.evaluate(()=>{
   const api=GamePortraits, clerk='clerk-000001', id='san14-candidate-0521'
   api.registerGenerated({people:[{id:clerk,portrait:'clerk-01'}]})
   const face=(size='roster',who=id)=>api.html(who,'文吏',{size})
   const both=['clerk-01','local-ito-2']
   const cards=className=>both.map(key=>api.civilHtml(key,'文吏',{className})).join('')
   const card=cards()
   const boxes={
    faction:'<div class="faction-ruler-identity">'+face()+'</div>',
    battle:'<div class="battle-army-menu"><div class="unit">'+face('battle')+'</div></div>',
    city:'<div class="city-roster-list">'+face()+'</div>',
    roster:face()+face('roster',clerk),library:face('library')+face('library',clerk),
    visitor:'<div class="facility-visitor">'+face()+'</div>',
    duel:face('duel')+face('duel',clerk), detail:face('detail')+face('detail',clerk),
    recruit:card,dialogue:'<div class="dialogue-face">'+face('battle')+card+'</div>',
    compact:'<div class="dialogue-compact"><div class="dialogue-face">'+face('battle')+card+'</div></div>',
    event:'<div class="event-person">'+face('duel')+cards('event-staff-face')+'</div>',
    family:'<div id="strategy"><div class="family-child">'+card+'</div></div>',
    ceremony:'<div class="court-dress">'+api.html('historical-han-ling','漢',{size:'detail',enthroned:true})+'</div>',
   }
   document.querySelector('#samples').innerHTML=Object.entries(boxes).map(([id,html])=>'<div data-box="'+id+'">'+html+'</div>').join('')
   for(const img of document.images){img.loading='eager';img.src=new URL(img.getAttribute('src').slice(1),location.href)}
  })
  for(const width of [1440,390]){
   await page.setViewportSize({width,height:900})
   const result=await page.evaluate(async()=>{
    await Promise.all(Array.from(document.images,img=>img.decode()))
    for (const img of document.querySelectorAll('[data-civil-portrait]')){
     if(img.width!==img.height||img.naturalWidth!==img.naturalHeight)throw Error([img.closest("[data-box]").dataset.box,img.width,img.height,getComputedStyle(img).objectFit,img.outerHTML].join(" "))
    }
    return Object.fromEntries(Array.from(document.querySelectorAll('[data-box]'),el=>[el.dataset.box,
     Array.from(el.querySelectorAll('img'),img=>[img.width,img.height])]))
   })
   console.log(width,JSON.stringify(result))
   for (const key of ['recruit','dialogue','compact','event','family']){
    const [home,rim]=result[key].slice(-2)
    assert.deepEqual(home,rim)
    assert.equal(rim[0],rim[1])
   }
   assert.deepEqual(result.detail,width>600?[[160,160],[160,160]]:[[120,120],[120,120]])
  }
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
