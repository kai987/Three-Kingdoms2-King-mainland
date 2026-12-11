// Charge the raw Rust execution separately from pack/copy/parse/free.
import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
const root=new URL('../../../',import.meta.url);
const {chromium}=createRequire(new URL('tools/browser-tests/package.json',root))('playwright');
const [url,file,out]=process.argv.slice(2);
if(new URL(url).hostname!=='127.0.0.1')throw Error('Local diagnostics only');
const browser=await chromium.launch({channel:'chromium'});
try{
 const page=await browser.newPage();
 await page.route('**/march-abi.js*',async route=>{
   const res=await route.fetch(),src=await res.text();
   const a='output=api.march_call(input,bytes.length);length=api.march_result_len();';
   if(!src.includes(a))throw Error('ABI marker');
   await route.fulfill({response:res,body:src.replace(a,`
     const t=performance.now();output=api.march_call(input,bytes.length);const elapsed=performance.now()-t;
     length=api.march_result_len();
     if(self.kernel && request.includes('"faction_recovery_v1"')){
       const action=JSON.parse(request).action, row=self.kernel[action]??=[0,0,0,0];
       row[0]++;row[1]+=elapsed;row[2]+=bytes.length;row[3]+=length;
     }`)});
 });
 await page.goto(url);await page.locator('#game-loading-start').click({timeout:180000});
 await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
 const worker=page.workers().at(-1), save=await readFile(file,'utf8'), samples=[];
 for(let i=0;i<3;i++){
   if(!await page.evaluate(s=>loadSave(s),save))throw Error('restore');
   await worker.evaluate(()=>{self.kernel={};});
   if(!await page.evaluate(()=>command('observe_turn')))throw Error('turn');
   samples.push({ops:await worker.evaluate(()=>self.kernel),save:await page.evaluate(async()=>(await request('/api/save')).checksum)});
 }
 await writeFile(out,JSON.stringify({browser:browser.version(),samples})+'\n');
}finally{await browser.close();}
