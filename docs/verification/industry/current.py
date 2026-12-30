"""Replay the shipping build on the early, middle and late campaigns."""
from pathlib import Path
from observe import observe
import gc

if __name__=='__main__':
    for name in ('184-02','208-10','279-11'):
        for seed in (3,2026):
            for enabled in ((False,True) if seed==3 else (True,False)):
                observe(next(Path('game/data').glob('*/'+name+'.json')),seed,enabled,3)
                gc.collect()
