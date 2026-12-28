"""Check all old and new slots and optionally install the reviewed direct crops."""
from collections import Counter
import csv
from io import StringIO
from itertools import combinations
import json
from pathlib import Path
from shutil import copyfile
import subprocess
import sys

import cv2
from remake.local_staff import WEIGHTS
from audit import docs, groups, read, sha, work, zone

base = '760bb5702a64b973dece22fbdc6b11f8dce4cf4a'
registry = docs.parent/'art31'


def frozen(name):
    return json.loads(subprocess.check_output(['git','show',f'{base}:{registry}/{name}.json']))


def lines(data):
    return json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('],"','],\n"')+'\n'


def csv_text(rows):
    stream = StringIO()
    csv.writer(stream,lineterminator='\n').writerows(rows)
    return stream.getvalue()


def run(install):
    status = read(work/'measurements.json')
    trials, best, pairs = (status[key] for key in ['trials','best','pairs'])
    before = read(work/'rows.json')
    pages, offsets = read(work/'pages.json'), read(docs/'crops.json')
    keep = {group[0] for group in groups()}
    expected = {who for group in groups() for who in group[1:]}
    assert len(keep)==57 and len(expected)==83 and not keep & expected
    assert set(best)==expected and len(set(best.values()))==len(expected)
    assert len(pairs)==11780 and max(r[3] for r in pairs)<.80
    assert all(a in expected or b in expected for a,b,s,_ in pairs if s>=.80)
    assert set(pages)=={f.stem for f in (work/'raw').glob('*.png')}
    assert set(offsets)<=set(trials)
    inventory = [['sheet','width','height','original_sha256','reference_sha256','prompt_sha256']]
    log = [['cell','person','selected','reason','yaw','pitch','gap_px','eye_y','chin_y','sha256']]
    for page, ids in pages.items():
        raw, ref = (work/folder/(page+'.png') for folder in ['raw','ref'])
        height,width = cv2.imread(str(raw)).shape[:2]
        assert sha(raw)!=sha(ref) and 0<len(ids)<=12
        inventory.append([page,width,height,sha(raw),sha(ref),sha(docs/'prompts'/(page+'.txt'))])
        for idx, who in enumerate(ids):
            cell = f'{page}-{idx+1:02}'
            t = trials[cell]
            assert t['person']==who and sha(work/'candidates'/(cell+'.webp'))==t['sha']
            used = best[who]==cell
            reason = '+'.join(t['issues']) or ('' if used else 'alternate')
            log.append([cell,who,int(used),reason,*(t.get(k,'') for k in ('x','y','gap','eyes','chin','sha'))])
    assert len(log)==len(trials)+1
    portraits, selected = frozen('portraits'), frozen('selected')
    weights = {f'local-{g}-{i}':w for g,pool in WEIGHTS.items() for row in pool for i,w in row}
    current, moves, directions = {}, {}, {}
    for old,row in portraits.items():
        path = Path('game/assets')/row[0]
        who = path.stem
        digest = old
        if who in best:
            cell = best[who]
            t = trials[cell]
            digest = t['sha']
            assert not t['issues'] and digest not in portraits
            page,n = cell.split('-')
            i = int(n)-1
            x,y = t['x'],t['y']
            assert 14<=t['gap']<=27 and abs(x)<=25 and -10<y<=16 and (abs(x)>=10 or y<=0)
            assert zone(x,y)==zone(*row[2:4])
            assert selected[who]==[row[1],zone(x,y),row[2],row[3],old,weights[who]]
            row = [row[0],cell,x,y,page,i,362*(i%4)+44,362*(i//4)+offsets.get(cell,44),274,274]
            selected[who] = [cell,zone(x,y),x,y,digest,weights[who]]
            moves[path]=work/'candidates'/(cell+'.webp')
        if who in before:
            assert before[who]['h']==old and row[8]>=row[9]==274
            directions[who]=zone(*row[2:4])
        assert sha(path) in (old,digest) and digest not in current, path
        current[digest]=row
    assert len(directions)==1240 and len(current)==1275 and len(moves)==83
    assert len(selected)==len(weights)==1220
    ref = Counter(item[0] for item in read(docs.parent/'turn25/officers.json').values())
    ref[4]+=ref.pop(1)
    zones = []
    for sex in (0,1):
        counts = Counter()
        for g,pool in WEIGHTS.items():
            assert sum(w for _,w in pool[sex])==10000
            for i,w in pool[sex]:
                who=f'local-{g}-{i}'
                assert selected[who][1]==directions[who] and selected[who][-1]==w
                counts[directions[who]]+=w
        pct = [counts[i]/(100*len(WEIGHTS)) for i in range(6)]
        assert counts[1]==0 and max(abs(v-100*ref[i]/sum(ref.values())) for i,v in enumerate(pct))<1
        zones.append([round(v,5) for v in pct])
    targeted = {frozenset(ab) for group in groups() for ab in combinations(group,2)}
    changes = [(a,b,f,s) for a,b,f,s in pairs if frozenset((a,b)) in targeted]
    assert len(changes)==len(targeted)
    assert sum(row[2]>=.80 for row in pairs)==50
    assert not any(f>=.8 and frozenset((a,b)) not in targeted for a,b,f,_ in pairs)
    report = {'original':base,'sets':len(keep),'regionalPools':len({i.split('-')[1] for i in expected}),
              'retained':len(keep),'redrawn':len(moves),'trials':len(trials),'allPairs':len(pairs),
              'selectedPairs':len(changes),'regionalPercentBySex':zones,
              'oldPeak':max(r[2] for r in pairs),'newPeak':max(r[3] for r in pairs),
              'countsAt0.80':[sum(r[i]>=.8 for r in pairs) for i in (2,3)]}
    for name in ['gap','x','y','chin']:
        values = [trials[c][name] for c in best.values()]
        report[name]=[min(values),max(values)]
    outputs = {registry/'portraits.json':lines(current),registry/'selected.json':lines(selected),
               docs/'results.json':json.dumps(report,indent=1)+'\n',
               docs/'trials.csv':csv_text(log),docs/'sheets.csv':csv_text(inventory),
               docs/'pairs.csv':csv_text([['a','b','before','after'],*changes]),
               docs/'pages.json':(work/'pages.json').read_text()}
    if install:
        for dest,src in moves.items():
            copyfile(src,dest)
        for f,content in outputs.items():
            f.write_text(content)
    for f,content in outputs.items():
        assert f.read_text()==content,f
    for digest,row in current.items():
        assert digest==sha(Path('game/assets')/row[0])
    print(report)


if __name__=='__main__':
    run(sys.argv[1:]==['--install'])
