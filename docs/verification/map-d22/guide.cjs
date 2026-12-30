const sharp=require('sharp'),fs=require('fs'),t=require('../../../build/d22/map.json');
const b='build/d22/';
(async()=>{
 const crop=await sharp('game/assets/map-detail/eqc-3-1.webp').extract({left:1249,top:1,width:1248,height:1200}).png().toBuffer();
 const base=await sharp(crop).composite(t.patches.map(([id,x,y,w,h])=>({input:'game/assets/map-canals/'+id.split('_').pop()+'-eqc.webp',left:(x-1092)*8,top:(y-300)*8}))).png().toBuffer();
 const paths=t.roads.map(p=>p.d).join('');
 const layer=Buffer.from('<svg width="1248" height="1200" viewBox="1092 300 156 150" xmlns="http://www.w3.org/2000/svg" stroke-linejoin="round" fill="none" stroke-linecap="round"><path stroke="#563715" stroke-width=".76" d="'+paths+'"/><path stroke="#ecd08b" stroke-width=".52" d="'+paths+'"/><path stroke="#2e2117" stroke-width="1" d="'+t.bridges.join('')+'"/><path stroke="#d69759" stroke-width=".76" d="'+t.bridges.join('')+'"/></svg>');
 await sharp(base).toFile(b+'terrain.png');
 await sharp(base).composite([{input:layer}]).png().toFile(b+'guide.png');
})();
