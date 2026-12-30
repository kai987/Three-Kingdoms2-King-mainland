"""Road-exposure model for Disaster 1.0. See docs/disaster-10.md.

Synthetic earthquakes are conditioned on a hit along a known land corridor.
A region chooses the epicentre, never the boundary of the affected area.
Magnitude is stored in tenths. Intensity uses the Chinese scale, not JMA.
"""
from math import cos, hypot, pi, radians, sqrt

# Areas in km² of nested VI+, VII+, VIII+, IX+ survey zones. The three
# analogues are Pingyuan, Jishishan and Luding. They are not a universal law.
AREAS = {55: (224, 22), 62: (8364, 1845, 331), 68: (19089, 4393, 785, 280)}
RADII = {m: tuple(round(sqrt(area / pi), 1) for area in bands) for m, bands in AREAS.items()}


def magnitude(draw):
    # Discretize a b=1 Gutenberg-Richter tail conditional on M >= 5.5.
    return 68 if draw < 0.05 else 62 if draw < 0.20 else 55


def intensity(mag, distance):
    for degree, limit in reversed(tuple(enumerate(RADII[mag], start=6))):
        if distance <= limit:
            return degree
    return 0  # Outside the damage model. This does not mean no shaking.


def repair_turns(degree, terrain):
    # VI is shown as exposure only. VII debris, VIII partial collapse,
    # IX major break. Mountainous slopes complicate clearance at VIII.
    if degree < 7:
        return 0
    return min(3, degree - 6 + int(degree == 8 and terrain == 'mountain'))


def interpolate(a, b, t):
    return (a[0] + (b[0]-a[0])*t, a[1] + (b[1]-a[1])*t)


def survey(coords, cities, lines, origin_piece, fraction, mag):
    """Nearest distance to each physical section; never connect crossing lines.

    The catalogue has city coordinates, but no surveyed intermediate points.
    Subdivide each endpoint chord according to the authored section's share
    of the displayed line. Use the shortest containing leg for shared pieces.
    """
    origin = interpolate(*lines[origin_piece][1:], fraction)
    lon_km = 111.195 * cos(radians(origin[1]))

    def xy(point):
        return (point[0]-origin[0])*lon_km, (point[1]-origin[1])*111.195

    return exposure(coords, sorted(cities), lines, xy, lambda d: intensity(mag, d), origin_piece)


def exposure(coords, cities, lines, xy, classify, origin_piece=None):
    """Project both endpoints before finding the nearest point in the intensity field."""
    def distance(start, end):
        a, b = xy(start), xy(end)
        dx, dy = b[0]-a[0], b[1]-a[1]
        den = dx*dx + dy*dy
        t = min(1, max(0, -(a[0]*dx + a[1]*dy)/den)) if den else 0
        return round(hypot(*interpolate(a, b, t)), 3)

    towns = []
    for city in cities:
        degree = classify(round(hypot(*xy(coords[city])), 3))
        if degree:
            towns.append([city, degree])
    damage = []
    for piece, (route, a, b) in lines.items():
        degree = classify(distance(a, b))
        duration = repair_turns(degree, route['terrain'])
        if duration:
            damage.append((piece, route['id'], degree, duration))
    damage.sort(key=lambda hit: (hit[0] != origin_piece, hit[0]))
    return towns, damage
