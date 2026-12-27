"""Isolate generational pressure without changing the opening city's ownership.

No combat, migration, external grain trade or event-driven appointments. Reuse
the opening monthly income, cap carryover at initial stocks, use the production
calendar for deaths, clerk offers, recruitment, pregnancies, entry and payroll.
"""
from unittest.mock import patch

from remake import (city_economy, civil_staff, command_books, family_ai,
                    grain_flow, households, officers, operations)


def project(game, doc, billed, sample, months):
    state = game.state
    staff = state.extension['civil_staff']
    cities = [c for c in state.cities.values() if c.owner != 'neutral']
    income = {c.id: city_economy.monthly_income(game,c.id,state) for c in cities}
    ceilings = {c.id: (c.gold, c.grain) for c in cities}
    doc['income'] = sum(row['gold'] for row in income.values())
    doc['months'] = months
    for month in range(1, months+1):
        state.phase = 'ai'
        state.day = 21
        state.turn += 2
        command_books.initialize(game, state)
        for c in cities:
            candidate = staff['cities'][c.id]['candidate']
            if candidate and not civil_staff._blocked_reason(game, state, c, c.owner):
                civil_staff.hire(game, state, c.id, candidate['id'], c.owner)
        if doc['arm'] == 'active':
            family_ai.review(game, state)
        state.turn += 1
        state.phase = 'city'
        state.day = 1
        state.month = state.month % 12 + 1
        if state.month == 1:
            state.year += 1
            officers.advance_year(game.all_person_definitions(state),state.officers,
                                  [c.roster for c in state.cities.values()],state.year-1,state.year)
            state.calendar_cursor = state.year
        for c in cities:
            gold, grain = ceilings[c.id]
            c.gold = min(c.gold, gold) + income[c.id]['gold']
            c.grain = min(c.grain, grain) + income[c.id]['grain']
        households.settle(game, state)
        billed.clear()
        with patch.object(grain_flow,'balance',lambda *_: None):
            civil_staff.synchronize(game, state, monthly=True)
        row = sample(game, billed)
        # Store world aggregates only for the panel. Realm gates use full games.
        row['total'] = list(map(sum,zip(*row.pop('realms').values())))
        doc['rows'].append(row)
        if month % 12 == 0:
            households.validate(game,state)
            for key in staff['people']:
                assert operations.command_id(state,key) == (key in state.extension['households']['children'])
    if months > 360:
        families = state.extension[households.FIELD]
        children = families['children']
        generations = {}
        for key, record in sorted(children.items(), key=lambda kv: kv[1]['birth']):
            parents = families['couples'][record['pair']]['parents']
            generations[key] = 1 + max(generations.get(k,0) for k in parents)
        occupied = {key for c in cities for key in c.roster.officer_ids}
        doc['cohorts'] = {i: [sum(n == i for n in generations.values()),
                             sum(n == i and k in occupied for k,n in generations.items())]
                          for i in sorted(set(generations.values()))}
    doc['status'] = 'complete'
