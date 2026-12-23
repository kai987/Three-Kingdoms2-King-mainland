from build_fort_sites import *
from measure import coverage
layers=list(masks())
for v in (812,811.5,811,810.5,810):
 LIMITS['yulin']=(977,806,984,v)
 a=Site(dict(id='yulin',p=[977.498,808.778],core=True,tier='normal'),layers)
 for ix,scale in enumerate(a.scales):
  j=a.scores[ix].argmin()
  rates=[coverage('current',k,'normal',*p[j],scale*.872)[0] for k,p in zip(['eqc','laea'],a.views)]
  print(v,a.xy[j],scale,round(float(a.scores[ix,j]),1),rates)
