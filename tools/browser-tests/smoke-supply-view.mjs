// Corrupt a single already-committed response and verify read-only recovery.
import {chromium} from 'playwright';
import {readFile} from 'node:fs/promises';
const [url,file,device='desktop']=process.argv.slice(2);
if(!file||!['localhost','127.0.0.1'].includes(new URL(url).hostname))throw Error('Expected local URL and save');
const browser=await chromium.launch({channel:'chromium'});
try{
  const page=await browser.newPage(device==='touch'?{hasTouch:true,isMobile:true,viewport:{width:412,height:915}}:{});
  await page.goto(url);
  await page.locator('#game-loading-start').click({timeout:180000});
  await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
  const save=await readFile(file,'utf8'), results=[];
  for(const failure of ['control','missing_employee','stale_catalog','unknown_version']){
    if(!await page.evaluate(s=>loadSave(s),save))throw Error('Restore failed');
    await page.locator('#observer-speed').selectOption('instant');
    const row=await page.evaluate(async failure=>{
      const original=window.fetch,turn=view.game.turn;
      let commands=0,fullReads=0;
      try{
        window.fetch=async(path,settings)=>{
          const response=await original(path,settings);
          if(path==='/api/state'&&!settings?.tk2ViewCache)fullReads++;
          if(path!=='/api/command')return response;
          commands++;
          if(failure==='control')return response;
          const body=await response.json();
          if(failure==='stale_catalog')viewCache.clear();
          else if(failure==='unknown_version')body.transport='unsupported';
          else{
            body.employee_ids=true;
            Object.values(body.view.catalog.civil_staff.cities)[0].employees=['unavailable'];
          }
          return new Response(JSON.stringify(body),{status:response.status,headers:{'Content-Type':'application/json'}});
        };
        if(!await command('observe_turn')||turn+1!==view.game.turn)throw Error('Command did not advance once');
        return {failure,commands,fullReads,turn:view.game.turn,checksum:(await request('/api/save')).checksum};
      }finally{window.fetch=original;}
    },failure);
    if(row.commands!==1||row.fullReads!==(failure==='control'?0:1)||
       (results.length&&results[0].checksum!==row.checksum))throw Error(JSON.stringify(row));
    results.push(row);
  }
  const saved=await page.evaluate(async()=>JSON.stringify(await request('/api/save?compact=1')));
  async function advance(){
    return page.evaluate(async()=>{
      const turn=view.game.turn;
      if(!await command('observe_turn')||view.game.turn!==turn+1)throw Error('Turn failed');
      return (await request('/api/save')).checksum;
    });
  }
  const continued=await advance();
  const old=page.workers().find(worker=>worker.url().includes('browser-engine-worker'));
  const exited=new Promise(resolve=>old.once('close',resolve));
  await page.reload();
  await page.locator('#game-loading-start').click({timeout:180000});
  await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
  await exited;
  if(!await page.evaluate(s=>loadSave(s),saved)||await advance()!==continued)throw Error('Worker restart diverged');
  console.log(JSON.stringify({device,browser:browser.version(),results,restart_checksum:continued}));
}finally{await browser.close();}
