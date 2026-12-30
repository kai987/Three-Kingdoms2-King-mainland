'use strict';
const {run,assert,fs,frame}=require('../../docs/verification/map-400/browser.cjs');
const url='http://127.0.0.1:'+(process.env.PORT||8976)+'/Three-Kingdoms2-King-mainland/';
const cast=require('./cast.json'),before=process.argv.includes('--before'),touch=process.argv.includes('--touch');
const base='build/m507/'+(before?'before':touch?'touch':'after');
assert.equal(cast.length,30);
assert.equal(cast.filter(x=>!x[4]).length,24);
run(async b=>{
 const page=await b.newPage({viewport:touch?{width:880,height:430}:{width:1430,height:900},reducedMotion:'reduce',isMobile:touch,hasTouch:touch});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.addInitScript(lang=>localStorage.setItem('three-kingdoms-language',lang),touch?'ja':'zh-Hant');
 await page.goto(url+'#red-fleet');
 await page.locator('#game-loading-start').click({timeout:120000});
 await page.waitForSelector('[data-chapter]',{state:'attached'});
 const rows=['world\tscenario\ttitle\texpected\tleader\tfiction\tchecked\tpreview\tcapital\tfocus\tmatch'];
 for(const world of [false,true]){
  const toggle=page.locator('#full-world');
  if(await toggle.isChecked()!==world)await toggle.evaluate(n=>n.click());
  for(const [id,title,lead,ruler,fiction] of cast){
   const node=page.locator('[data-chapter="'+id+'"]');
   if(touch)await node.tap({timeout:5500});
   else await node.click({timeout:5500});
   await page.evaluate(frame);
   const v=await page.evaluate(id=>{
    const p=setupPreview;
    const f=p.factions.find(x=>x.id===id);
    return [document.querySelector('#scenario').value,document.querySelector('[name=faction]:checked').value,p.faction,f?.city,p.focus,document.querySelector('#full-world').checked];
   },lead);
   const ok=v[0]===id&&v[1]===lead&&v[2]===lead&&v[3]&&v[3]===v[4]&&v[5]===world;
   rows.push([+world,id,title,lead,ruler,+fiction,...v.slice(1,5),+!!ok].join('\t'));
   fs.writeFileSync(base+'.tsv',rows.join('\n')+'\n');
   if(!before&&!touch&&!world&&['mainland208-10','mainland211-07-tongguan'].includes(id))await page.screenshot({path:base+'-'+id+'.jpg',quality:89});
  }
 }
 const result=rows.slice(1).filter(row=>row.endsWith('\t0'));
 console.log(rows.length-1,'clicks, mismatches',result.length,'including IF',result.filter(r=>r.split('\t')[5]==='1').length);
 if(!before){
  assert.deepEqual(result,[]);
  const id=await page.evaluate(()=>{
   const input=[...document.querySelectorAll('input[name=faction]')].find(n=>n.value==='wu');
   input.click();return input.value;
  });
  await page.locator('#full-world').evaluate(n=>n.click());
  assert.equal(await page.evaluate(()=>setupPreview.faction),id);
  console.log('Manual choice preserved across world switch',id);
  const active=page.locator('[data-chapter="mainland279-11"]');
  if(touch)await active.tap();else await active.click();
  await page.evaluate(frame);
  assert.deepEqual(await page.evaluate(()=>[document.querySelector('[name=faction]:checked').value,setupPreview.faction]),['wei','wei']);
  console.log('Selecting the active chapter again restores its opening lead');
 }
 assert.deepEqual(errors,[]);await page.close();
}).catch(e=>{console.error(e);process.exitCode=1});
