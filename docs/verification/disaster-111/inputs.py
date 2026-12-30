from test_remake_historical_disasters import campaign
import json,sys,pathlib
for name,seed,seat in [('190-01',63996,'observer'),('194-06',151514,'observer'),('190-01',63996,'ma_teng')]:
    for v in (0,12):
        r=campaign(name,seat,version=v)
        r.open(seed,v,seat)
        r.reload(True)
        save=r.session.export_save(compact=True)
        path=pathlib.Path(sys.argv[1])/f'{name}-{seat}-{v}.json'
        path.write_text(json.dumps(save,sort_keys=True,separators=(',',':')),encoding='utf8')
