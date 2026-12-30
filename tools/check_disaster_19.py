"""Pair each 1.9 crop ledger with the same 1.8 calendar. No AI orders or online access."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from test_remake_historical_disasters import campaign
from remake import regional_hazards as weather, city_economy


def sample(directory):
    source_hash = sha256((ROOT/'game/data/campaigns/190-01.json').read_bytes()).hexdigest()
    cases = {v:campaign('190-01','dong_zhuo',version=v) for v in (9,10)}
    covered = set()
    for turn in range(1,38):
        rows = {}
        for version,case in cases.items():
            state = case.at(turn)
            game = case.session.game
            data = weather.pool(state)
            hits = weather.current(state)
            if version == 9:
                reference = hits
            else:
                case.assertEqual(hits,reference)
            receipts = [r['details'] for r in state.extension['events']['items']
                        if r['turn']==turn and r['kind']==weather.EVENT]
            case.assertEqual(len(receipts),len({k for d in hits.values() for k in d}) if version==10 else 0)
            covered.update(d['hazard'] for d in receipts)
            rows[version] = dict(crop=data['crop'],reports=receipts,
                                 income=city_economy.monthly_income(game,'jingzhao',state)['grain'],
                                 stored=state.cities['jingzhao'].grain)
            if turn in (1,5,7,14,29,37):
                case.reload(True)
                if directory and version==10 and turn in (5,14,29):
                    with (directory / f'weather-{turn}.json').open('x',encoding='utf-8') as stream:
                        json.dump(case.session.export_save(compact=True),stream,ensure_ascii=False,separators=(',',':'))
        print(json.dumps(dict(scenario='190-01',sha256=source_hash,seed=1,seat='dong_zhuo',turn=turn,
                              date=[state.year,state.month,state.day],hits=hits,jingzhao=rows),
                         sort_keys=True,ensure_ascii=False,separators=(',',':')),flush=True)
    case.assertEqual(covered,set(weather.NAMES))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--examples',type=Path,help='Existing empty directory for three compact saves')
    sample(parser.parse_args().examples)
