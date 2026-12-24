"""Independent expected title sequence. Preserve all 46 pre-existing bindings."""
from pathlib import Path
import json,csv
v=Path('docs/verification/map-508')
cast=json.loads(Path('tools/map-507/cast.json').read_text())
# Each line below keeps the legacy cover and episode faction contracts.
legacy={
 '184':'zhang-jiao @ changshe:han guangzong',
 '196':'spring-town @','200':'baima @','207':'winter-beacon:wei @ longzhong',
 '208':'river-dusk:wei changban:shu red-fleet @',
 '215':'xiaoyao:wei @','219':'@ white-robes:wu','221':'@ yiling:wu',
 '227':'@ eight-formations','234':'wooden-ox @','249':'@ ganlu',
}
# Order within chapters is separately curated (prequels and postwar scenes
# may predate/follow the date on the scenario button).
order={
 '184':'zhang-jiao @ changshe guangzong 3 4',
 '188':'@ 5 6 7','190':'@ 9 10','191':'@ 11 12 13','194':'@ 14 15 16',
 '196':'spring-town @ 18 19 20','198':'@ 22 23','200':'baima 26 @ 27 28',
 '202':'@ 30 31','207':'winter-beacon @ longzhong 33 34',
 '208':'river-dusk 36 changban 38 40 red-fleet @ 42 43 44 45',
 '211':'@ 47 48','212':'@ 51 50 52','215':'53 xiaoyao @ 55',
 '217':'56 @ 58','219':'61 @ white-robes 62','221':'@ yiling 64 65',
 '225':'@ 67 68','227':'@ eight-formations 71 70 72','234':'wooden-ox 74 @ 75',
 '238':'@ 77 79 78','249':'@ 82 ganlu 81','263':'85 @ 86 87','279':'@ 89 90',
}
rows=list(csv.DictReader((v/'coverage.csv').open(encoding='utf-8-sig')))
events={r['art']:r for r in rows}
art=Path('tools/map-508/scenes.txt').read_text().splitlines()
seen=set()
with (v/'timeline.tsv').open('w') as f:
    print('scenario','image','faction','group','type',sep='\t',file=f)
    for chapter,_,lead,_,alt in sorted(cast,key=lambda c:(c[4],c[0])):
        year=chapter[8:11]
        prev={k.split(':')[0]:k.split(':')[1] if ':' in k else lead for k in ('@' if alt else legacy.get(year,'@')).split()}
        seq=('@' if alt else order[year]).split()
        assert [k for k in seq if not k.isnumeric()]==list(prev),chapter
        for k in seq:
            if k in prev:
                key=chapter[8:] if k=='@' else k
                faction=prev[k]
            else:
                key=f'record-{int(k):03}'
                faction=art[int(k)-1].split('|')[3]
            e=events.get(key)
            assert not e or e['chapter']==chapter
            assert key not in seen
            seen.add(key)
            print(chapter,key,faction,e['group'] if e else '-', 'IF' if alt else 'history',sep='\t',file=f)
assert len(seen)==108 and len(events)==90 and seen>=set(events)
print('108 artworks, 90 records matched')
