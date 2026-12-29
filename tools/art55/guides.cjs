// Layout guides only. Padding marks space to be painted into the newly generated
// atlas. Never introduce it into the shipping pixels or transform a measured pose.
const sharp=require('sharp'),fs=require('node:fs');
const {dir,docs,old}=require('./plan.cjs');
const {retakes}=require('./results.cjs');
const {make}=require('./faces.cjs');
async function guide(k,spec){
 const {grid,ids,sources}=spec,w=Math.floor(1254/grid),inset=spec.inset||0;
 const layers=[];
 for(const [j,id] of ids.entries()){
    const src=sources?.[j]?dir+'chips/'+sources[j]+'.webp':old(id);
    layers.push({input:await sharp(src).resize(w-2*inset).png().toBuffer(),left:j%grid*w+inset,top:Math.floor(j/grid)*w+2*inset});
 }
 await sharp({create:{width:w*grid,height:w*grid,channels:3,background:'#756f66'}}).composite(layers).png().toFile(dir+'ref/'+k+'.png');
 await make(k,spec);
}
async function add(next){
 const pages=retakes();
 for(const [k,spec] of Object.entries(next)){await guide(k,spec);pages[k]=spec}
 fs.writeFileSync(docs+'retakes.json',JSON.stringify(pages,null,1)+'\n');
}
if(require.main===module)add(JSON.parse(process.argv[2])).catch(e=>{console.error(e);process.exitCode=1});
module.exports={guide};
