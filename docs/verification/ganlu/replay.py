"""Drive the original 249 campaign through both accessions without outside AI orders."""
from pathlib import Path
from unittest.mock import patch

import test_remake_historical_campaigns as fixtures
from remake.campaign import canonical, digest
from remake import history_arc as arc, strategic_ai


def main():
    case = fixtures.HistoricalCampaignTests()
    case.setUp()
    try:
        game = case.opening('249-01', 'wei')
        kind = arc.kind('ganlu')
        print('mainland249-01 / Wei / seed 2026 / normal / Python / no AI orders')
        with patch.object(strategic_ai, '_open_ai_queue'):
            for turn in range(1, 413):
                case.assertEqual(game.state.turn, turn)
                state = game.state
                if state.turn in (1, 208, 409, 412):
                    game = case.resume(game)
                    state = game.state
                    ruler = state.officers[state.extension['leaders']['wei']].person_id
                    expected = {1: 529, 208: 530, 409: 530, 412: 503}
                    case.assertEqual(ruler, arc.pid(expected[state.turn]))
                    print(state.turn, state.year, state.month, state.day, ruler, flush=True)
                if state.turn == 409:
                    choice, = arc.view(game, state)
                    case.assertEqual(choice['kind'], kind)
                    case.assertTrue(choice['can_record'])
                    snapshot = game.export_save(compact=True)
                    output = Path('build/ganlu')
                    output.mkdir(parents=True, exist_ok=True)
                    (output/'may.json').write_text(canonical(snapshot))
                    print('May compact save SHA-256', digest(snapshot))
                    game.command(arc.COMMAND, dict(kind=kind, branch='record'), game.revision)
                    game = case.resume(game)
                    case.assertEqual(game.state.extension['leaders']['wei'], game.catalog.ids[arc.pid(348)])
                    print('May after choice', case.events(game, kind)[0]['details'])
                if state.turn == 412:
                    log = game.state.extension['events']
                    matches = [row for group in ('items', 'milestones') for row in log.get(group, ())
                               if row['kind'] == kind]
                    case.assertEqual(len(matches), 1)
                    case.assertEqual(matches[0]['turn'], 409)
                    case.assertEqual(arc.decisions(game.state)[kind], 'record')
                    print('June historical receipts', len(matches), 'event id', matches[0]['id'])
                    case.assertFalse(game.state.officers[game.catalog.ids[arc.pid(530)]].alive)
                    print('June save SHA-256', digest(game.export_save()))
                    break
                case.advance(game)
                case.arrivals(game)
    finally:
        case.doCleanups()


if __name__ == '__main__':
    main()
