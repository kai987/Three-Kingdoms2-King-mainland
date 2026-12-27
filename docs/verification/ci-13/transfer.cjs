// Run from the candidate checkout root. No save bytes written to disk.
const {chromium}=require(process.cwd()+'/tools/browser-tests/node_modules/@playwright/test');
const {execFileSync}=require('node:child_process');
const assert=require('node:assert/strict');
const crypto=require('node:crypto');
(async()=>{
 const expected=JSON.parse(execFileSync('python3',['-B','tests/browser_deployment_fixture.py'],{encoding:'utf8',maxBuffer:16*1024*1024}))[0].save;
 const raw=JSON.stringify(expected);
 const {readSave}=await import(require('node:url').pathToFileURL(process.cwd()+'/tests/browser_snapshot.mjs'));
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  const page=await browser.newPage();
  await page.evaluate(raw=>{window.fetch=async path=>{if(path!=='/api/save')throw Error(path);return new Response(raw);};},raw);
  const samples=[[],[]];
  for(let n=-2;n<12;n++)for(const i of n%2?[1,0]:[0,1]){
   const t=performance.now();
   const result=i?await readSave(page):await page.evaluate(async()=>{const r=await fetch('/api/save');if(!r.ok)throw Error('save');return r.json();});
   const ms=performance.now()-t;
   assert.deepStrictEqual(result,expected);
   if(n>=0)samples[i].push(Number(ms.toFixed(3)));
  }
  console.log(JSON.stringify({bytes:Buffer.byteLength(raw),sha256:crypto.createHash('sha256').update(raw).digest('hex'),chromium:browser.version(),object_ms:samples[0],text_ms:samples[1]},null,2));
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,200));process.exitCode=1});
