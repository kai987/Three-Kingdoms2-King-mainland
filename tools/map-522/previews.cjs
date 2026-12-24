const sharp=require('sharp'),fs=require('fs');
const dir='build/m522/';
(async()=>{
for(const name of fs.readdirSync(dir+'meta')){
 const {key,tiles}=JSON.parse(fs.readFileSync(dir+'meta/'+name));
 const file=dir+key+'.jpg';
 if(fs.existsSync(file))continue;
 const n=Math.sqrt(tiles.length),s=Math.floor(680/n);
 const layers=await Promise.all(tiles.map(async(t,j)=>({input:await sharp(t.path).resize(s,s).png().toBuffer(),left:j%n*s,top:Math.floor(j/n)*s})));
 await sharp({create:{width:n*s,height:n*s,channels:3,background:'black'}}).composite(layers).jpeg({quality:94}).toFile(file);
}
})();
