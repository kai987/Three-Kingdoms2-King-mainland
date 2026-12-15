"""Replay the prior scalar checks with fresh source classifications in both builds."""
from pathlib import Path
import runpy

from remake.transport_offer_cache import CityOfferCache

if __name__=='__main__':
    assert __debug__
    if hasattr(CityOfferCache,'source_rows'):
        original=CityOfferCache.source_rows

        def without_reuse(book,state,owner,context):
            # Preserve the lane ledger, all gate checks and the same generation
            # boundaries. Only drop source classifications between plans.
            book.sources=None
            return original(book,state,owner,context)

        CityOfferCache.source_rows=without_reuse
    runpy.run_path(str(Path(__file__).resolve().parents[1]/'observer-supply-allocation/recheck.py'),
                   run_name='__main__')
