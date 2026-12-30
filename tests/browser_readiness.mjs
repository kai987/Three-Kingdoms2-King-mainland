/* Observe only the published UI state. Keep Playwright's final assertions
 * and the original time budgets, including when a test pauses the page clock. */
import {expect} from '../tools/browser-tests/node_modules/@playwright/test/index.mjs';

export async function waitIdle(page){
 const body=page.locator('body'),deadline=Date.now()+30_000;
 // Resolving the locator first lets Playwright run the real order-dialog
 // handler. Never wait for a command behind an unconfirmed modal.
 if(await body.evaluate(node=>node.classList.contains('busy'))){
  const ready=await page.waitForFunction(()=>!document.body.classList.contains('busy'),
    null,{timeout:Math.max(1,deadline-Date.now())});
  await ready.dispose();
 }
 await expect(body).not.toHaveClass(/\bbusy\b/,{timeout:Math.max(1,deadline-Date.now())});
}

export async function waitForEnabled(page,selector,timeout){
 const deadline=Date.now()+timeout;
 const ready=await page.waitForFunction(id=>document.querySelector(id)?.matches(':enabled'),
   selector,{timeout});
 await ready.dispose();
 await expect(page.locator(selector)).toBeEnabled({timeout:Math.max(1,deadline-Date.now())});
}
