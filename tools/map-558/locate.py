"""Match the supplied screenshot's central staircase to an existing survey arc."""
import json
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from scipy.optimize import least_squares

mark = np.array([[249,182],[328,182],[334,196],[362,197],[366,211],[405,211],[411,197],
                 [420,197],[424,211],[450,212],[454,226],[505,226],[512,240],[520,240],
                 [525,226],[536,226],[539,239],[593,240],[598,254],[622,254],[628,268],
                 [651,269],[657,255],[666,255],[670,282],[680,284],[683,312],[695,315],
                 [697,339],[711,342],[713,352],[737,354],[741,381],[752,385],[754,413],
                 [768,428],[769,440],[782,443],[784,470],[797,474],[802,484],
                 [812,487],[813,512],[825,516],[829,529],[840,531],[842,570],[855,575]])
data = json.loads(Path('game/map-survey.js').read_text().split('GameMapSurvey=')[1].strip(';\n'))
# The long step crosses a pinned junction. Match the entire visible chain
# against the vertex cloud rather than assuming that it belongs to one city.
arcs = [np.array(v).reshape(-1,2)/32 for v in data['arcs']]
vertices = np.concatenate(arcs)
tree = cKDTree(vertices)
candidates = np.unique(vertices,axis=0)
def residual(params):
    pts = params[:2]+(mark-mark[0])/params[2]
    return ((pts-vertices[tree.query(pts)[1]])*params[2]).ravel()

fits = []
for scale in [3.625,7.25,14.5]:
    dist = tree.query(candidates[:,None]+(mark-mark[0])/scale,distance_upper_bound=8)[0]
    anchor = candidates[np.argmin(np.mean(dist.clip(0,8)**2,axis=1))]
    fit = least_squares(residual,[*anchor,scale])
    fits.append(fit)
best = min(fits,key=lambda f:f.cost)
q = best.x
closest = tree.query(q[:2]+(mark-mark[0])/q[2])[1]
refs = np.unique(np.searchsorted(np.cumsum(list(map(len,arcs))),closest,side='right')+1)
print('estimated camera',q[:2]+([546,426]-mark[0])/q[2],'pixels per unit',round(q[2],3))
print('arcs',refs,'pixel RMS per axis',round(np.sqrt(np.mean(best.fun**2)),2))
for ref in refs:
    print(ref,sorted({name for d in data['dates'].values() for name,k in d.items()
                      if any(abs(i)==ref for ring in data['shapes'][k][0] for i in ring)}))
assert list(refs)==[587,601,621]
