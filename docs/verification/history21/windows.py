"""Isolated rule matrix. Pin predecessors and geography, not a continuous playthrough."""
from copy import deepcopy
from pathlib import Path

from remake import history_arc as arc, historical_campaigns, grain_units
from remake.session import CampaignSession

SCENARIOS = {
    '184-02': 'scarves guangzong zhangjue steppe',
    '188-06': 'hejin eunuchs capital',
    '191-10': 'lubu changan',
    '200-01': 'sunce sunquan xuyou wuchao',
    '208-10': 'huang fire',
    '219-07': 'floodfan white maicheng wei han khan',
    '221-07': 'baidi regent',
    '227-02': 'jieting masu chencang wuyin qishan wu',
    '234-02': 'wuzhang weiyan kebineng',
    '238-01': 'himiko seal jlongxi jtao jescort',
    '249-01': 'jniutou jxiping jnanan jdidao jtaoxi jduan jluo jhouhe sima wangling guanqiu dan',
    '263-05': 'yinping chengdu zhonghui jin fleet jiahq jianye',
}


def fixture(game, story):
    state = deepcopy(game.state)
    state.year, month = divmod(story.start, 12)
    state.month = month + 1
    start = game.catalog.data
    state.turn = (story.start - (start['start_year']*12+start['start_month']-1))*3+1
    state.player = story.seats[0][1]
    x = state.extension
    receipts = x.setdefault(arc.RECEIPTS, {})
    if story.key in arc.EXISTING:
        receipts[arc.EXISTING[story.key]] = 1
    parents = [arc.PARENTS.get(story.key)]
    if story.key in ('fleet','jianye'):
        parents.append('jin')
    for parent in filter(None, parents):
        receipts[arc.kind(parent)] = 1
        x['events']['items'].append(dict(kind=arc.kind(parent), details=dict(branch='record')))
    for city, faction in story.seats:
        state.cities[city].owner = faction
    if story.key in arc.SURRENDER:
        state.cities['hanzhong' if story.key=='chengdu' else 'wujun'].owner = 'wei'
    for person, faction, ruler in story.cast:
        ident = game.catalog.ids[person]
        assert state.officers[ident].alive
        state.officers[ident].faction_id = faction
        if ruler:
            x['leaders'][faction] = ident
    return state


def check(game, story, branch):
    state = fixture(game, story)
    with grain_units.using(state):
        choices = {r['kind']: r for r in arc.view(game, state)}
        assert choices[story.kind]['can_record']
        before = state.rng.draws
        arc.execute(game, state, dict(kind=story.kind, branch=branch))
        row = state.extension['events']['items'][-1]
        assert row['kind'] == story.kind and row['details']['branch'] == branch
        assert before == state.rng.draws
        assert not any(r['kind'] == story.kind for r in arc.view(game,state))
        historical_campaigns.validate_event(game.catalog, state, row)
        if branch == 'record' and story.key in arc.DEATH:
            assert not state.officers[game.catalog.ids[arc.pid(arc.DEATH[story.key])]].alive
        if branch == 'record' and story.key in arc.SURRENDER:
            assert all(c.owner != story.seats[0][1] for c in state.cities.values())
        return row['details']


seen = set()
for date, keys in SCENARIOS.items():
    session = CampaignSession([Path('game/data/campaigns')/(date+'.json')],record_journal=False)
    session.command('new',dict(faction='observer',full_world=True,seed=2026),0)
    for key in keys.split():
        story = arc.STORIES[arc.kind(key)]
        assert story.kind not in seen
        seen.add(story.kind)
        for path in ('record','diverge'):
            print(date, key, path, end=' ', flush=True)
            print(check(session.game, story, path), flush=True)
assert seen == arc.STORIES.keys() and len(seen) == 56
