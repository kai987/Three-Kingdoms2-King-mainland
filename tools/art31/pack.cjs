// Convert the original game-art plates to single portraits. No rotations or facial edits.
const sharp=require('sharp'),fs=require('node:fs'),assert=require('node:assert/strict')
const {ornaments}=require('../map-564/art.cjs')
const b='build/art31/',root=b+'pack/'
const masks=[
 'M130 165H272V197Q223 212 229 310H130Z M364 162H510V310H401Q409 218 364 189Z',
 'M130 165H273V197Q230 219 235 310H130Z M363 165H510V310H404Q413 220 363 198Z',
 'M125 166H273V197Q222 212 230 310H125Z M363 165H510V310H406Q414 209 363 193Z',
 'M125 165H272V192Q230 215 230 310H125Z M364 165H510V310H405Q407 215 364 191Z',
 'M140 170H360V212Q284 245 294 371H140Z M530 170H740V371H595Q598 266 530 213Z'
]
// Measurement anchors in each raw square. Far row follows hair silhouette.
const crowns=[
 ['han',0,'historical-han-ling',119,146,512,144,174,82],
 ['han',1,'historical-han-shao',120,146,509,145,174,100],
 ['han',2,'historical-han-xian',127,146,501,145,171,102],
 ['han',3,'later/historical-han-xian',121,146,506,145,171,97],
 ['pair',0,'san14-candidate-0503',118,134,769,134,179,154],
 ['pair',1,'san14-candidate-0548',118,134,769,134,179,147]
]
async function pack(){
 fs.mkdirSync(root,{recursive:true})
 let boxes={}
 async function sheet(k,cols,rows,ids){
  const path=b+'raw/'+k+'.png'
  assert(fs.existsSync(path),'Missing source plate '+k)
  const pixels=await sharp(path).removeAlpha().raw().toBuffer({resolveWithObject:true})
  const {width,height}=await sharp(path).metadata(),w=width/cols,h=height/rows
  const full=k.startsWith('full')
  const measure=full?await require('./frames.cjs')(path,cols,rows):null
  if(!full)assert(Math.abs(w-h)<5,k)
  for(const [i,id] of ids.entries()){
   const a=Math.round(i%cols*w),y=Math.round(Math.floor(i/cols)*h),s=Math.floor(Math.min(w,h))-6
   let box={left:a+3,top:y+3,width:s,height:s}
   if(measure)box=measure(i)
   if(k.startsWith('homefull')||id.startsWith('daily-')||k==='court4'){
    const head=k==='court4'?[.047,.027,.019,.023][i]:k==='homefull'?[.135,.125,.14,.15,.178,.10,.112,.129,.13,.139,.117,.12,.116,.11,.12,.103,.095,.094,.092,.095][i]
      :k==='homefull2'?[.094,.096,.094,.117,.143,.055,.055,.07,.07,.061,.057,.05,.052,.053,.054,.033,.03,.035,.036,.035][i]
      :k==='homefull4'?[.074,.095,.085,.118,.13,.043,.069,.068,.066,.088,.056,.045,.054,.052,.044,.06,.008,.013,.027,.04][i]
      :k==='homefull3'?[.093,.085,.077,.105,.13,.05,.05,.04,.05,.054,.05,.05,.05,.04,.05,.032,.03,.025,.025,.037][i]
      :k==='court3'?(i<3?.115:.065):k==='daily'?[.1,.087,.082,.085,.092,.07,.093,.096][i]||.075:.055
    // Keep the lowest point of the jaw around 80-90% of the square.
    const share=k==='court4' ? (i===0 ? .56 : .66) :
      k==='court3' && i>=7 ? .54 : id.startsWith('daily-') ? .68 : .718
    const side=Math.floor(s*share)
    box={left:a+Math.round((w-side)/2),top:y+Math.max(3,Math.floor((head-.032)*h)),width:side,height:side}
   }
   const out=id.startsWith('daily-')?box.width:(id.startsWith('clerk')||k.startsWith('homefull'))?274:224
   const dest=root+id+'.webp'
   // The orientation is fixed for that identity. A face is never reused in reverse.
   const leftFacing=['homefull4_0','homefull_3','homefull4_8','homefull_9','homefull_14','homefull3_15'].includes(id)
   const tile=await sharp(pixels.data,{raw:pixels.info}).extract(box).resize(out).raw().toBuffer()
   await sharp(tile,{raw:{width:out,height:out,channels:3}}).flop(leftFacing).webp({quality:95,smartSubsample:true}).toFile(dest)
   boxes[id]=[k,i,box.left,box.top,box.width,out]
   const correction=require('./tight.json')[id]
   if(correction){
    const [left,top,side]=correction
    const tag=id+'_tight'
    await sharp(pixels.data,{raw:pixels.info}).extract({left,top,width:side,height:side}).resize(out)
     .webp({quality:95,smartSubsample:true}).toFile(root+tag+'.webp')
    boxes[tag]=[k,i,left,top,side,out]
   }
  }
 }
 await sheet('ito',1,1,['ito'])
 await sheet('ito2',1,1,['ito2'])
 await sheet('daily',4,4,require('./court.json'))
 for(const [k,[cols,rows,ids]] of Object.entries(require('./retry.json')))await sheet(k,cols,rows,ids)
 for(const [k,keys] of Object.entries(require('./full.json')))await sheet(k,7,7,keys.map((_,i)=>k+'_'+i))
 for(const k of ['homefull','homefull2','homefull3','homefull4','homefull5'])await sheet(k,5,4,Array.from({length:20},(_,i)=>k+'_'+i))
 for(const [j,[k,i,id,l,t,r,z,back,drop]] of crowns.entries()){
  const file=b+'raw/'+k+'.png',side=(await sharp(file).metadata()).width/2
  const mat=j===4?'coral':'jade',inset=j>=4?48:28
  const beads=ornaments(side,mat,[l,t,r,z],[l+inset,back,r-inset,back-1],masks[Math.min(j,4)],drop)
  const silk=[[231,407,302],[216,390,299],[226,401,300],[224,400,302],[307,572,408],[310,584,419]][j]
  const cords=silk.slice(0,2).map(x=>'<g transform="translate('+x+' '+silk[2]+')"><path d="M0 0V'+(back-silk[2])+'" stroke="#bd833c" stroke-width="2.2"/><ellipse rx="'+side*.007+'" ry="'+side*.016+'" fill="#f0cc70" stroke="#996631"/></g>').join('')
  const input=Buffer.from(beads.toString().replace('</svg>',cords+'</svg>'))
  assert.equal(input.toString().match(/fill="url\(#bead\)"/g).length,288)
  const raw=await sharp(file).extract({left:i%2*side,top:Math.floor(i/2)*side,width:side,height:side}).composite([{input}]).png().toBuffer()
  const trim=j<4?89:82,s=side-trim*2,name=id.replace('later/','later-')
  await sharp(raw).extract({left:trim,top:Math.min(side-s,t-26),width:s,height:s}).webp({quality:95,smartSubsample:true}).toFile(root+name+'.webp')
  boxes[name]=[k,i,i%2*side+trim,Math.floor(i/2)*side+Math.min(side-s,t-26),s,s,mat]
 }
 fs.writeFileSync(b+'boxes.json',JSON.stringify(boxes,null,1)+'\n')
}
pack().catch(e=>{console.error(e);process.exitCode=1})
