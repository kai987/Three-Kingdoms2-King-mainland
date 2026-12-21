import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs';
const before=process.env.SAMPLE==='before';
test('Inspect frontier seams and domestic districts in the static campaign',async({page},info)=>{
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 if(before)for(const file of ['map-realms.js','world-chart.js']){
  await page.route('**/'+file+'*',route=>route.fulfill({path:'build/atlas-fix/base/'+file,contentType:'text/javascript'}));
 }
 await page.goto('./');
 await page.locator('#game-loading-start').click({timeout:180000});
 await page.locator('#scenario').selectOption('mainland208-10');
 await page.locator('#map-districts').click();
 const paths=page.locator('#district-layer [data-district]');
 async function checkGaps(mode){
  const file='build/atlas-fix/'+mode+'-probes.json';
  const reference=before?[]:JSON.parse(fs.readFileSync(file,'utf8'));
  const {cells,...result}=await paths.evaluateAll((nodes,reference)=>{
   const cities=new Map(setupPreview.map_cities.map(c=>[c.id,c]));
   const active=nodes.map(n=>cities.get(n.dataset.district));
   const world=GameMapExtent.world(setupPreview.world);
   const {zones,grid}=mapRealms.districts({active,position:cityPoint,world});
   // Find empty cells unreachable from the edge. Probe the actual SVG fills
   // at their centres, independently of the outline generator.
   const w=grid.width,seen=new Uint8Array(zones.length),queue=new Int32Array(zones.length);
   let end=0;
   function add(p){
    if(p>=0&&p<zones.length&&!zones[p]&&!seen[p]){seen[p]=1;queue[end++]=p;}
   }
   for(let x=0;x<w;x++){add(x);add(zones.length-w+x);}
   for(let p=0;p<zones.length;p+=w){add(p);add(p+w-1);}
   for(let j=0;j<end;j++){
    const p=queue[j];
    if(p%w)add(p-1);
    if(p%w!==w-1)add(p+1);
    add(p-w);add(p+w);
   }
   const cells=new Set(reference);
   for(let p=0;p<zones.length;p++){
    if(!seen[p]&&!zones[p])cells.add(p);
   }
   let missing=0,overlap=0;
   for(const p of cells){
    const xy=[(p%w)*2+1,Math.floor(p/w)*2+1];
    const point=new DOMPoint(...(GameMapExtent.active&&!setupPreview.full_world?GameMapExtent.fromBase(xy):xy));
    const hits=nodes.filter(node=>node.isPointInFill(point)).length;
    if(!hits)missing++;
    if(hits>1)overlap++;
   }
   return {seats:nodes.length,probes:cells.size,missing,overlap,cells:[...cells]};
  },reference);
  if(before)fs.writeFileSync(file,JSON.stringify(cells));
  console.log(result);
  expect(result.probes).toBeGreaterThan(0);
  if(!before)expect(result).toMatchObject({missing:0,overlap:0});
 }
 await expect(paths).toHaveCount(142);
 await checkGaps('core');
 async function inspect(id,dx,dy,zoom,filename){
  await page.locator('#city-jump').selectOption(id);
  await page.mouse.move(1,1);
  await page.evaluate(({id,dx,dy,zoom})=>{
   const [x,y]=cityPoint(setupPreview.map_cities.find(c=>c.id===id));
   mapNavigation.focus(x+dx,y+dy,zoom);
  },{id,dx,dy,zoom});
  await expect(page.locator('[data-district="'+id+'"]')).toHaveClass(/inspected/);
  await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
  const box=await page.locator('#world-map').boundingBox();
  await page.screenshot({path:info.outputPath(filename+'.png'),clip:{
   x:Math.round(box.x+box.width/2-282),y:Math.round(box.y+box.height/2-202),width:564,height:404
  }});
 }
 await inspect('badong',0,0,14,'core');
 await page.locator('#full-world').check();
 await expect(paths).toHaveCount(196);
 await checkGaps('full');
 await inspect('xiping',-22,5,19,'qinghai');
 await inspect('east_xianbei',-63,22,15,'north');
 await inspect('xiyu',86,8,11,'west');
 await inspect('mathura',0,0,9,'india');
 await inspect('wujun',-24,0,16,'south');
 expect(errors).toEqual([]);
});
