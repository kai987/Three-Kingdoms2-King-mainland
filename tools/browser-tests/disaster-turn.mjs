// Replay local static builds in one Chromium process. No account or production traffic.
import {chromium} from 'playwright';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {readFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {createHash} from 'node:crypto';

const [fixtures,...runs]=process.argv.slice(2);
if(!fixtures||!runs.length)throw Error('Expected FIXTURES_DIR TAG:VERSION:BUILD_DIR ...');
const port=Number(process.env.TK2_STATIC_TEST_PORT||18927);
const root='http://127.0.0.1:'+port+'/Three-Kingdoms2-King-mainland/';
const inputs=[['190-01','observer',3],['194-06','observer',3],['190-01','ma_teng',1]];
const chromiumProcess=await chromium.launch({channel:'chromium'});
try{
 for(const run of runs){
  const [tag,v,dir]=run.split(':');
  const server=spawn(process.execPath,['tests/browser_static_server.mjs',resolve(dir)],{
    env:{...process.env,TK2_STATIC_TEST_PORT:String(port)},stdio:['ignore','pipe','inherit']});
  const page=await chromiumProcess.newPage({viewport:{width:1280,height:800}});
  try{
   await Promise.race([once(server.stdout,'data'),once(server,'exit').then(()=>{throw Error('server exited');})]);
   const manifest=JSON.parse(await readFile(resolve(dir,'runtime/build.json'),'utf8'));
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   await page.route('https://**/*',route=>route.abort());
   await page.goto(root);
   await page.locator('#game-loading-start').click({timeout:180000});
   await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
   await page.evaluate(()=>{
    const get=request,draw=renderMap;
    request=async(...args)=>{
     if(args[0]!=='/api/command')return get(...args);
     const start=performance.now(),result=await get(...args);
     window.sample.request+=performance.now()-start;
     return result;
    };
    renderMap=(...args)=>{
     const old=document.getElementById('world-map'),start=performance.now();
     const result=draw(...args);
     if(window.sample){
      window.sample.map+=performance.now()-start;
      window.sample.rebuilt+=Number(old!==document.getElementById('world-map'));
     }
     return result;
    };
   });
   // Warm one full turn. Reload the identical opening, outside measured intervals.
   for(const [name,seat,count,warm] of [['190-01','observer',1,true],...inputs]){
    const raw=await readFile(resolve(fixtures,[name,seat,v].join('-')+'.json'),'utf8');
    const input=createHash('sha256').update(raw).digest('hex');
    if(!await page.evaluate(save=>loadSave(save),raw))throw Error('Load failed: '+run+' '+name);
    if(seat==='observer')await page.locator('#observer-speed').selectOption('instant');
    for(let i=0;i<count;i++){
     const metric=await page.evaluate(async()=>{
      const frame=()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      await frame();
      const turn=view.game.turn,seat=view.game.player;
      const row=window.sample={turn,request:0,map:0,rebuilt:0};
      const at=performance.now();
      if(seat==='observer'){
       if(!await command('observe_turn'))throw Error('Observer command failed');
      }else{
       if(!await command('end_turn')||!await command('ai',{turn}))throw Error('Player command failed');
       if(view.game.phase==='arrivals'&&!await command('arrivals'))throw Error('Arrival failed');
      }
      row.ms=performance.now()-at;
      await frame();row.visible=performance.now()-at;
      if(view.game.turn!==turn+1)throw Error('Turn mismatch');
      row.phase=view.game.phase;
      row.version=view.game.extension.road_disasters?.version||0;
      row.checksum=(await request('/api/save')).checksum;
      return row;
     });
     if(!metric.checksum||errors.length||metric.version!==Number(v))throw Error(JSON.stringify({metric,errors}));
     console.log(JSON.stringify({tag,version:Number(v),input,name,seat,warm:!!warm,build:manifest.commit,content:manifest.content_sha256,
       browser:chromiumProcess.version(),...metric}));
    }
   }
  }finally{
   await page.close();
   if(server.exitCode===null){server.kill('SIGTERM');await once(server,'exit');}
  }
 }
}finally{await chromiumProcess.close();}
