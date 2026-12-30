"""Use the actual 188 campaign and follow the two succession events through October."""
from pathlib import Path
import sys
import json
from unittest.mock import patch

from baseline import DATA, digest
from remake import han_court, history_arc
from remake.session import CampaignSession

sys.path.insert(0, 'tools/economy-balance')
from v3051_validation import resolve_player

OUT = Path('build/han-court')


def run(player, world=False, *, control=False):
    session = CampaignSession([DATA / 'campaigns/188-06.json'], record_journal=False)
    session.command('new', dict(faction=player, seed=18402, full_world=world), 0)
    case = player + ('-world' if world else '') + ('-control' if control else '')
    report = dict(months=[], accessions=[], unmatched=[], stopped=None, saves={})
    issued = set()
    def command(name, payload):
        game = session.game
        game.command(name, payload, game.revision)

    for tick in range(49):
        game = session.game
        state = game.state
        assert state.turn == tick+1 and state.phase == 'city'
        ext = state.extension
        ruler = ext['leaders']['han']
        for e in ext['events']['items']:
            if e['kind']=='succession' and e['factions']==['han'] and e['id'] not in issued:
                issued.add(e['id'])
                report['accessions'].append([e['year'],e['month'],e['person_ids'][0]])
        if state.day == 1:
            report['months'].append([state.year,state.month,ruler,state.cities['henan'].owner,
                                      ruler in game._march_ids(state)])
            if state.year == 189 and state.month in (3,4,8,9,10):
                saved = session.export_save()
                raw = json.dumps(saved,sort_keys=True).encode()
                (OUT / f'{case}-{state.month}.json').write_bytes(raw)
                session.load_save(saved,session.revision)
                assert saved == session.export_save()
                report['saves'][state.month] = digest(raw)
        if tick == 48:
            break
        if player == 'observer':
            command('observe_turn',{})
        else:
            for entry in history_arc.view(session.game, session.game.state):
                command('history_choice', dict(kind=entry['kind'],branch='record'))
            command('end_turn',{})
            resolve_player(session.game, command)
    report['decisions'] = history_arc.decisions(session.game.state)
    if control:
        assert report['accessions'] == [[189,6,han_court.SHAO], [189,9,han_court.XIAN]]
    else:
        expected = [[189,4,han_court.SHAO]]
        if report['months'][-3][2] == 1197:
            expected.append([189,9,han_court.XIAN])
            for key in ('hejin','eunuchs'):
                assert report['decisions'][history_arc.kind(key)] == 'record'
        else:
            # In the frozen world replay Sun Jian takes Luoyang. The ordinary
            # wartime succession is a real event, separate from a court accession.
            expected.append([189,5,'san14-candidate-0521'])
            report['unmatched'].append('Liu Bian lost power before September')
            assert session.game.state.extension['leaders']['han'] == 520
            assert session.game.state.cities['henan'].owner == 'sun_jian'
            assert 1198 not in session.game.state.officers
        assert report['accessions'] == expected, report
        if not world:
            assert len(expected) == 2
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == '__main__':
    if 'control' in sys.argv:
        # Isolate the effect of leaving the emperor eligible for convoy duty.
        with patch.object(han_court, 'reserved_ruler', return_value=None):
            run('han', control=True)
    else:
        run(sys.argv[1], 'world' in sys.argv)
