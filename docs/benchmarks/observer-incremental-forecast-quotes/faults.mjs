import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
const {chromium}=createRequire(new URL('../../../tools/browser-tests/package.json',import.meta.url))('playwright');
const [url,savePath,out]=process.argv.slice(2);
if(new URL(url).hostname!=='127.0.0.1')throw Error('local only');
const browser=await chromium.launch({channel:'chromium'});
try {
 const page=await browser.newPage(),save=await readFile(savePath,'utf8');
 await page.route('**/browser-engine-worker.js*',async route=>{
   const r=await route.fetch(),s=await r.text(),mark="booting=false;self.postMessage({type:'ready'";
   if(!s.includes(mark))throw Error('worker marker changed');
   await route.fulfill({response:r,body:s.replace(mark,"py.globals.set('_fixture_runtime',bridge);self.probe=s=>py.runPython(s);"+mark)});
 });
 await page.goto(url);await page.locator('#game-loading-start').click({timeout:180000});await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
 const worker=page.workers().at(-1);
 const py=await readFile(new URL('fault_fixture.py',import.meta.url),'utf8');
 await worker.evaluate(s=>self.probe(s),py);
 // Use the live public load once, then independent restored sessions in the worker
 // so the stale page revision cannot be reused after a deliberately direct command.
 if(!await page.evaluate(s=>loadSave(s),save))throw Error('restore');
 const cases=await worker.evaluate(()=>{
   return JSON.parse(self.probe(`original_save = _fixture_runtime.session.export_save()
cases = []
for case in ('ordinary','partial','cancel','refuse','interrupt'):
    data=json.dumps(dict(save=original_save,revision=_fixture_runtime.session.revision),ensure_ascii=False,separators=(',',':'))
    assert _fixture_runtime.dispatch_shared_bytes('/api/load','POST',data,'')['status']==200
    cases.append(run_fault(_fixture_runtime,case))
json.dumps(cases)`));
 });
 await writeFile(out,JSON.stringify({browser:browser.version(),cases})+'\n');
}finally{await browser.close();}
