// Use the same land/water grid as the 208 campaign outside D2-2.
'use strict';
require('../../game/map-bridge-banks.js');
const wet=require('../../game/map-bridge-fit.js').banks('eqc');
const image=Buffer.alloc(1248*960);
for(let y=0;y<960;y++)for(let x=0;x<1248;x++)
 image[y*1248+x]=+wet(832+(x+.5)/8,450+(y+.5)/8);
require('node:fs').writeFileSync('build/m413/han.raw',image);
