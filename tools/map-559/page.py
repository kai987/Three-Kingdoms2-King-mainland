"""Build a separate field viewer on top of the archived 5.58 viewer."""
from pathlib import Path
from shutil import copyfile
import json
from remake.world_campaign import additions

dest=Path('build/m550/rivers/report/map559')
prior=dest.with_name('map558')
dest.mkdir(exist_ok=True)
for f in prior.iterdir():
    if f.is_file() and f.suffix not in ('.html','.jpg'):
        copyfile(f,dest/f.name)
for script in ['map-coasts','map-realms','map-survey-view']:
    copyfile('game/'+script+'.js',dest/(script+'.js'))
data=json.loads((dest/'openings.json').read_text())
base=Path('game/data')
for folder in ['campaigns','supplements']:
    for file in json.loads((base/folder/'index.json').read_text())['catalogs']:
        original=json.loads((base/file).read_text())
        date=original['start_year']*100+original['start_month']
        plus=additions(original)
        extra=plus['late'] if date//100>=plus['late_year'] else plus
        row=data['catalog'][str(date)]
        row['labels']={f['id']:f['name'] if f.get('world_realm') else f['captain']
                       for f in original['factions']+extra['factions']}
(dest/'openings.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
html=(prior/'index.html').read_text()
for old,new in [
 ('5.58','5.59'),('区界柔化对照','海岸、势力题名与共用航道'),
 ('<script src="map-survey-view.js">','<script src="map-coasts.js"></script><script src="map-survey-view.js">'),
 ('const places={','const places={"挹婁南界":[130.81,42.63,100],"山阴北岸":[120.36,30.3,103],"顿逊两岸":[98.73,10.5,74],"贵霜":[76,31,7],'),
 ("const names=['border'", "const names=['yilou','shanyin','dunxun','kushan','border'"),
 ('GameMapRealms.borders(atlas.edges,owners,atlas.outer)','GameMapRealms.outlines(atlas,owners)'),
 ('colors[owners[i]]),owners[i]]','colors[owners[i]]),owners[i],new Path2D(atlas.details[i]??atlas.paths[i])]'),
 ('const waters=[];',"""const labels=owners.map(o=>catalog[date].labels[o]||'');
  const titles=GameMapRealms.titleSites(atlas,ids.map(id=>[id,...sites[id].slice(0,2)]),owners,labels);
  const waters=[],seen=new Set();"""),
 ('Object.entries(GameGISData.paths))',"""Object.entries(GameGISData.paths).sort((a,b)=>Number(a[1][0]==='explore')-Number(b[1][0]==='explore')))"""),
 ('GameSurveyView.reaches(GameMapSurvey,key,kind,p)','GameSurveyView.visibleReaches(seen,key,kind,p)'),
 ('snapshot={sites,fills,waters,','snapshot={sites,fills,waters,titles,labels,'),
 ('[path,ink,owner]','[path,ink,owner,outline]'),('ctx.stroke(path);','ctx.stroke(outline);'),
 ('ctx.stroke(snapshot.border);\n }',"""ctx.stroke(snapshot.border);
  if(k<2.6){
   ctx.textAlign='center';ctx.textBaseline='middle';
   for(const {i,x,y,size,vertical} of snapshot.titles){
    ctx.font='bold '+size+'px serif';ctx.lineWidth=size*.11;
    ctx.strokeStyle='#24160f';ctx.fillStyle='#ffedc4';
    const rows=vertical?[...snapshot.labels[i]]:[snapshot.labels[i]];
    rows.forEach((s,j)=>{
     const row=y+(j-(rows.length-1)/2)*size*1.055;
     ctx.strokeText(s,x,row);ctx.fillText(s,x,row);
    });
   }
  }
 }"""),
 ('for(const p of data.ports)',"""for(const island of Object.values(GameCoasts.islets))line(island,'#fae4a2',1);
  for(const p of data.ports)""")]:
    assert old in html,old
    html=html.replace(old,new)
(dest/'index.html').write_text(html)
print(dest)
