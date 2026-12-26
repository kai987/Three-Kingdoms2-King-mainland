'use strict';
const sharp=require('sharp'),fs=require('node:fs'),assert=require('node:assert/strict');
sharp.concurrency(1);
sharp.cache(false);
const raw={width:2498,height:2402,channels:3};
const sha=bytes=>require('node:crypto').createHash('sha256').update(bytes).digest('hex');
const path='build/m554/',doc=(process.env.MAP_554_OUT||'docs/verification/map-554')+'/';
const changed=new Set(fs.readFileSync(path+'panels.txt','utf8').trim().split(/\s+/).map(Number));
const prior=new Map();
function lines(name){return fs.readFileSync('docs/verification/map-'+name+'.tsv','utf8').trim().split('\n').slice(1).map(r=>r.split('\t'));}
for(const [season,k,,hash] of lines('553/assets'))prior.set(season+'/'+k,hash);
for(const [k,hash] of lines('548/panels'))prior.set('autumn/'+k.replace('.webp',''),hash);
const receipts=['season\tpanel\tprevious_sha256\twebp_sha256\traw_sha256\tbytes'];
const name=n=>'eqc-'+(n%14-2)+'-'+(Math.floor(n/14)-2);
async function make(season){
 const dir=path+season+'/',dest=dir+'tiles/';
 fs.mkdirSync(dest,{recursive:true});
 const src='game/assets/map-426/'+(season==='autumn'?'':season+'/');
 const store=(key,buf,source)=>{
   const expected=prior.get(season+'/'+key),hash=sha(buf);
   assert(expected);
   receipts.push([season,key,expected,hash,source,buf.length].join('\t'));
   fs.writeFileSync(dest+key+'.webp',buf);
 };
 const chips=[];
 for(let n=0;n<196;n++){
   const key=name(n);
   let webp;
   if(changed.has(n)){
     const data=fs.readFileSync(dir+key+'.rgb');
     assert.equal(data.length,2498*2402*3);
     webp=await sharp(data,{raw}).webp({quality:86,effort:3,smartSubsample:true}).toBuffer();
     store(key,webp,sha(data));
   }else{
     webp=fs.readFileSync(src+key+'.webp');
     assert.equal(sha(webp),prior.get(season+'/'+key));
   }
   const decoded=await sharp(webp).raw().toBuffer();
   const input=await sharp(decoded,{raw}).extract({left:1,top:1,width:2496,height:2400}).resize(468,450).raw().toBuffer();
   chips.push({input,raw:{width:468,height:450,channels:3},left:n%14*468,top:Math.floor(n/14)*450});
 }
 for(const offset of [0,2]){
   const group=chips.filter(t=>t.left>=468*offset&&t.top>=450*offset)
      .map(t=>({...t,left:t.left-468*offset,top:t.top-450*offset}));
   const create={width:468*(14-offset),height:450*(14-offset),channels:3,background:'#173837'};
   const webp=await sharp({create}).composite(group).webp({quality:89,effort:4}).toBuffer();
   store(offset?'world':'expanded',webp,'-');
 }
 console.log(season,changed.size,'affected positions, 2 overviews');
}
(async()=>{
 for(const season of ['spring','summer','autumn','winter'])await make(season);
 fs.writeFileSync(doc+'assets.tsv',receipts.join('\n')+'\n');
})().catch(err=>{console.error(err);process.exitCode=1});
