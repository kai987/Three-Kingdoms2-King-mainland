from transport import *
d=read(D/'national.json')
huai()
river=hun(d['paths'][XP]['p'][-1])
ports(d,river)
valleys(d)
reroute_huai(d)
from ferries import choose
choose(d)
save(OUT/'national.json',d)
save(OUT/'atlas.json',a)
from national_export import export
export(d,OUT/'national.gpkg')
save_grid()
