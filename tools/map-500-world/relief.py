"""Survey relief over a wider footprint than a tree, field or individual ledge."""
from survey import np, cv2, root, shape

# All three bands are sampled by world location, including the tile bleed.
# Pool survey heights, excluding seafloor depressions from the land lighting.
dem = np.memmap("build/m426/height.raw", "<i2", "r", shape=shape)
grid = np.empty((1800,1872), "f")
for y in range(0,1800,90):
    heights = np.maximum(dem[y*8:(y+90)*8],0).astype("f")
    grid[y:y+90] = cv2.resize(heights,(1872,90),interpolation=cv2.INTER_AREA)

def blur(a,sigma):
    return cv2.GaussianBlur(a,(0,0),sigma)

smooth = blur(grid,1.7)
broad = blur(smooth,7)
variance = np.maximum(0,blur(smooth**2,7)-broad**2)
deviation = np.sqrt(variance)
# Normalised topographic position: above (+) or below (-) nearby terrain.
ridge = np.tanh((smooth-broad)/(38+.8*deviation))
dy,dx = np.gradient(smooth)
light = np.tanh((dy+dx)/(55+.39*deviation))
for k,a in [("ridge",ridge),("light",light),("mass",deviation)]:
    assert np.isfinite(a).all()
    a.astype("<f4").tofile(root/(k+".raw"))

# The input relief band is a moving 7x7 min/max. A single isolated DEM
# outlier produces an exact square in that band. Keep the survey intact:
# select landscape families at brush scale, using median local prominence
# and a bounded residual. Fine light and shade still use the native grid.
rel = np.memmap("build/m426/relief.raw", "<u2", "r", shape=shape)
grade = np.memmap("build/m426/slope.raw", "<u2", "r", shape=shape)
texture = np.empty_like(grid)
for y in range(0,1800,90):
    rows = slice(y*8,(y+90)*8)
    local = rel[rows].astype("f") + .7*grade[rows]
    texture[y:y+90] = cv2.resize(local,(1872,90),interpolation=cv2.INTER_AREA)
med = cv2.medianBlur(texture,3)
bounded = med+np.clip(texture-med,-45,45)*.42
blur(bounded,.88).astype("<f4").tofile(root/"texture.raw")
blur(grid,.70).astype("<f4").tofile(root/"elevation.raw")

# Distances in world units. Fixed to the 208 survey, never ownership, so a
# siege or a projection switch cannot cause the countryside to change.
from survey import original
from scipy.spatial import cKDTree
points = [v[0] for v in original()['dates']['20810']['sites'].values()]
tree = cKDTree(points)
ys,xs = np.indices(grid.shape)
dist,_ = tree.query(np.stack((xs+.5,ys+.5),axis=-1))
dist.astype('<f4').tofile(root/'settlement.raw')
