const {docs,dir}=require('./plan.cjs'),fs=require('fs')
const read=f=>JSON.parse(fs.readFileSync(f+'.json'))
const first=read(docs+'first'),retakes=()=>fs.existsSync(docs+'retakes.json')?read(docs+'retakes'):{}
function collect(){
 const {sheets,selected,missing}=read(dir+'selection')
 const rows={}
 for(const sheet of Object.values(sheets))for(const [source,t] of Object.entries(sheet.cells))(rows[t.id]??=[]).push({source,...t})
 return {sheets,selected,missing,rows}
}
const hasFace=i=>!!require('../art54/faces.json')[i]
module.exports={first,retakes,collect,hasFace}
