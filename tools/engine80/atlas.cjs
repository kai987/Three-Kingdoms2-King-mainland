// Run the WebKit scene independently, correlating browser events with actual server GETs.
// The original scene assertion remains in place and a failure is retained as evidence.
'use strict';
const {spawnSync}=require('node:child_process'),fs=require('node:fs'),assert=require('node:assert/strict');
const script=fs.readFileSync('tools/gl61/scenes.cjs','utf8')
 .replace('await test(chromium,false);await test(chromium,true);','')
 .replace('await test(chromium,true,true);','')
 .replace('overviews.push(path);',`{overviews.push(path);
  (row.responses??=[]).push({path,type:r.request().resourceType(),sw:r.fromServiceWorker(),status:r.status(),time:Date.now()});}`)
 .replace('row.overviews=overviews;',`row.overviews=overviews;row.resources=await page.evaluate(()=>performance.getEntriesByType('resource').filter(e=>e.name.includes('expanded.webp')).map(e=>[e.name,e.transferSize,e.initiatorType,e.startTime]));`);
const root=process.argv[2],port=process.argv[3];
for(const arm of ['control','new']){
 const path=root+'/atlas-'+arm+'.json';
 const result=spawnSync(process.execPath,['-e',script,'scenes','http://127.0.0.1:'+port+'/'+arm+'/',path],
   {cwd:'tools/engine80',encoding:'utf8'});
 if(!fs.existsSync(path))throw Error(result.stderr);
 const data=JSON.parse(fs.readFileSync(path));
 data.exit=result.status;
 if(result.status)data.error=result.stderr.split('\n').slice(0,4);
 fs.writeFileSync(path,JSON.stringify(data,null,2)+'\n');
 const r=data.results[0];
 assert.deepEqual(data.errors,[]);assert.equal(r.tap,'henan');
 console.log(arm,r.responses,r.resources);
}
