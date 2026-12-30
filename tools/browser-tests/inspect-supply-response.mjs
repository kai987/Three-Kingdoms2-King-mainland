// Diagnose the real compact response outside acceptance timing.
import {readFile} from 'node:fs/promises';
import {chromium} from 'playwright';

const [url,file]=process.argv.slice(2);
if(!file || !['127.0.0.1','localhost'].includes(new URL(url).hostname)) throw Error('Expected local URL and save');
const browser=await chromium.launch({channel:'chromium'});
try {
  const page=await browser.newPage();
  await page.goto(url);
  await page.locator('#game-loading-start').click({timeout:180000});
  await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
  if(!await page.evaluate(s=>loadSave(s),await readFile(file,'utf8')))throw Error('Restore failed');
  await page.locator('#observer-speed').selectOption('instant');
  const result=await page.evaluate(async()=>{
    async function read(){
      const resp=await fetch('/api/state',{tk2ViewCache:viewCache.token(true),tk2SharedRows:viewCache.sharedRows===true});
      if(!resp.ok)throw Error('State read failed');
      const bytes=await resp.arrayBuffer(),packet=JSON.parse(new TextDecoder().decode(bytes));
      if(packet.transport!=='tk2-view-v1')throw Error('Expected compact view');
      return {bytes:bytes.byteLength,packet};
    }
    const before=await read();
    if(!await command('observe_turn'))throw Error('Observer command failed');
    const after=await read(),groups={};
    function sections(packet){
      const {extension,...game}=packet.view.game;
      return {catalog:packet.view.catalog,game,extension};
    }
    const prior=sections(before.packet),next=sections(after.packet);
    for(const group of Object.keys(next)){
      const rows=[];
      for(const [name,value] of Object.entries(next[group])){
        const encoded=JSON.stringify(value);
        rows.push({name,bytes:new TextEncoder().encode(encoded).length,unchanged:encoded===JSON.stringify(prior[group][name])});
      }
      groups[group]=rows.sort((a,b)=>b.bytes-a.bytes);
    }
    return {before_bytes:before.bytes,after_bytes:after.bytes,convoys_from_ledger:!!after.packet.convoys_from_ledger,
      employee_ids:!!after.packet.employee_ids,groups,save:(await request('/api/save')).checksum};
  });
  console.log(JSON.stringify(result));
}finally{await browser.close();}
