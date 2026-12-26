const sharp=require('sharp'),assert=require('node:assert/strict');
sharp.cache(false);sharp.concurrency(1);
(async()=>{
 for(const season of ['spring','summer','autumn','winter']){
  const dir='game/assets/map-426/'+(season==='autumn'?'':season+'/');
  for(const [panel,r,ox,oy,border] of [['eqc-6-5',16,936,750,1],['world',3,0,0,0],['expanded',3,-312,-300,0]]){
   const width=32*r,height=19*r,left=(1018-ox)*r+border,top=(791-oy)*r+border;
   const data=await sharp(dir+panel+'.webp').extract({width,height,left,top}).removeAlpha().raw().toBuffer();
   const start=([x,y])=>Math.floor((y-791)*r)*width+Math.floor((x-1018)*r);
   const [a,b,c]=[[1022,795],[1032,793],[1045,805]].map(start);
   const wet=i=>data[3*i+2]>data[3*i]+21&&data[3*i+1]>data[3*i]+16;
   const seen=new Set([a]);
   assert(wet(a)&&wet(b)&&wet(c),season+panel);
   for(const i of seen){
    const x=i%width;
    for(const j of [i-width,i+width,x?i-1:-1,x<width-1?i+1:-1])
     if(j>=0&&j<width*height&&wet(j))seen.add(j);
   }
   console.log(season,panel,seen.size,seen.has(b),seen.has(c));
   assert(seen.has(b)&&seen.has(c));
  }
 }
})().catch(e=>{console.error(e);process.exitCode=1});
