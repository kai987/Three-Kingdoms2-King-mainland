"""Fictional personal names and matching regional clerk portraits.

Order is fixed for saved identities. Names are stylised transcriptions,
not attestations of historical individuals. Skills never depend on origin.
"""
from .world_campaign import PARENT, SITES
from .name_book import NAMES, LEGACY_NAMES
from .local_portrait_data import WEIGHTS, PREVIOUS_WEIGHTS, HOME_WEIGHTS

SLOTS = {'male': (1, 2, 3, 6, 7, 8), 'female': (4, 5, *range(9, 21))}


def locale(city_id, camp=None, silk_court=None, *, original=False):
    # Stay local after conquest, promotion, and transfer of an employee.
    if city_id == 'merv':
        return silk_court or 'arsacid'
    if camp and city_id == camp:
        return 'xiongnu'
    if city_id in ('ujjain','paithan','vijayapuri'):
        if not original:
            return city_id
        return 'taxila' if city_id=='ujjain' else 'madurai'
    if city_id in SITES:
        return PARENT.get(city_id,city_id)
    return {'liucheng':'wuhuan','guonei':'goguryeo'}.get(city_id)


def home_face(gender, roll, excluded=()):
    """Draw once from the generic roster, renormalizing after family exclusions."""
    first = 8 if gender == 'female' else 1
    rows = HOME_WEIGHTS[gender == 'female']
    draw = roll % (10000 if not excluded else max(1, sum(
        w for i, w in enumerate(rows, first) if f'clerk-{i:02d}' not in excluded)))
    for slot, weight in enumerate(rows, first):
        key = f'clerk-{slot:02d}'
        if key not in excluded:
            if draw < weight:
                return key
            draw -= weight
    return None


def choose(culture, gender, roll, excluded=(), *, expanded=True):
    """Choose from the measured roster for this save. Remove used family slots before drawing."""
    slots = SLOTS[gender]
    rows = (WEIGHTS if expanded else PREVIOUS_WEIGHTS)[culture][gender == 'female']
    if excluded:
        available = [(slot, key, weight) for slot, (key, weight) in zip(slots, rows)
                     if f'local-{culture}-{key}' not in excluded]
        total = sum(weight for _, _, weight in available)
    else:
        available = ((slot, key, weight) for slot, (key, weight) in zip(slots, rows))
        total = 10000
    if total == 0:
        raise ValueError('No unused local portrait')
    draw = roll % total
    for slot, key, weight in available:
        if draw < weight:
            return NAMES[culture][slot-1], f'local-{culture}-{key}'
        draw -= weight
    raise ValueError('Invalid local portrait weights')
