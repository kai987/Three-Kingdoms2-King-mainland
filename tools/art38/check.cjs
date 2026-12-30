const { chromium } = require('../browser-tests/node_modules/playwright')
const { pathToFileURL } = require('node:url')
const assert = require('node:assert/strict')
const file = pathToFileURL(process.cwd()+'/build/art31/local/pairs38/index.html').href
const fs = require('node:fs')
const docs = 'docs/verification/art38'
const total = require('../../docs/verification/art38/scan.json').pairs.length
async function test(){
 const browser = await chromium.launch({channel:'chromium'})
 try{
  const page = await browser.newPage({viewport:{width:1256,height:840}})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('requestfailed',r=>errors.push(r.url()))
  await page.goto(file)
  assert.deepEqual(errors,[])
  const decode=()=>page.evaluate(()=>Promise.all(Array.from(document.images,i=>i.decode())))
  const fit=()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)
  assert.equal(await page.locator('article').count(),12)
  const print=process.argv.includes('--sheets')
  if(print){
   await page.evaluate(()=>document.body.classList.add('print'))
   for(let n=0;n<4;n++){
    await page.evaluate(n=>{
     page=n
     paint()
     document.querySelector('#overview span').textContent='特别相似　·　第 '+(n+1)+' / 4 页'
    },n)
    await decode()
    await page.screenshot({path:docs+'/highlights-'+(n+1)+'.jpg',quality:95,fullPage:true})
   }
   await page.goto(file)
  }
  await decode()
  await page.screenshot({path:'build/art38/desktop.jpg',quality:94})
  for (const width of [1440,950,710,390,320]){
   await page.setViewportSize({width,height:850})
   assert(await fit())
   for(const mode of ['game','face','small']){
    await page.selectOption('#mode',mode)
    await decode()
    if(width===390)await page.screenshot({path:'build/art38/'+mode+'.jpg',quality:95})
    assert(await fit())
    assert(await page.evaluate(()=>[...document.querySelectorAll('.pic')].every(box=>{
     const rc=box.getBoundingClientRect()
     const img=box.firstElementChild.getBoundingClientRect()
     return Math.abs(rc.width-rc.height)<1&&img.width>=rc.width-1&&img.left<=rc.left+1&&img.bottom>=rc.bottom-1
    })))
   }
  }
  await page.setViewportSize({width:390,height:850})
  await page.selectOption('#mode','game')
  await page.locator('.pair').first().click()
  assert(await page.locator('dialog').isVisible())
  await page.keyboard.press('ArrowRight')
  assert.match(await page.innerText('#heading'),/#2153/)
  await page.locator('.controls button').nth(1).click()
  await decode()
  await page.screenshot({path:'build/art38/zoom.jpg',quality:94})
  await page.keyboard.press('Escape')
  await page.click('#top button:last-child')
  assert.match(await page.innerText('#count'),/13–24/)
  await page.locator('.tabs button').nth(1).click()
  assert.match(await page.innerText('#count'),/60 对/)
  for(const query of ['优禅尼主 胜利城主','马杜赖尉 呾叉始罗尉','孙坚 张杨','孙和 朱然','孫綝 孙登','孙𬘭 孙登','士廞 张昭','曹芳 孙皓','#0072']){
   await page.fill('#q',query)
   await decode()
   assert.equal(await page.locator('article').count(),1,query)
  }
  await page.fill('#q','无此人名')
  assert(await page.locator('#empty').isVisible())
  await page.click('#empty button')
  assert.match(await page.innerText('#count'),/42 对/)
  await page.locator('.tabs button').nth(2).click()
  assert.match(await page.innerText('#count'),/2592 对/)
  const result=await page.evaluate(async()=>{
   const files=new Set(),names=new Set()
   let rows=0
   for(let k=0;k<Math.ceil(shown.length/size);k++){
    page=k
    paint()
    const articles=[...document.querySelectorAll('article')]
    rows+=articles.length
    await Promise.all(articles.flatMap(a=>[...a.querySelectorAll('img')].map(async i=>{
      if(!files.has(i.src)){
        await i.decode()
        if(i.naturalWidth!==i.naturalHeight||!i.naturalWidth)throw Error(i.src)
        files.add(i.src)
      }
      names.add(i.alt)
    })))
   }
   return [files.size,rows]
  })
  assert.deepEqual(result,[1316,total])
  console.log('Local gallery, five screen sizes, three views, search and dialog OK.',result)
  assert.deepEqual(errors,[])
  if(process.argv.includes('--local')){
   await page.goto('http://127.0.0.1:18731/pairs38/')
   await decode()
   assert.equal(await page.locator('article').count(),12)
   assert.deepEqual(errors,[])
   console.log('Local HTTP gallery OK')
  }
 } finally {await browser.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1})
