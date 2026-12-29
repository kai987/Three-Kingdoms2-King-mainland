'use strict'
const sharp=require('sharp'),rows=require('../art40/scope.json')
const {original,base}=require('./assemble.cjs')
const out='build/art45/ref/'
require('node:fs').mkdirSync(out,{recursive:true})
// Coordinates are centers and widths on the 438 px contact sheet.
async function group(name,refs){
 const parts=[]
 for(const [id,x,y,w] of refs){
  const pic=sharp(original(rows.find(r=>r.id===id).large))
  const k=(await pic.metadata()).width/438
  const input=await pic.extract({left:Math.floor((x-w*.5)*k),top:Math.floor((y-w*.57)*k),
    width:Math.floor(w*k),height:Math.floor(w*1.14*k)}).resize(340,388).png().toBuffer()
  parts.push({input,top:0,left:340*parts.length})
 }
 await sharp({create:{width:340*refs.length,height:388,channels:3,background:'#000'}}).composite(parts).png().toFile(out+name+'.png')
}
;(async()=>{
 await group('cao',[['river-dusk',177,86,90],['record-030',349,80,72],['record-143',236,99,73]])
 await group('liu',[['212-12',245,88,82],['record-148',214,94,88],['record-154',247,68,78]])
 await group('sun',[['215-08',269,57,52],['record-163',272,53,74]])
 await sharp(original('game/assets/loading/history/record-183.webp')).resize(780).png().toFile(out+'style.png')
 for(const i of [1170,1173,1177,1178])await sharp(original('game/'+base[i].path)).resize(390).png().toFile(out+i+'.png')
})()
