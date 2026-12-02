"""Public original, opt-in control and legal player inputs for file-based UI acceptance."""
import argparse
from pathlib import Path
import shutil

from common import TOOL_ROOT, to_json
from remake import grain_units, granary_planning, monsoon_cargo
from remake.campaign import digest
from v3081_observe import engine
from v3086_results import read
from v3087_results import movement
from v3089_fixed import authentic
from v3088_fixed import reconcile
from v308_pairs import write


def produce(root,out):
    out.mkdir(parents=True,exist_ok=False)
    manifest=[]
    for lane in ('original','candidate'):
        game=engine('227-02')
        game.load_save(authentic(root,'turn-125.json.gz'),0)
        if lane=='candidate':
            monsoon_cargo.configure(game.state,3089)
            game.validate(game.state)
        for step in range(126,130):
            game.command('observe_turn',{},game.revision)
            save=game.export_save(compact=True)
            if lane=='original':
                assert save==authentic(root,f'turn-{step}.json.gz')
            for compact in (True,False):
                other=engine('227-02');other.load_save(game.export_save(compact=compact),0)
                assert other.to_dict()==game.to_dict()
            if step in (126,128):
                write(out/f'{lane}-{step}.json.gz',save)
            if step==126:
                folder=out/lane;folder.mkdir()
                write(folder/'before.json.gz',save)
                expected=dict(after=[],rng=[],worlds=[],checksums=[],movement=[],posted=[])
            else:
                world=game.to_dict()
                active,moving=movement(world,260)
                expected['after'].append(active);expected['movement'].append(moving)
                expected['worlds'].append(digest(world));expected['rng'].append(world['rng'])
                expected['checksums'].append(game.export_save()['checksum'])
        to_json(folder/'result.json',expected)
        to_json(folder/'browser.json',dict(checksum=expected['checksums'][0]))
        manifest.append([lane,260,3])
    old=root/'raw/fixed'
    for name,ident,count in read(old/'samples.json'):
        if name=='260-126':
            assert read(out/'original/before.json.gz')==read(old/name/'before.json.gz')
            assert read(out/'original/result.json')['worlds']==read(old/name/'result.json')['worlds']
            continue
        folder=out/name
        shutil.copytree(old/name,folder)
        expected=read(folder/'result.json')
        for mode in ('continuous','plain','compact'):
            actual=reconcile(folder,ident,count,mode)
            assert actual['worlds']==expected['worlds'][:count] and actual['rng']==expected['rng'][:count]
        manifest.append([name,ident,count])
    to_json(out/'samples.json',manifest)
    player=engine('263-05')
    settings=read(TOOL_ROOT/'docs/personnel-competition-v3075/opening.json')
    player.command('new',dict(settings,faction='wei',seed=289),0)
    player.command('set_logistics',dict(city='liaodong',policy={'allow_sea':True}),player.revision)
    before=player.export_save(compact=True)
    with grain_units.using(player.state):
        quotes=granary_planning.preview(player,player.state,'wei','donglai',1000,'liaodong')['quotes']
    assert player.export_save(compact=True)==before
    quote,=[q for q in quotes if q.get('monsoon_range')]
    assert quote['monsoon_range']=={'low':100,'high':200}
    write(out/'player.json.gz',before)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args();produce(args.archive,args.out)
