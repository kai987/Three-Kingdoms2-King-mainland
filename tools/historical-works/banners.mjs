// Inspect legacy sheets at native resolution only. Production uses tools/event-oils/encode.cjs.
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const root='docs/verification/works2/';
const output='build/works2-legacy/';
mkdirSync(output,{recursive:true});
const {panels}=JSON.parse(readFileSync(root+'prompts.json'));
const digest=file=>createHash('sha256').update(readFileSync(file)).digest('hex');
const receipt=[];
for(let i=0;i<panels.length;i+=4){
  const file=root+'art/'+i/4+'.png', png=readFileSync(file);
  const w=png.readUInt32BE(16), h=png.readUInt32BE(20);
  const pixels=execFileSync('ffmpeg',['-loglevel','error','-i',file,'-pix_fmt','gray','-f','rawvideo','-'],{maxBuffer:w*h+1024});
  const bounds=[0];
  for(let j=1;j<4;j++){
    const mid=Math.round(h*j/4);
    let best=0, seam;
    for(let y=mid-36;y<=mid+36;y++){
      let delta=0;
      for(let x=y*w;x<(y+1)*w;x++)delta+=Math.abs(pixels[x]-pixels[x-w]);
      if(delta>best){best=delta;seam=y;}
    }
    assert(Math.abs(seam-mid)<=18,'check seams in '+file+' at '+seam);
    bounds.push(seam);
  }
  bounds.push(h);
  for(let j=0;j<4;j++){
    const [key]=panels[i+j], out=output+'works-'+key+'.webp';
    const height=2*Math.floor(Math.min(w/3,bounds[j+1]-bounds[j]-8)/2);
    const crop=[2*Math.floor((w-height*3)/4),2*Math.ceil((bounds[j]+3)/2),height*3,height];
    execFileSync('cwebp',['-quiet','-q','91','-crop',...crop,file,'-o',out]);
    receipt.push({key,file,original:digest(file),w,h,crop,out,sha256:digest(out)});
  }
}
assert.equal(new Set(receipt.map(r=>r.sha256)).size,40);
writeFileSync(output+'banners.json',JSON.stringify(receipt,null,2)+'\n');
