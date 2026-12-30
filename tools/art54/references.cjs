// Rebuild only the painting guides after extracting the archived sheets.
const fs=require('node:fs'),assert=require('node:assert/strict');
const {retakes}=require('./results.cjs'),{make,dir,sha}=require('./plan.cjs');
const {guide}=require('./guides.cjs');
async function main(){
 for (const [name,page] of Object.entries(retakes())) {
  const path=dir+'ref/'+name+'.png';
  const expected=fs.existsSync(path)?sha(fs.readFileSync(path)):null;
  if(page.inset||page.sources)await guide(name,page);
  else await make(name,page);
  if(expected)assert.equal(sha(fs.readFileSync(path)),expected,name);
 }
}
main().catch(e=>{console.error(e);process.exitCode=1});
