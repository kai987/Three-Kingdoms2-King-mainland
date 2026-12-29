// Coordinates in the unscaled painted atlas. Each row uses its own old scene
// as a reference. Top and bottom mark the middle of the curved gilt rims.
'use strict';
const sharp=require('sharp');
const path=require('node:path');
const assert=require('node:assert/strict');
const mounts=[
 // atlas x, top, bottom, foot on hair [x,y], half-width, slope of rim, exposure
 [256,36,271,[250,258],59,.14,1.18],
 [764,36,276,[235,237],48,.04,1],
 [255,341,574,[244,188],49,-.25,1.00],
 [765,341,578,[223,260],40,-.19,.94],
 [256,642,865,[328,200],39,.13,1.03],
 [765,642,865,[261,244],49,-.37,1.08],
 null, // Ganlu uses the original mount
 [256,933,1161,[282,206],53,.23,1.04],
 [766,933,1161,[243,215],55,-.26,1.08],
 [256,1229,1469,[241,286],47,-.30,1.12],
 [765,1229,1470,[251,246],49,.12,.98]
];
async function mount(dir,{tile,c:[x,y]},size){
 const [cx,t,b,[bx,by],w,slope,light]=mounts[tile];
 assert(by-y>=45 && Math.abs(x-bx)<w/2);
 const h=b-t;
 const input=await sharp(path.join(dir,'mounts.png'))
   .extract({left:cx-164,top:t,width:328,height:h+22})
   .linear(light,0).png().toBuffer();
 // Map the centre of the top rim to the contact under the board, the
 // bottom to the hairline. Keep the painted curvature of both edges.
 const d='M10 33 Q17 2 164 0 Q304 1 318 32 Q302 115 324 '+(h+18)+
   ' Q164 '+(h-17)+' 4 '+(h+18)+' Q24 111 10 33Z';
 const matrix=[w/160,w*slope/160,(bx-x)/h,(by-y)/h,x-w*164/160,y-w*slope*164/160];
 const svg='<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '+
   'viewBox="0 0 512 512" width="'+size+'" height="'+size+'">'+
   '<defs><clipPath id="c"><path d="'+d+'"/></clipPath>'+
   '<linearGradient id="shadow" x2="0" y2="1"><stop stop-color="#150e09" stop-opacity=".66"/>'+
   '<stop offset=".39" stop-color="#160d07" stop-opacity="0"/></linearGradient></defs>'+
   '<g transform="matrix('+matrix.join(' ')+')" clip-path="url(#c)">'+
   '<image width="328" height="'+(h+22)+'" xlink:href="data:image/png;base64,'+input.toString('base64')+'"/>'+
   '<path d="'+d+'" fill="url(#shadow)"/></g></svg>';
 return sharp(Buffer.from(svg)).png().toBuffer();
}
module.exports={mount,mounts};
