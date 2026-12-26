"""Freeze one year of monthly production with opening population, policies and land held fixed."""
import sys
from pathlib import Path
import json
from remake.session import CampaignSession
from remake import city_economy

def catalogs():
    root = Path('game/data')
    for group in ('campaigns', 'supplements'):
        for filename in json.loads((root / group / 'index.json').read_text())['catalogs']:
            yield root / filename

def collect(path, mode):
    session = CampaignSession([path], record_journal=False)
    game = session.game
    game.catalog = session.world_catalog(game.catalog)
    state = game._new('observer', 2026)
    if mode:
        from remake import agriculture
        agriculture.configure(game, state, mode)
    for key, city in sorted(state.cities.items()):
        if city.owner == 'neutral':
            continue
        grains = []
        for i in range(12):
            years, m = divmod(state.month - 1 + i, 12)
            grains.append(city_economy.monthly_income(game, key, state, date=(state.year+years, m+1))['grain'])
        print(path.stem, key, city.owner, city.gold, city.grain,
              sum(state.officers[i].troops for i in city.roster.officer_ids), *grains, sep='\t')

if __name__ == '__main__':
    print('date', 'city', 'owner', 'gold', 'grain', 'troops', *[f'm{i+1}' for i in range(12)], sep='\t')
    for path in catalogs():
        collect(path, int(sys.argv[1]) if len(sys.argv)>1 else 0)
