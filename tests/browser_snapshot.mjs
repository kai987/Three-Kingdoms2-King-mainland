// Keep the browser protocol payload flat. Always fetch fresh bytes and parse
// the complete save in the test worker, including its independent checksum.
export async function readSave(page) {
 const text=await page.evaluate(async()=>{
  const response=await fetch('/api/save');
  if(!response.ok)throw Error('Save inspection failed');
  return response.text();
 });
 return JSON.parse(text);
}

// Callers may project small view fields in the page. Full views take the
// same text path as saves, without walking the entire object in Playwright.
export function decodeSnapshot({save,rawState,...fields}) {
 if(rawState!==undefined){
  const state=JSON.parse(rawState);
  fields.view=state.view||state;
 }
 return {save:JSON.parse(save),...fields};
}
