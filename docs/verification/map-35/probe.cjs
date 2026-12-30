const fs=require('fs');
(async()=>{
 const browser=await require('../../../tools/browser-tests/node_modules/playwright').chromium.launch({channel:'chromium'});
 const page=await browser.newPage();
 const points=JSON.parse(fs.readFileSync('tests/browser_ui.spec.mjs','utf8').split('points:[[490,414]')[1].split('.map')[0].replace(/^,/,'[[490,414],'));
 const src='data:image/webp;base64,'+fs.readFileSync('game/assets/map-regions.webp').toString('base64');
 console.log(await page.evaluate(async({src,points})=>{
   const c=document.createElement('canvas'); c.width=5408;c.height=4096;
   const ctx=c.getContext('2d',{willReadFrequently:true});
   const im=new Image();im.src=src;await im.decode();ctx.drawImage(im,0,0);
   return [...points,[458,424],[460,442]].map(([x,y])=>{const [r,g,b]=ctx.getImageData(x*4+4,y*4+4,1,1).data;return [x,y,r,g,b,b-r,b-g].join(' ')})
 },{src,points}));
 await browser.close();
})()
