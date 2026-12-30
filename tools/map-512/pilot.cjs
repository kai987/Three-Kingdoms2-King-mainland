const sharp=require('sharp'),fs=require('fs');
const raw={width:2498,height:2402,channels:3};
async function crop(before){
 const layers=[];
 for(let i=6;i<=7;i++){
  const name='eqc-'+i+'-3';
  const tile=before?sharp((process.env.MAP511_TILES||'game/assets/map-426/')+name+'.webp'):sharp(fs.readFileSync('build/m512/raw/'+name+'.rgb'),{raw});
  const input=await tile.extract({left:1+(i===6?1984:0),top:989,width:i===6?512:640,height:480}).png().toBuffer();
  layers.push({input,left:i===6?0:512,top:0});
 }
 return sharp({create:{width:1152,height:480,channels:3,background:'black'}}).composite(layers).png().toBuffer();
}
(async()=>{
 const rows=await Promise.all([crop(true),crop(false)]);
 await sharp({create:{width:1152,height:960,channels:3,background:'black'}}).composite(rows.map((input,i)=>({input,left:0,top:480*i}))).jpeg({quality:93}).toFile('build/m512/pilot.jpg');
})()
