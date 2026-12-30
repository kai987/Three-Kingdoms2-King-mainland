"""Build replay windows for published browser controls and verify downloaded state."""
import argparse
import gzip
import json
from pathlib import Path
from common import to_json
from remake.campaign import digest, verified_save_content
from v3081_observe import engine
from v3086_results import read


def snapshot(payload, march):
    state=verified_save_content(payload)['state']
    c=state['cities']
    ext=state['extension']
    active=next((r for r in ext['travel']['marches'] if r['id']==march),None)
    return dict(turn=state['turn'],world=digest(state),rng=state['rng'],
        stock=c['wuling']['grain'],received=517 in c['lingling']['roster']['officer_ids'],
        troops=state['officers']['517']['troops'],
        old_rules=[ext.get(k,0) for k in ('monsoon_cargo_rules_version','monsoon_followup_rules_version')],
        unit=None if active is None else dict(people=active['officers'],source=active['source'],
                target=active['target'],eta=active['arrival_turn'],remaining=active['supply']['remaining']))


def fixtures(fixed,out):
    out.mkdir(parents=True,exist_ok=True)
    samples=[]
    for lane in ('official','3089','30810'):
        for policy in ('normal','delay-same','delay'):
            case=fixed/f'{lane}-{policy}'
            before=read(case/('before.json.gz' if policy=='normal' else 'after-121.json.gz'))
            start=verified_save_content(before)['state']['turn']
            end=121 if policy=='normal' else 122
            # The 120 advance creates #337, and the 121 advance receives him in turn 122.
            march=337 if policy=='normal' else 339
            name=f'{lane}-{policy}'
            folder=out/name
            folder.mkdir(exist_ok=True)
            if lane=='official' and policy=='normal' or lane=='30810' and policy=='delay-same':
                game=engine('208-10')
                game.load_save(before,0)
                before=game.export_save()
            # Plain saves retain the game export order, including the order of city reports.
            input_file = folder / 'before.json.gz'
            encoded = json.dumps(before, ensure_ascii=False, separators=(',', ':')).encode()
            input_file.write_bytes(gzip.compress(encoded, mtime=0))

            # The browser and the native reference must start from exactly the same file.
            serialized = read(input_file)
            native = engine('208-10')
            native.load_save(serialized, 0)
            expected = [snapshot(serialized, march)]
            for turn in range(start, end + 1):
                native.command('observe_turn', {}, native.revision)
                saved = native.export_save(compact=True)
                step = snapshot(saved, march)
                historical = snapshot(read(case/f'after-{turn}.json.gz'), march)
                assert step == historical, (name, turn, 'input differs from historical replay')
                expected.append(step)
                native.load_save(saved, native.revision)
            assert not expected[0]['received'] and expected[-1]['received'] and expected[-1]['unit'] is None
            samples.append(dict(name=name,march=march,input_version=before['version'],expected=expected))
    to_json(out/'samples.json',samples)


def verify(suite, actual):
    samples=read(suite/'samples.json')
    records=read(actual/'checks.json')
    assert len(samples)==len(records)
    for s,record in zip(samples,records):
        assert record['name']==s['name'] and not record['errors']
        for want in s['expected'][1:]:
            downloaded=read(actual/f"{s['name']}-{want['turn']}.json")
            got = snapshot(downloaded, s['march'])
            assert got == want, (s['name'], want['turn'], {
                key: (want[key], got[key]) for key in want if want[key] != got[key]
            })
    return len(records)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['make','verify']);p.add_argument('input',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args()
    if a.command=='make':fixtures(a.input,a.out)
    else:print('Verified browser windows:',verify(a.input,a.out))
