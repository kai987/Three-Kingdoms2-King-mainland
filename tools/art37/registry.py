"""Synchronize native side lengths and complete square viewports with rendered images."""
import json,re
from plan import read,d,Path
def update(records):
    for filename in ['game/officer-paintings.js','game/court-rulers.js']:
        f=Path(filename)
        txt=f.read_text()
        def replace(m):
            key=m[1]
            data=json.loads(m[2])
            count=len(data)
            for path,t in records.items():
                who=t['key']
                group=t['group']
                if path.startswith('/assets/frontier/'):continue
                side=t['side']
                if key=='CourtCostumes':
                    if group in ('daily','laterDaily'):data[who][group]=side
                    elif '/ceremony/' in path:data[who]['ceremony']=side
                elif group in ('painting','mainRoyal') and key in ('OfficerPaintings','CourtRulers'):
                    if who in data:data[who]=side
                elif key=='PortraitLater' and group=='later':
                    year,old,_,_,_,flip=data[who]
                    data[who]=[year,side,500,500,1000,flip]
                elif key=='PortraitFraming' and (group in ('painting','mainRoyal') or '/imperial/' in path):
                    if group=='royal':who+='@royal'
                    data[who]=[500,500,1000,data[who][-1]]
            assert len(data)==count
            if key=='CourtCostumes':output=json.dumps(data,separators=(',',':'))
            elif key in ('PortraitFraming','PortraitLater'):
                output='{\n'+',\n'.join(' '+json.dumps(k)+':'+json.dumps(v,separators=(',',':')) for k,v in data.items())+'\n}'
            else:output=json.dumps(data,indent=2 if key=='CourtRulers' else 1)
            return 'globalThis.'+key+'=Object.freeze('+output+');'
        txt=re.sub(r'globalThis\.(OfficerPaintings|CourtRulers|CourtCostumes|PortraitFraming|PortraitLater)=Object.freeze\((\{.*?\})\);',replace,txt,flags=re.S)
        f.write_text(txt)
if __name__=='__main__':update(read(d/'installed.json'))
