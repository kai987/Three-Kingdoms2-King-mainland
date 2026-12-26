"""Read available books at the close of actual AI orders with industry planning off."""
from collections import Counter
from unittest.mock import patch
from sample import start,strategy
from remake import command_books,industry_ai

ss=start('observer')
settle=strategy.settle


def check(game,state):
    owners={c.owner for c in state.cities.values() if c.owner!='neutral'}
    available=sorted(k for k in owners if command_books.can_spend(state,k))
    actions=Counter(o['kind'] for v in state.extension['command_books']['factions'].values()
                    for o in v['orders'])
    print(state.turn,len(owners),len(available),available)
    print(sorted(actions.items()))
    settle(game,state)


with patch.object(industry_ai,'plan'),patch.object(strategy,'settle',side_effect=check):
    for _ in range(3):
        ss.game.command('observe_turn',{},ss.game.revision)
