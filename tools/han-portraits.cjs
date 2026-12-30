'use strict';
// Native 274px windows, no resampling. The source paintings have unequal row pitches.
const {execFileSync:run}=require('node:child_process'), fs=require('node:fs'),crypto=require('node:crypto');
const dir='docs/verification/han-autonomy',digest=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const names=JSON.parse(run('python3',['-c','from remake.historical_women import ROWS;import json;print(json.dumps([r[:2] for r in ROWS]))'],{encoding:'utf8'}));
const offsets=[
 [39,34],[32,34],[47,33],[34,44],[34,12],[40,20],[47,21],[45,9],[50,16],[44,16],[48,19],[49,22],
 [45,37],[78,20],[52,27],[52,38],[68,6],[59,6],[56,4],[47,10],[57,6],[56,8],[60,12],[57,11]
];
const refinements={
 huangfu:[55,22],jiang:[51,1],ding:[51,2],qinghe:[63,0],guo:[42,0],
 yan:[53,9],mu:[54,9],zhang:[50,9],wu:[67,18],xie:[60,0],xu:[56,0],
 nanyang:[69,0],zhu:[60,0],he:[70,0],teng:[60,0]
};
const final={
 huangfu:[54,24],jiang:[402,22],yan:[773,24],mu:[1132,21],
 zhang:[64,379],xu:[410,380],zhu:[768,375],he:[1134,374],
 qinghe:[58,743],teng:[412,738],nanyang:[776,743],xie:[1138,742]
};
const retakes={huangfu:[57,12],yan:[424,16],mu:[792,5],qinghe:[1133,4],zhu:[57,362],teng:[415,362]};
const results=names.map(([key,name],i)=>{
 const id='historical-lady-'+key, j=i%12, refined=refinements[key],sheet=retakes[key]?'06':final[key]?'05':refined?(i<12?'03':'04'):(i<12?'01':'02');
 const file=dir+'/originals/'+sheet+'.png',out='game/assets/officers/'+id+'.webp';
 const regular=refined||i<12,[x,y]=refined||offsets[i];
 const [left,top]=retakes[key]||final[key]||[x+j%4*(regular?362:373),y+(regular?[0,362,724]:[0,352,678])[Math.floor(j/4)]];
 run('cwebp',['-quiet','-crop',String(left),String(top),'274','274','-q','94',file,'-o',out]);
 if(!run('webpinfo',[out],{encoding:'utf8'}).includes('Width: 274')||!run('webpinfo',[out],{encoding:'utf8'}).includes('Height: 274'))throw Error(id);
 return {name,id,sheet,left,top,size:274,original:digest(file),webp:digest(out)};
});
fs.writeFileSync(dir+'/art.json',JSON.stringify(results,null,2)+'\n');
