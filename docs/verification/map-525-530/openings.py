import json, subprocess, gc
from pathlib import Path
from remake.campaign import Campaign,Catalog
from remake.military_map import snapshot
from remake.march_core import using_backend
data=Path('game/data')
names=[name for sub in ['campaigns','supplements'] for name in json.load(open(data/sub/'index.json'))['catalogs']]
js="""global.window={document:{readyState:'loading',addEventListener(){}}}; require('./game/loading-cover.js'); console.log(JSON.stringify(process.argv.slice(1).map(k=>window.GameLoadingCover.scenarioLead('mainland'+k))))"""
leads=json.loads(subprocess.check_output(['node','-e',js]+[Path(n).stem for n in names]))
def exercise(name,lead):
    g=Campaign(Catalog(data/name),record_journal=False)
    g.command('new',dict(faction=lead,seed=2026),0)
    state=g.state
    before=g.export_save()
    v=snapshot(g,state,g.revision)['council']
    assert v==snapshot(g,state,g.revision)['council']
    assert before==g.export_save()
    cities={c for c in state.cities if state.cities[c].owner==lead}
    assert set(v['economy'])==cities
    assert set(v['ports']).issubset(cities)
    alt=g.catalog.data['main_scenario']['group']=='if'
    assert len(v['chapters'])==(0 if alt else 58)
    city=next((k for k in sorted(cities) if state.cities[k].gold >=150),None)
    if city:
        g.command('strategy',dict(city=city,action='workshop'),g.revision)
        saved=g.export_save()
        clone=Campaign(g.catalog,record_journal=False)
        clone.load_save(g.export_save(compact=True),0)
        assert clone.export_save()==saved
    print(json.dumps([name,lead,len(cities),len(v['ports']),len(v['chapters']),city]),flush=True)
with using_backend('python'):
    for n,l in zip(names,leads,strict=True):
        exercise(n,l)
        gc.collect()
