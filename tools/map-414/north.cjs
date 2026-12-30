// Adjoining part of the same EQC surface, north of D2-2.
'use strict';
require('../../game/map-bridge-banks.js');
const wet=require('../../game/map-bridge-fit.js').banks('eqc');
const image=Buffer.alloc(1248*240);
for(let y=0;y<240;y++)for(let x=0;x<1248;x++)
 image[y*1248+x]=+wet(1092+(x+.5)/8,270+(y+.5)/8);
require('node:fs').writeFileSync('build/m414/north.raw',image);
