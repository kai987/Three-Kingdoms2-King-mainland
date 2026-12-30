// Verify that the review pages also work when opened directly from disk.
const {chromium}=require('../browser-tests/node_modules/playwright')
const assert=require('node:assert/strict'),path=require('node:path'),{pathToFileURL}=require('node:url')
const gallery=file=>pathToFileURL(path.resolve('docs/verification/art31/',file+'.html')).href
async function run(){
 const browser=await chromium.launch({channel:'chromium'})
 try{
  const page=await browser.newPage()
  const errors=[]
  page.on('pageerror',err=>errors.push(String(err)))
  await page.goto(gallery('gallery'))
  const stats=await page.evaluate(async()=>{
   const menu=document.querySelector('select'),seen=new Set()
   document.querySelector('#angles').click()
   for(let i=0;i<menu.length;i++){
    menu.selectedIndex=i
    menu.dispatchEvent(new Event('change'))
    const imgs=[...document.images]
    if(imgs.length!==(i<62?20:i===62?10:38))throw Error(menu.value)
    await Promise.all(imgs.map(async img=>{
     await img.decode()
     if(img.naturalWidth!==img.naturalHeight)throw Error(img.src)
     seen.add(img.src)
    }))
   }
   menu.selectedIndex=1
   menu.dispatchEvent(new Event('change'))
   document.querySelector('#compare').click()
   const pair=[...document.images]
   await Promise.all(pair.map(img=>img.decode()))
   if(pair.length!==25||pair.some(img=>img.naturalWidth!==274||img.width!==pair[0].width)){
    throw Error('Home and regional busts must be the same size')
   }
   return [menu.length,seen.size]
  })
  assert.deepEqual(stats,[64,1288])
  await page.goto(gallery('gallery')+'?compare=1#zhouhu')
  assert.equal(await page.locator('select').inputValue(),'zhouhu')
  assert.equal(await page.locator('figure').count(),25)
  await page.goto(gallery('covers'))
  const covers=await page.evaluate(()=>document.querySelectorAll('section article,section figure').length)
  assert.equal(covers,61)
  assert.deepEqual(errors,[])
  console.log(stats[0]+' groups and '+stats[1]+' game portraits. Cover review entries: '+covers)
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
