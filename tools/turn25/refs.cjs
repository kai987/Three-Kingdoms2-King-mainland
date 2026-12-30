// Put the game's own images in reading order on a contact sheet for the art tool.
const sharp=require('sharp'),fs=require('fs'),crypto=require('crypto');
const dir='docs/verification/turn25/',b='build/turn25/';
const plan=JSON.parse(fs.readFileSync(dir+(process.argv[2]||'sheets')+'.json'));
(async()=>{
 for(const [key,{n,ids,ref}] of Object.entries(plan)){
   const side=Math.floor(960/n), size=side*n;
   const layers=await Promise.all(ids.map(async(file,i)=>({
     input:await sharp(file).resize(side,side).png().toBuffer(),
     left:(i%n)*side,top:Math.floor(i/n)*side
   })));
   const file=b+'ref/'+key+'.png';
   if(ref)fs.copyFileSync(b+"raw/"+ref+".png",file);
   else await sharp({create:{width:size,height:size,channels:3,background:'#272626'}}).composite(layers).png().toFile(file);
   console.log(key,ids.length,crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex'));
 }
})().catch(e=>{console.error(e);process.exitCode=1;});
