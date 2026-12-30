// Offline bridge. Trace all districts together, using the same reversible
// edge fitter as the live map. The last zone is the unclaimed background.
'use strict';
const {trace,provinceLines}=require('./map-realms.js');
const [width,height]=process.argv.slice(2,4).map(Number);
const names=JSON.parse(process.argv[4]);
const zones=require('node:fs').readFileSync(0);
if(zones.length!==width*height)throw Error('Incomplete historical plane');
const grid={width,height,step:.5,atlas:true,costs:new Uint8Array(zones.length).fill(1)};
const {paths,edges}=trace(grid,zones,names.length+1);
process.stdout.write(JSON.stringify({paths:paths.slice(0,-1),border:provinceLines(edges,names)}));
