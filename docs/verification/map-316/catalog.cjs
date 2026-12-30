const fs=require('fs')
for(const file of ['map-registration','map-geography','map-geo-bridges','land-chart','world-chart','project-map','map-extent'])require('../../../game/'+file+'.js')
const parse=d=>d.slice(1).split('L').map(x=>x.split(' ').map(Number))
let paths={}
for(const [id,{d}] of Object.entries(GameMapGeoBridges.bridges))paths[id]=parse(d).map(GameMapExtent.fromBase)
for(const [id,bridges] of Object.entries(GameLandChart.bridges))for(const [i,line] of bridges.entries())paths['world-'+id+'-'+i]=line
fs.writeFileSync('build/m316/paths.json',JSON.stringify(paths))
