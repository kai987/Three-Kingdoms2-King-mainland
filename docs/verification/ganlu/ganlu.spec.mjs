import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';
import {fileURLToPath} from 'node:url';

const saveFile=fileURLToPath(new URL('../../../build/ganlu/may.json',import.meta.url));
const save=page=>page.evaluate(async()=>(await fetch('/api/save')).json());

test('Ganlu decision from an imported Wei campaign',async({page},info)=>{
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:180000});
 await page.locator('#game-loading-start').click();
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles(saveFile);
 const choose=page.locator('#history-decide');
 await expect(choose).toBeAttached();
 async function prompt(){
  const toggle=page.locator('#inspector-toggle');
  if(!await choose.isVisible()&&await toggle.isVisible())await toggle.click();
  await choose.click();
  await expect(page.locator('.history-choice h3')).toHaveText(/甘露(之變|の変)/);
  await expect(page.locator('.history-choice')).toContainText('王沈');
 }
 const before=await save(page);
 expect(before.state.turn).toBe(409);
 await prompt();
 await page.locator('#dialog [data-cancel]').click();
 expect(await save(page)).toEqual(before);
 await prompt();
 const record=info.project.name==='desktop-chromium';
 const branch=record?'record':'diverge';
 await page.locator('#dialog [data-path="'+branch+'"]').click();
 const event=page.locator('#event-dialog');
 await expect(event.locator('[data-event-kind="historical_arc_ganlu"]')).toBeVisible();
 const img=event.locator('img[data-event-scene="historical-arc-ganlu"]');
 await expect(img).toBeVisible();
 expect(await img.evaluate(async el=>{await el.decode();return [el.naturalWidth,el.naturalHeight];})).toEqual([2172,724]);
 await expect(event.locator('#event-description')).toContainText(record?/司馬昭暫掌魏政|司馬昭が一時国政を担う/:/暫緩討昭|挙兵を見送る/);
 await expect(event.locator('.event-history-sources a')).toHaveCount(4);
 await page.screenshot({path:info.outputPath('event.png')});
 const {state}=await save(page);
 const mao=Object.values(state.officers).find(o=>o.person_id==='san14-candidate-0530');
 expect(mao.alive).toBe(!record);
 expect(state.officers[state.extension.leaders.wei].person_id).toBe(record?'san14-candidate-0348':'san14-candidate-0530');
 const rows=state.extension.events.items.filter(e=>e.kind==='historical_arc_ganlu');
 expect(rows).toHaveLength(1);
 expect(rows[0].details.branch).toBe(branch);
 expect(errors).toEqual([]);
});
