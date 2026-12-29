// Mark measured silhouettes on inspection contact prints only.
'use strict';
const {root}=require('./scope.cjs'),fs=require('fs'),sharp=require('sharp');
const {execFileSync}=require('child_process');
const dir=root+'input/',type=process.argv[2]||'all',work=type==='work';
const files=process.argv.slice(3);
const names=files.length?files:work?require('./scope.cjs').ids:fs.readdirSync(dir).filter(n=>/^\d+b?\.png$/.test(n)).map(n=>n.slice(0,-4)).sort((a,b)=>parseInt(a)-parseInt(b));
const src=i=>work?root+'work/'+i+'.webp':dir+i+'.png';
const mark=type==='top';
const w=mark?152:138,h=mark?60:w,n=mark?7:8;
async function run(){
 fs.mkdirSync(root+'check',{recursive:true});
 const parts=[];
 const top={};
 if(mark){
  const lines=execFileSync('build/art37/head',names.map(src),{encoding:'utf8'}).trim().split('\n');
  lines.forEach((s,j)=>{top[names[j]]=Math.round(parseFloat(s.split(' ')[1])*1254)});
  const f=root+'measure.json';
  fs.writeFileSync(f,JSON.stringify({...fs.existsSync(f)?JSON.parse(fs.readFileSync(f)):{},...top},null,2)+'\n');
 }
 for(const [j,i] of names.entries()){
  const base=sharp(src(i));
  if(mark)base.extract({left:247,top:0,width:760,height:300});
  const line=mark?'<path d="M0 '+top[i]/5+'h152" stroke="cyan" stroke-width=".5"/>':'';
  const input=await base.resize(w,h).composite([{input:Buffer.from('<svg width="'+w+'" height="'+h+'"><rect y="'+(h-15)+'" width="68" height="15" fill="black" opacity=".65"/><text fill="white" x="2" y="'+(h-3)+'" font-size="12">'+i+(mark?' · '+top[i]:'')+'</text>'+line+'</svg>')}]).png().toBuffer();
  parts.push({input,left:j%n*w,top:Math.floor(j/n)*h});
 }
 await sharp({create:{width:n*w,height:Math.ceil(names.length/n)*h,channels:3,background:'#000'}}).composite(parts).jpeg({quality:93}).toFile(root+'check/'+type+'.jpg');
}
run().catch(e=>{console.error(e);process.exitCode=1});
