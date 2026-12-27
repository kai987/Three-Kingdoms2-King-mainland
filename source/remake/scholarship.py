"""School charges and dated intellect. Original catalogs remain immutable."""
from dataclasses import replace
from .officers import experience_tier

LEGACY = 'tk2-facilities-v1'
CURRENT = 'tk2-facilities-v2'
CAP = 85
# Last admissible intellect, starting tuition, inclusive pre-scaling roll.
BANDS = ((30, 90, 5, 9), (60, 60, 8, 12), (84, 30, 6, 10))
STEP = 10
# Milestone years are game estimates. See docs/verification/map-567.
PATHS = {
    'san14-candidate-0656': ((0, 40), (208, 46), (214, 50), (215, 55)),  # 張飛
    'san14-candidate-0988': ((0, 68), (208, 76), (210, 84), (215, 87), (219, 89)),  # 呂蒙
    'san14-candidate-0412': ((0, 44), (208, 48), (210, 53)),  # 蔣欽
}


def gain(roll):
    return (33 * roll + 50) // 100


def quote(officer, bonus):
    before = officer.profile.intellect
    if before is None or before >= CAP:
        return None
    _, tuition, low, high = band(before)
    tier = experience_tier(officer.experience)
    minimum, maximum = min(CAP-before, gain(low)), min(CAP-before, gain(high))
    return dict(id=officer.runtime_id, before=before, gain_min=minimum, gain_max=maximum,
                after_min=before+minimum, after_max=before+maximum, gold=tuition+STEP*tier,
                tier=tier, tuition=tuition, bonus=bonus)


def band(before):
    return next(row for row in BANDS if before <= row[0])


def enabled(catalog, state):
    return (state.extension.get('facilities', {}).get('schema') == CURRENT
            and state.extension.get('lifespan') != 'none'
            and catalog.data.get('main_scenario', {}).get('group') != 'if')


def path(catalog, state, ident):
    record = getattr(catalog, 'by_id', {}).get(ident)
    if not record:
        return ()
    track = PATHS.get(record['person_id'])
    if not track or catalog.profiles[ident].intellect != track[-1][1] or not enabled(catalog, state):
        return ()
    return track


def rating(track, year):
    return next(score for since, score in reversed(track) if since <= year)


def base(catalog, state, ident):
    profile = catalog.profiles[ident]
    track = path(catalog, state, ident)
    if not track or state.year >= track[-1][0]:
        return profile
    return replace(profile, intellect=rating(track, state.year),
                   basis=dict(profile.basis, intellect='historical_career'))


def refresh(game, state, *, opening=False):
    """Runs at opening and at the annual cursor only. Late arrivals use base directly."""
    if not enabled(game.catalog, state):
        return
    for pid, track in PATHS.items():
        if not opening and not any(state.calendar_cursor < year <= state.year for year, _ in track):
            continue
        ident = game.catalog.ids.get(pid)
        officer = state.officers.get(ident)
        if officer is None:
            continue
        before = officer.profile.intellect
        officer.profile = game.person_profile(state, ident)
        if not opening and officer.alive and before != officer.profile.intellect:
            game._note(state, f'{game.catalog.name(ident)}・{state.year}　知 {before} → {officer.profile.intellect}')
