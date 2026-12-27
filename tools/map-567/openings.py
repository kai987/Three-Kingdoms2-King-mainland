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

def collect(path, mode, contract='civil'):
    session = CampaignSession([path], record_journal=False)
    game = session.game
    game.catalog = session.world_catalog(game.catalog)
    state = game._new('observer', 2026)
    if mode:
        from remake import agriculture
        agriculture.configure(game, state, mode)
        # An explicit counterfactual, not recorded player orders. Hold the
        # portfolio identical between 2 and 3. Do not spend money or move troops.
        if mode >= 2:
            for city in state.cities.values():
                if city.owner == 'neutral':
                    continue
                people = [state.officers[i] for i in city.roster.officer_ids
                          if state.officers[i].health and state.officers[i].alive]
                if people:
                    officer = max(people, key=lambda o: (o.profile.politics, o.profile.intellect))
                    kind = 'water' if agriculture.natural(game.catalog, city.id) < 960 else contract
                    if kind in agriculture.CIVIL and (not agriculture.private_teams(state, city, 1)
                            or agriculture.reformed(game, state, city.owner)):
                        continue
                    agriculture.appoint(state, city, kind, officer.runtime_id)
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
        collect(path, int(sys.argv[1]) if len(sys.argv)>1 else 0,
                sys.argv[2] if len(sys.argv)>2 else 'civil')
