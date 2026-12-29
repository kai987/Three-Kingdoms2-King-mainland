"""Inspect Yiling's legal help in the cash stress replay. Read-only hooks."""
import csv
import gzip
import json
from pathlib import Path
import sys

from remake import ai_garrison, realm_support
from run import execute, ROOT

settle, appoint = realm_support.emergency_pay, ai_garrison.relieve
rows, budgets = [], {}


def inspect_cash(state, groups, accounts, payrolls):
    settle(state,groups,accounts,payrolls)
    if state.cities['yiling'].owner == 'shu':
        budgets[state.turn] = ' '.join(sorted(next((g for g in groups if 'yiling' in g), [])))


def inspect_postings(game,state):
    town = state.cities['yiling']
    if state.day == 1 and town.owner == 'shu':
        due = state.extension.get('payroll',{}).get('shortfalls',{})
        gap = sum(r['gold']-r['gold_paid'] for key in town.roster.officer_ids
                  if (r:=due.get(str(key))) and r['owner']=='shu')
        if gap:
            nearby = set(game._neighbors(town.id,state))
            friends = sorted(k for k,c in state.cities.items() if c.owner=='shu' and k!=town.id)
            rows.append(dict(turn=state.turn,year=state.year,month=state.month,roster=len(town.roster.officer_ids),
                         short=gap,cash=town.gold,other=' '.join(friends),
                         otherCash=sum(state.cities[k].gold for k in friends),
                         neighbors=' '.join(k for k in friends if k in nearby),
                         fiscalGroup=budgets.get(state.turn,'')))
    return appoint(game,state)


if __name__=='__main__':
    realm_support.emergency_pay, ai_garrison.relieve = inspect_cash, inspect_postings
    dst = Path('build/s27/enclave')
    assert not execute(dst,'212-06',18402,23,4)
    f = '18402/23/212-06.json.gz'
    assert json.load(gzip.open(dst/f)) == json.load(gzip.open(ROOT/'raw/4'/f))
    with Path(sys.argv[1]).open('w',newline='') as stream:
        out = csv.DictWriter(stream,list(rows[0]),lineterminator='\n')
        out.writeheader()
        out.writerows(rows)
