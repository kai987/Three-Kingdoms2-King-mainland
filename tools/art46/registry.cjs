// Amend just the native dimensions and full-frame coordinates, retaining every
// selector, date and mirror bit. Re-running this on the final tree is a check.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const {base,scope}=require('./scope.cjs');
for(const file of ['game/officer-paintings.js','game/court-rulers.js']){
 const text=fs.readFileSync(file,'utf8');
 const next=text.replace(/globalThis\.(OfficerPaintings|CourtRulers|CourtCostumes|PortraitFraming|PortraitLater)=Object.freeze\((\{.*?\})\);/gs,(line,key,data)=>{
   const obj=JSON.parse(data);
   for(const id of scope){
     const {key:person,group,path}=base[id];
     if(path.startsWith('assets/frontier/'))continue;
     const main=group==='painting'||group==='mainRoyal';
     const imperial=path.includes('/imperial/');
     if(key==='CourtCostumes'&&obj[person]){
       for(const k of Object.keys(obj[person]))if(k!=='from')obj[person][k]=1080;
     }else if(main&&(key==='OfficerPaintings'||key==='CourtRulers')&&person in obj)obj[person]=1080;
     else if(key==='PortraitLater'&&(group==='later'||imperial&&group==='laterRoyal')){
       const k=person+(imperial?'@royal':'');
       const [year,,,,,flip]=obj[k];
       obj[k]=[year,1080,500,500,1000,flip];
     }else if(key==='PortraitFraming'&&(main||imperial&&group==='royal')){
       const k=person+(imperial?'@royal':'');
       obj[k]=[500,500,1000,obj[k][3]];
     }
   }
   const value=key==='PortraitFraming'||key==='PortraitLater'?'{\n'+Object.entries(obj).map(([k,v])=>' '+JSON.stringify(k)+':'+JSON.stringify(v)).join(',\n')+'\n}':JSON.stringify(obj,null,key==='CourtRulers'?2:key==='OfficerPaintings'?1:0);
   return 'globalThis.'+key+'=Object.freeze('+value+');';
 });
 if(process.argv.includes('--install'))fs.writeFileSync(file,next);
 else assert(next===text,file);
}
