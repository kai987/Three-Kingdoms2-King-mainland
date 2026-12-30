import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';
test('Hotan to Zhangzhung in the standalone Pyodide campaign',async ({page},info)=>{
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 const $=selector=>page.locator(selector);
 await page.goto('./');
 await $('#game-loading-start').click({timeout:180000});
 await $('#scenario').selectOption('mainland208-10');
 await $('#full-world').check();
 await $('input[name=faction][value=realm_yutian]').check();
 await $('#begin').click();
 await $('#end-turn').waitFor({timeout:90000});
 await page.waitForFunction(()=>!document.body.classList.contains('busy')&&!document.querySelector('#begin'));
 for(let i=0;i<20&&await $('#event-dialog').isVisible();i++){
  const skip=$('#event-dialog [data-event-skip]');
  await (await skip.count()?skip:$('#event-dialog [data-event-next]')).click();
 }
 await $('#city-jump').selectOption('yutian');
 await $('#city-command-tab-army').click();
 await $('#depart').click();
 await $('#city-jump').selectOption('zhangzhung');
 const warning=$('#map-march-preview .plateau-risk').first();
 await expect(warning).toBeVisible();
 await expect(warning).toContainText('5694');
 await expect(warning).toContainText('45%');
 console.log(await warning.innerText());
 await page.screenshot({path:info.outputPath('preview.png')});
 await $('#continue-map-departure').click();
 await $('input[name=depart-officer]').first().check();
 await $('#review-departure').click();
 await expect($('#dialog .plateau-risk').first()).toBeVisible();
 await expect($('#dialog .plateau-risk').first()).toContainText('5694');
 await page.keyboard.press('Escape');
 await expect($('#dialog')).toBeHidden();
 expect(errors).toEqual([]);
});
