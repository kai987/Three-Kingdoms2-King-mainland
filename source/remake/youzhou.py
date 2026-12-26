"""Dated district labels and the revised historical Yellow Turban opening.

The campaign file and GIS keys stay immutable. Apply once before indexing the
new opening. An older digest selects the original officer/owner arrangement.
"""
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

SCENARIO = 'mainland184-02'
CHAPTERS = frozenset(('zhuo', 'zoujing', 'guangyang', 'zhoumu'))
WIKISOURCE = 'https://zh.wikisource.org/zh-hant/'


@lru_cache(maxsize=1)
def _rules():
    path = Path(__file__).resolve().parents[2] / 'game/config/campaigns/youzhou-openings.json'
    return json.loads(path.read_bytes())


def annotate(data):
    if 'yan' not in data.get('initial_owners', {}):
        return
    # Apply to the actual scenario and map index, including the 279 supplement.
    # Each catalog owns its copy. Later turns resolve against the live date.
    history = data.setdefault('city_history', {}).setdefault('yan', {})
    info = deepcopy(_rules()['yan'])
    info['sources'].extend(history.get('sources', ()))
    history.update(info)
    date = (data['start_year'], data['start_month'])
    site = next(city for city in data['cities'] if city['id'] == 'yan')
    site['name'] = next(row['zh'] for row in reversed(info['administrative_names'])
                        if tuple(row['from_date']) <= date)


def opening(data, digest):
    if (data['id'] != SCENARIO or (data.get('main_scenario') or {}).get('group') == 'if'
            or data['initial_owners'].get('yan') != 'liu_yan'):
        return digest
    data['youzhou_opening'] = 1
    setup = _rules()['scenarios'][SCENARIO]
    data['initial_owners'].update(setup['initial_owners'])
    summary = setup['summary_i18n'].copy()
    data['main_scenario'].update(summary_i18n=summary, summary=summary['zh-Hant'], setup_basis='youzhou_184')
    posts = {pid: seat for seat, people in setup['rosters'].items() for pid in people}
    ruler = setup['ruler']
    volunteers = len(setup['rosters']['fanyang'])
    rulers = data['faction_rulers']
    del rulers['liu_yan']
    rulers['shu'] = next(p['runtime_id'] for p in data['people'] if p['person_id'] == ruler)
    for faction in data['factions']:
        if faction['id'] == 'liu_yan':
            faction.update(id='shu', name='刘备', captain='刘备', color='#8a8054',
                           city='fanyang', initial_officers=volunteers, standard=['漢', 221, 4])
        elif faction['id'] == 'han':
            faction['initial_officers'] += len(posts) - volunteers
    for officer in data['initial_officers']:
        pid = officer['person_id']
        if pid not in posts:
            continue
        seat = posts[pid]
        officer.update(city=seat, ruler=pid == ruler)
        record = data['era_assignments'][pid]
        owner = data['initial_owners'][seat]
        record.update(city=seat, faction=owner, placement_basis='youzhou_184',
                      placement_review=dict(basis='youzhou_184', historical_certainty='scenario_assignment'),
                      posting_reference=dict(person_id=pid, city=seat, origin=seat, faction=owner, basis='youzhou_184'))
        record['appearance_plan'].update(city=seat, basis='youzhou_184')

    for key, note, ja, sources in [
        ('yan', '二月以漢廷代表地方官府。幽州刺史郭勳、廣陽太守劉衞於四月遇害。鄒靖駐薊為劇本安排。'
         '劉焉一家暫附洛陽漢廷，並無據幽州之意。',
         '2月は漢の地方官府。幽州刺史郭勲と広陽太守劉衛は4月に殺害された。鄒靖を薊、劉焉一家を洛陽に置くのは本作の設定。',
         ('後漢書/卷8', '後漢書/卷75')),
        ('fanyang', '張世平、蘇雙資助劉備募眾。以涿縣作義軍據點，關羽、張飛、簡雍同行。'
         '二月集結為劇本安排，劉備此時未任涿郡太守。',
         '張世平と蘇双の援助で劉備が募兵。涿県に関羽・張飛・簡雍が2月に集まるのは本作の設定。劉備は涿郡太守ではない。',
         ('三國志/卷32', '三國志/卷36', '三國志/卷38')),
    ]:
        history = data['city_history'][key]
        history['opening'] = dict(owner=data['initial_owners'][key], basis='youzhou_184', note=note)
        history['detail_ja'] = history.get('detail_ja', '') + ja
        history['sources'] = [WIKISOURCE + path for path in sources] + [s for s in history['sources'] if isinstance(s, str)]
    return sha256(('youzhou-1:' + digest).encode()).hexdigest()
