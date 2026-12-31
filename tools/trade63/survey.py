"""Compare one-batch public sell inquiries on identical opening inventories."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
from hashlib import sha256
from pathlib import Path
import sys

from remake import agriculture, civilian_market, industry, merchandise, session, workforce
from run import D, PLAN


def survey(case):
    session.configure_game_process()
    opts = json.loads(Path(PLAN['options']).read_text())[1]
    folder = 'supplements' if case == '279-11' else 'campaigns'
    ss = session.CampaignSession([Path('game/data')/folder/(case+'.json')], record_journal=False)
    ss.command('new', dict(opts,faction='observer',difficulty='normal',lifespan='historical',seed=2026),0)
    game = ss.game
    st = game.state
    p = industry.pool(st)

    def digest():
        return sha256(json.dumps(ss.export_save(compact=True),sort_keys=True).encode()).hexdigest()

    holds, batch = industry.incoming(p), workforce.index(st,p)
    stock = [(k, g) for k,t in p['towns'].items() if st.cities[k].owner != 'neutral'
             for g in sorted(t['stock']) if g != 'grain']
    readings = {}
    for key in ['control','candidate']:
        if key == 'candidate':
            civilian_market.enable(st,1)
        before = digest()
        bids = {}
        with agriculture.reading_duty(game,st):
            for k,g in stock:
                choices = list(merchandise.buyers(game,st,p,st.cities[k],g,1,holds,batch=batch))
                bids[k+'|'+g] = [len({q['target'] for q in choices}),
                                 max((len(q['cargo'][0]['legs']) for q in choices),default=0)]
        assert before == digest()
        readings[key] = dict(sha=before,bids=bids)
    print(case,len(stock),*[sum(bool(n) for n,_ in arm['bids'].values()) for arm in readings.values()],flush=True)
    return case,readings


if __name__ == '__main__':
    with ProcessPoolExecutor(max_workers=int(sys.argv[1])) as pool:
        rows = dict(pool.map(survey,Path(PLAN['cases']).read_text().splitlines()))
    (D/'survey.json').write_text(json.dumps(rows, sort_keys=True, separators=(',',':'))+'\n')
