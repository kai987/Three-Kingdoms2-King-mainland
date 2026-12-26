"""Compare the same land pixels across four delivered map editions."""
import csv
import sys
from pathlib import Path

import cv2
import numpy as np

cv2.setNumThreads(1)
src = Path(sys.argv[1] if len(sys.argv)>1 else 'build/m553/preview')
sites = ('jiangling','orkhon','pataliputra','kabul','liaodong','gujarat','funan','yediao','ili')
seasons = ('spring','summer','autumn','winter')
with Path('build/m553/samples.tsv').open('w') as f:
    writer = csv.writer(f,delimiter='\t',lineterminator='\n')
    writer.writerow(('location','season','land_proxy_px','mean_G_minus_R','mean_light','pale_cool_percent'))
    for i,site in enumerate(sites):
        maps = [cv2.imread(str(src/f'{i}-{key}.webp')) for key in seasons]
        assert all(a.shape==(768,1280,3) for a in maps)
        b,g,r = cv2.split(maps[2].astype('i2'))
        land = ~((b>r+18)&(g>r+14))
        for key,a in zip(seasons,maps):
            b,g,r = a[land].astype('f4').T
            green, light = (g-r).mean(), (.3*r+.59*g+.11*b).mean()
            pale = ((b>135)&(g>135)&(r>135)&(b>r-25)).mean()
            writer.writerow((site,key,int(land.sum()),f'{green:.2f}',f'{light:.2f}',f'{100*pale:.2f}'))
