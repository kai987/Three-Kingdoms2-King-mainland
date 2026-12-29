// Review the built files with the same event image element, CSS and asset lookup as the game.
'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const rows=require('./scope.json');
const {sceneAsset,sceneForEvent}=require('../../game/events.js');
const current=process.argv.includes('--art47');
const version=current?'art47':'art40';
const out='docs/verification/'+version+'/';
const {rim}=current?require('../art47/board.cjs'):require('./regalia.cjs');
const {boards}=current?require('../art47/strings.cjs'):require('./regalia.cjs');
// Map both ends of each silk back into the standard event image.
const threads=new Map();
if(current){
  const csv=name=>fs.readFileSync(out+name+'.csv','utf8').trim().split('\n').slice(1).map(s=>s.split(','));
  for(const [id,,,u,v,p,q] of csv('threads')){
    const [x,y,w]=id==='record-007'?[674,148]:boards[id].crop;
    const sx=w?w/1024:248/1140,sy=w?w/1024:231/1060;
    if(!threads.has(id))threads.set(id,[]);
    for(const [a,b] of [[u,v],[p,q]])threads.get(id).push([x+a*sx,y+b*sy]);
  }
  threads.set('ganlu',csv('ganlu').flatMap(([,,u,v,,,,,p,q])=>
    [[u,v],[p,q]].map(([a,b])=>[1237+a*.435,22+b*366/840])));
  assert.equal(threads.size,12);
  for(const ends of threads.values())assert.equal(ends.length,48);
}
// Always include all four moving corners, even when the new mount raises a board.
function checkBoard(id,[left,top,right,bottom]){
  for(const [x,y] of threads.get(id)||[])
    assert(x>=left+2&&x<=right-2&&y>=top+2&&y<=bottom-2,id+' strand cropped');
  const b=boards[id];
  if(!b)return;
  const [x,y,w]=b.crop;
  for(const s of [-1,1])for(const [u,v] of rim(b,s)){
    const px=x+u*w/512,py=y+v*w/512;
    assert(px>=left+2&&px<=right-2&&py>=top+2&&py<=bottom-2,id+' board cropped');
  }
}
const build='build/'+version+'/site/';
const testGallery=async(page,url)=>{
  await page.goto(url);
  assert.equal(await page.locator('main article').count(),110);
  for(const [group,count] of [['weapons',2],['crowns',12]]){
    await page.locator('#'+group).click();
    assert.equal(await page.locator('main article:visible img').count(),2*count);
  }
  await page.locator('#heroes').click();
  assert.equal(await page.locator('main article:visible img').count(),6);
  await page.locator('main article:visible button').first().click();
  for(const dir of ['before','draft','now']){
    assert.equal(await page.locator('dialog img').getAttribute('src'),dir+'/baima.webp');
    await page.locator('#toggle').click();
  }
  await page.locator('#close').click();
  await page.locator('#reported').click();
  assert.equal(await page.locator('main article:visible').count(),7);
  assert.equal(await page.locator('main article:visible img[src^="draft/"]').count(),7);
  await page.locator('#fixes').click();
  assert.equal(await page.locator('main article:visible').count(),25);
  assert.equal(await page.locator('main article:visible img[src^="draft/"]').count(),19);
  await page.locator('#special').click();
  assert.equal(await page.locator('main article:visible').count(),15);
  await page.locator('select').selectOption('compare');
  assert.equal(await page.locator('main article:visible img').count(),30);
  for(const query of ['刘备成都','劉備成都','record-154']){
    await page.locator('input').fill(query);
    assert.equal(await page.locator('main article:visible').count(),1);
  }
  await page.locator('main article:visible button').first().click();
  const art=page.locator('dialog img');
  assert.equal(await art.getAttribute('src'),'before/record-154.webp');
  await page.locator('#toggle').click();
  assert.equal(await art.getAttribute('src'),'now/record-154.webp');
  await art.evaluate(el=>el.decode());
  await page.locator('#close').click();
  await page.locator('input').fill('');
  await page.locator('#all').click();
  await page.locator('main article button').first().click();
  await page.keyboard.press('ArrowLeft');
  assert.equal(await art.getAttribute('src'),'before/'+rows.at(-1).id+'.webp');
  assert.match(await page.locator('dialog strong').innerText(),/旧版原图/);
  await page.locator('#toggle').click();
  assert.equal(await art.getAttribute('src'),'now/ganlu.webp');
  assert.match(await page.locator('dialog strong').innerText(),/十二旒修订/);
  assert.equal(await page.locator('#large').getAttribute('href'),'4k/ganlu.webp');
  await art.evaluate(el=>el.decode());
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('Escape');
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
};
async function checkOriginalGallery(page){
    const file=pathToFileURL('build/art31/local/covers40/index.html').href;
    await testGallery(page,file);
    const width=390;
    await page.setViewportSize({width,height:844});
    await testGallery(page,process.argv[2]||file);
    console.log('Gallery filters, search, comparison, fullscreen dialog and keyboard passed at 1280 and 390');
    const sizes=await page.evaluate(async ({items,base})=>{
      const sizes=[];
      for(const {id} of items)for(const dir of ['before','now','4k']){
        const img=new Image();
        img.src=new URL(dir+'/'+id+'.webp',base);
        await img.decode();
        sizes.push([img.naturalWidth,img.naturalHeight]);
      }
      return sizes;
    },{items:rows,base:page.url()});
    for(const [i,[w,h]] of sizes.entries()){
      if(i%3===2)assert.deepEqual([w,h],[3840,2160]);
      if(i%3===1)assert.deepEqual([w,h],[1672,941]);
    }
    await page.evaluate(async items=>{
      for(const {id} of items){
        const img=new Image();
        img.src='draft/'+id+'.webp';
        await img.decode();
        if(img.naturalWidth<1671)throw new Error(id);
      }
    },rows.filter(r=>r.hero||(r.revision&&!r.attireOnly)));
    console.log(sizes.length+21,'gallery images decoded');
}
// A crop can include the entire seal while the title covers it. Load the
// shipped title component and theme, selecting just this entry for review.
async function checkDidaoTitle(page){
  const styles=fs.readFileSync(build+'index.html','utf8').match(/<link [^>]*rel="stylesheet"[^>]*>/g);
  assert(styles.some(s=>s.includes('court.css')));
  const fixture='build/'+version+'/didao.html';
  fs.writeFileSync(fixture,'<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><base href="site/">'+
    styles.join('')+'<body><script src="loading-cover.js"></script></body></html>');
  await page.goto(pathToFileURL(fixture).href);
  await page.evaluate(async()=>{
    const art=GameLoadingCover.episodeArts({id:'mainland249-01'}).find(r=>r.key==='record-179');
    const img=document.querySelector('.cover-painting');
    img.classList.add('history-slide');
    img.src=art.url;
    await img.decode();
    document.querySelector('.loading-cover-scenario').textContent=art.title[0];
    await document.fonts.ready;
  });
  for(const [width,height] of [[360,640],[390,844],[768,1024],[844,390],[1024,768],[1280,720]]){
    await page.setViewportSize({width,height});
    const clear=await page.evaluate(()=>{
      const img=document.querySelector('.cover-painting');
      const style=getComputedStyle(img);
      const title=document.querySelector('.loading-cover-title').getBoundingClientRect();
      return img.src.endsWith('record-179.webp')&&title.height>0&&
        (innerWidth>innerHeight||img.clientHeight-parseFloat(style.paddingBottom)<=title.top+1);
    });
    assert(clear,'Didao title overlaps painting at '+width);
    if(width===390||width===1280)await page.screenshot({path:out+'didao-title-'+width+'.jpg',quality:91});
  }
  console.log('Didao title checked at six sizes');
}
async function run(){
  const browser=await chromium.launch();
  try{
    const page=await browser.newPage({reducedMotion:'reduce'});
    const errors=[];
    page.on('pageerror',e=>errors.push(String(e)));
    if(!current)await checkOriginalGallery(page);
    const paths=rows.flatMap(r=>[r.target,r.large,r.fallback].filter(Boolean)).concat('game/assets/court/red-cliffs.webp');
    for(const path of paths){
      const dest=build+path.slice(5);
      assert(fs.readFileSync(path).equals(fs.readFileSync(dest)),dest);
    }
    console.log(paths.length,'Web build files byte-identical');
    const html='build/'+version+'/frames.html';
    // Visible features in standard-image coordinates.
    const events=[
      ...(current?[
        ['arc_regent','record-155',[871,60,1425,549]],
        // Zhang Ni, Jiang Wei's plume, the horse's muzzle and Li Jian's hat.
        ['arc_jdidao','record-179',[330,70,1560,925]]
      ]:[]),
      ['arc_zhoumu','record-004',[680,160,1424,438]],
      ['arc_wei','record-062',[768,144,987,316]],
      ['arc_ganlu','ganlu',[550,120,1638,645]],
      ['arc_han','record-154',[850,115,1019,255]],
      ['arc_wu','record-163',[940,95,1108,228]],
      ['arc_jin','record-188',[1220,150,1422,315]],
      ['arc_xiyu','record-201',[660,375,1290,645]],
      ['arc_lubu','record-012',[690,208,1450,814]],
      ['arc_jlongxi','record-169',[640,15,922,430]],
      ['gaopingling','249-01',[248,180,1300,762]],
      ['tongguan','211-07-tongguan',[420,235,1440,480]],
      ['longzhong','207-09',[795,154,1486,563]],
      ['arc_longzhong','longzhong',[700,106,1485,585]],
      ['arc_baidi','record-064',[405,166,1285,644]],
      ['memorial','227-02',[530,100,1470,572]],
      ['nanzhong','225-07',[632,110,1220,628]]
    ];
    const report=[];
    for(const [suffix,id,box] of events){
      const kind='historical_'+suffix,scene=sceneForEvent({kind}),src=sceneAsset(scene);
      assert.equal(src,'/assets/loading/history/'+id+'.webp');
      const title=rows.find(r=>r.id===id).title;
      fs.writeFileSync(html,`<!doctype html><meta charset="utf-8"><style>*{box-sizing:border-box}body{margin:0}</style>
        <link rel="stylesheet" href="site/events.css"><dialog id="event-dialog" open>
        <div data-event-root data-event-kind="${kind}">
        <header class="event-heading"><h2>${title}</h2></header>
        <div class="event-art event-art-scene"><div class="event-panorama"><img class="event-scene" data-event-scene="${scene}" src="site${src}"></div>
        <div class="event-overlay"><div class="event-copy"><div class="event-description"><p class="event-facts">${title}</p></div></div></div>
        </div><footer class="event-footer"><button>看全圖</button></footer></div></dialog>`);
      await page.goto(pathToFileURL(html).href);
      await page.locator('.event-scene').evaluate(img=>img.decode());
      for(const [width,height] of [[1440,900],[1024,768],[390,844],[844,390]]){
        await page.setViewportSize({width,height});
        const frame=await page.locator('.event-scene').evaluate(img=>{
          const [x,y]=getComputedStyle(img).objectPosition.split(' ').map(z=>parseFloat(z)/100);
          const rect=img.getBoundingClientRect();
          if(getComputedStyle(img).objectFit==='contain'){
            const caption=document.querySelector('.event-overlay').getBoundingClientRect();
            if(!rect.height||rect.width<160||(caption.left<rect.right-1&&caption.top<rect.bottom-1))throw Error('Obscured event painting');
            return [0,0,img.naturalWidth,img.naturalHeight];
          }
          const s=Math.max(img.width/img.naturalWidth,img.height/img.naturalHeight);
          const w=img.width/s,h=img.height/s;
          const left=(img.naturalWidth-w)*x,top=(img.naturalHeight-h)*y;
          const overlay=document.querySelector('.event-overlay').getBoundingClientRect().top;
          const unobscured=Math.min(h,(overlay-img.getBoundingClientRect().top)/s);
          return [left,top,left+w,top+unobscured].map(Math.round);
        });
        const [l,t,r,b]=frame;
        checkBoard(id,frame);
        report.push([scene,width,height,...frame].join(','));
        assert(l<=box[0] && t<=box[1] && r>=box[2] && b>=box[3],scene+' '+width+' '+frame);
        if((width===390||width===1440)&&(!current||['arc_regent','arc_jdidao','arc_wei','arc_wu','arc_ganlu','arc_han','arc_jin','arc_zhoumu'].includes(suffix)))
          await page.locator('.event-panorama').screenshot({path:out+suffix.replace(/^arc_/,'')+'-'+width+'.jpg',quality:93});
      }
      await page.locator('.event-facts').evaluate(p=>{
        p.classList.add('dialogue-exchange');
        p.textContent=p.textContent.repeat(100);
      });
      for(const [width,height] of [[390,844],[844,390],[1440,900],[720,600]]){
        await page.setViewportSize({width,height});
        const fits=await page.locator('.event-overlay').evaluate(el=>{
          const caption=el.getBoundingClientRect();
          const art=document.querySelector('.event-scene');
          const frame=art.getBoundingClientRect();
          const footer=document.querySelector('.event-footer').getBoundingClientRect();
          el.scrollTop=el.scrollHeight;
          return frame.height>90 && (frame.width<=2.4*frame.height || getComputedStyle(art).objectFit==='contain') &&
            el.scrollTop>0 && caption.bottom<=footer.top+1 && footer.bottom<=innerHeight;
        });
        assert(fits,'long event text '+scene+' '+width);
      }
    }
    fs.writeFileSync(out+'frames.csv','scene,width,height,left,top,right,visible_bottom\n'+report.join('\n')+'\n');
    const slides=[];
    for(const [id,box] of [
      ...(current?[['191-10',[517,72,1607,740]]]:[]),
      ['record-007',[769,179,859,268]],['record-134',[376,114,1635,570]],['record-068',[1032,38,1390,313]],
      ['record-106',[1056,227,1172,336]],['record-143',[1290,40,1444,211]],
      ['spring-town',[1385,111,1555,267]],
      ['baima',[580,8,1630,616]],['changban',[364,26,1648,615]],
      ['record-020',[1287,50,1468,210]],...events.filter(e=>e[0]!=='arc_xiyu').map(e=>e.slice(1)),
      ['198-03',[745,25,1120,472]],['234-02',[560,90,895,550]],['235-01',[685,85,999,408]],
      ['red-fleet',[860,195,1380,445]]
    ]){
      const item=rows.find(r=>r.id===id);
      for(const src of [item.target,item.large]){
        fs.writeFileSync(html,`<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="site/loading-cover.css">
          <div id="game-loading-cover" data-motion="still" data-cover="river"><img class="cover-painting history-slide" src="site/${src.slice(5)}"></div>`);
        await page.goto(pathToFileURL(html).href);
        const image=page.locator('.cover-painting');
        await image.evaluate(img=>img.decode());
        for(const [width,height] of [[390,844],[1280,720],[2560,1080],[3440,1440]]){
          await page.setViewportSize({width,height});
          const [l,t,r,b]=await image.evaluate(img=>{
            const style=getComputedStyle(img);
            const [x,y]=style.objectPosition.split(' ').map(z=>parseFloat(z)/100);
            const w=img.clientWidth-parseFloat(style.paddingLeft)-parseFloat(style.paddingRight);
            const h=img.clientHeight-parseFloat(style.paddingTop)-parseFloat(style.paddingBottom);
            const scale=Math.max(w/img.naturalWidth,h/img.naturalHeight);
            const cropW=1672*w/(scale*img.naturalWidth),cropH=941*h/(scale*img.naturalHeight);
            const left=(1672-cropW)*x,top=(941-cropH)*y;
            return [left,top,left+cropW,top+cropH].map(Math.round);
          });
          assert(l<=box[0] && t<=box[1] && r>=box[2] && b>=box[3],src+' '+[width,l,t,r,b]);
          checkBoard(id,[l,t,r,b]);
          slides.push([src,width,height,l,t,r,b].join(','));
        }
      }
    }
    fs.writeFileSync(out+'slides.csv','file,width,height,left,top,right,bottom\n'+slides.join('\n')+'\n');
    console.log(slides.length,'feature crops checked in carousel');
    if(current)await checkDidaoTitle(page);
    assert.deepEqual(errors,[]);
    console.log(browser.version(),report.length,'event frames and',events.length*4,'long exchanges inspected');
  }finally{await browser.close()}
}
run().catch(err=>{console.error(err);process.exitCode=1});
