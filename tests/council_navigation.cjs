'use strict';
// Exercise the visible controls. Historical builds exposed every tab at once.
module.exports=async function revealCouncilTab(tab){
 await tab.waitFor({state:'attached'});
 if(await tab.isVisible())return;
 const pages=await tab.locator('..').getAttribute('data-pages');
 if(pages)await tab.page().locator('#strategy [data-group="'+pages+'"]').click();
 await tab.waitFor();
};
