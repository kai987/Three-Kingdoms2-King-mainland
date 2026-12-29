'use strict';
const sharp=require('sharp'),fs=require('node:fs'),{execFileSync}=require('node:child_process');
const out='build/art47/ref/';
const base='5f8129bd652e9d2aaa1e04358acc4537785b1e2d';
const src=(p,v=base)=>execFileSync('git',['show',v+':game/assets/'+p+'.webp'],{maxBuffer:8<<20});
const scene=(key,v)=>sharp(src('loading/history/'+key,v));
(async()=>{
fs.mkdirSync(out,{recursive:true});
for (const [key,ref] of Object.entries({
yuan:scene('191-10','b0fb8a1ee17540b07b8ee4eb98a9aea8e7c6cb81'),wei:scene('record-179'),shu:scene('record-155'),oil:scene('record-183'),
hat:scene('record-155').extract({left:1090,top:18,width:500,height:500}),
study:sharp((process.env.ART40_INPUT||'build/art40/input')+'/base-155.png').extract({left:957,top:0,width:715,height:715}),
fit:sharp('build/art47/input/court.png').extract({left:375,top:158,width:640,height:640}),
zhang:sharp(src('officers/san14-candidate-0613')),
eyes:sharp('build/art47/input/191-10.png').extract({left:1272,top:95,width:400,height:400}),
cap:sharp('build/art47/input/cap.png').resize(630),
brow:sharp("build/art47/input/yuan-gaze.png").extract({left:350,top:441,width:362,height:362}).resize(724),
pearl:sharp((process.env.ART40_INPUT||'build/art40/input')+'/ornament.png').resize(340),
shao:sharp(src('court/rulers/san14-candidate-0035')).resize(480),shu191:sharp(src('court/rulers/san14-candidate-0032')).resize(480),shan:sharp(src('court/rulers/daily/san14-candidate-0945')).resize(480),jiang:sharp(src('officers/san14-candidate-0203'))
}))await ref.png().toFile(out+key+'.png');
})();
