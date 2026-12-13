"""Untimed same-state audit. Reprice every certified offer, including dated returns."""
from collections import Counter
import json
from pathlib import Path
import sys
from remake import regional_procurement as market, winter_forecast as forecast
from remake.campaign import Campaign
from enumeration import observe


def audit(path):
    by_turn={}
    command=Campaign.command
    stats=Counter()

    def run(self,name,*args,**kwargs):
        if name=='observe_turn':
            stats.clear()
            turn=self.state.turn
        result=command(self,name,*args,**kwargs)
        if name=='observe_turn':
            by_turn[turn]=stats.copy()
        return result

    Campaign.command=run
    planner=market.Planner
    sources=planner._sources
    page=planner.prepare_page
    book=planner._route_book
    def prepare(self,targets,sources,*args,**kwargs):
        stats['pages']+=1
        if hasattr(self,'_prepared_books') and sources is not None and len(sources)<len(self.holdings):
            stats['filter_visits']+=len(self.holdings)
        return page(self,targets,sources,*args,**kwargs)

    def scan(self,*args,**kwargs):
        rows=kwargs.get('holdings')
        stats['source_visits']+=len(self.holdings if rows is None else rows)
        return sources(self,*args,**kwargs)

    def routes(self,*args,**kwargs):
        stats['book_lookups']+=1
        return book(self,*args,**kwargs)

    planner.prepare_page,planner._sources,planner._route_book=prepare,scan,routes
    if hasattr(forecast,'ClearPrices'):
        cls=forecast.ClearPrices
        init,get=cls.__init__,cls.get

        def begin(self,game,state):
            init(self,game,state)
            self.checked_state=state
            stats['batches']+=1

        def verify(self,route,offset):
            got=get(self,route,offset)
            if got is None:
                stats['fallback']+=1
            else:
                for conservative in (False,True):
                    baseline=forecast._estimate_uncached(self.game,self.checked_state,route,
                                                         start_in=offset,conservative=conservative)
                    assert got==baseline and tuple(got.items())==tuple(baseline.items())
                stats['certified']+=1
                stats['dated']+=int(offset>0)
                stats['overnight']+=int(got['extra_days']>0)
            return got

        cls.__init__,cls.get=begin,verify
    rows=observe(path)
    return [dict(turn=r['turn'],save=r['save'],rng=r['rng'],counts=by_turn[r['turn']]) for r in rows]


if __name__=='__main__':
    assert __debug__
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))
