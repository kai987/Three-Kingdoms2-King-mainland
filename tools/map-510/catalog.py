"""Link individual scene plates to their original 90 research rows."""
import csv,json
from pathlib import Path
from collections import defaultdict
v=Path('docs/verification/map-510')
old=v.parent/'map-508'
base=list(csv.DictReader((old/'coverage.csv').open(encoding='utf-8-sig')))
rows=list(csv.DictReader((old/'timeline.tsv').open(),delimiter='\t'))
idx={r['image']:r for r in rows}
code=[]
for line in Path('tools/map-510/episodes.txt').read_text().splitlines():
    i,g,date,zh,ja,faction,_=line.split('|')
    chapter=base[int(g)-1]['chapter']
    key='record-'+i
    assert key not in idx
    idx[key]=dict(scenario=chapter,image=key,faction=faction,group=g,type='history')
    prefix=date[:3]+'年・'
    code.append('  '+json.dumps([chapter,key,date,prefix+zh,prefix+ja,faction],ensure_ascii=False,separators=(',',':'))+',')
p=Path('game/loading-cover.js')
s=p.read_text()
start='  // Map 5.10 individual scenes, tools/map-510/catalog.py'
end='  // End Map 5.03 scenes.'
s=s.split(start if start in s else end)[0]+start+'\n'+'\n'.join(code)+'\n'+end+s.split(end)[1]
p.write_text(s)
# Independent running order for all 24 historical chapters. IF retain their order.
order="""zhang-jiao @ changshe 101 guangzong 3 102 4
@ 5 103 6 104 105 7 106
@ 107 9 108 10 109
@ 11 110 12 111 13 112
@ 14 113 15 114 194 16 115
spring-town @ 116 18 195 19 117 20
118 @ 22 119 120 23
baima 123 26 122 124 121 @ 125 27 28 126
@ 127 30 128 31 129
winter-beacon 130 @ longzhong 33 131 34 132
river-dusk 36 changban 134 135 133 136 38 137 40 196 138 red-fleet @ 42 43 44 45
@ 47 198 48 139
140 @ 51 143 141 50 142 52 144
145 53 xiaoyao @ 55 146
56 147 148 149 @ 58 150
61 151 199 @ white-robes 152 153 62 154
@ yiling 64 155 65 200
@ 197 67 156 68 157
@ eight-formations 158 159 160 71 70 161 163 72 162
wooden-ox 74 @ 164 165 166 75
@ 168 167 77 169 171 79 170 78
@ 172 176 177 173 82 178 183 184 179 174 180 181 175 182 ganlu 81
185 85 @ 187 186 86 188 189 87 190
@ 191 192 89 193 90""".splitlines()
chapters=list(dict.fromkeys(r['scenario'] for r in rows))
assert len(order)==24 and len(chapters)==30
out=[]
for chap,seq in zip(chapters,order+['@']*6):
    for k in seq.split():
        key=chap[8:] if k=='@' else f'record-{int(k):03}' if k.isdigit() else k
        assert idx[key]['scenario']==chap
        out.append(idx.pop(key))
assert not idx and len(out)==208
with (v/'timeline.tsv').open('w') as f:
    c=csv.DictWriter(f,list(out[0]),delimiter='\t',lineterminator='\n')
    c.writeheader()
    c.writerows(out)
# Several chapters recount the same scene. Reference its one edition across rows.
refs={1:['zhang-jiao','guangzong'],17:['spring-town'],31:['winter-beacon'],32:['longzhong'],
      34:['river-dusk','record-036'],36:['record-131'],40:['river-dusk'],54:['xiaoyao'],63:['221-07'],
      69:['eight-formations'],74:['wooden-ox']}
with (v/'coverage.csv').open('w',encoding='utf-8-sig') as f:
    c=csv.writer(f,lineterminator='\n')
    c.writerow(['group','chapter','topic','individual_scenes','references'])
    for r in base:
        keys=[v['image'] for v in out if v['group']==r['group'] or v['image'] in refs.get(int(r['group']),[])]
        assert r['art'] in keys
        c.writerow([r['group'],r['chapter'],r['topic'],' '.join(keys),r['references']])
