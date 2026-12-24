'use strict';
const sharp=require('sharp'),fs=require('node:fs'),assert=require('node:assert/strict');
const z='build/m511/',pub='build/m503/public/map510/';
async function review(){
 for(const device of ['desktop','touch']){
  const [before,after]=['before','after'].map(stage=>JSON.parse(fs.readFileSync(z+stage+'/'+device+'.json','utf8')));
  for(const [j,row] of after.entries()){
   assert.deepEqual(before[j].river,[5.1]);
   assert.deepEqual(row.river,[2.8]);
   assert.deepEqual(row.city,[5.4]);
   assert.deepEqual({...row,river:before[j].river},before[j]);
  }
 }
 for(const [name,left,top,width,height] of [['fengyi',390,241,675,355],['runan',547,271,348,300]]){
  const input=await Promise.all(['before','after'].map(stage=>sharp(z+stage+'/desktop-'+name+'.jpg').extract({left,top,width,height}).png().toBuffer()));
  const output=name+'-review.png';
  await sharp({create:{width:width*2,height,channels:3,background:'black'}})
   .composite(input.map((input,i)=>({input,left:i*width,top:0}))).png().toFile(z+output);
  fs.copyFileSync(z+output,pub+output);
 }
}
review().catch(e=>{console.error(e);process.exitCode=1});
