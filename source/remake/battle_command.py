"""Per-contact troop attributes. No campaign mutation, RNG or persistent cache."""
from typing import NamedTuple

NEUTRAL = 50
BASE = 1000
# Ordinary squads use one common proficiency band in the soldier kernel.
REGULAR = 80


def profile_rating(profile):
    value = getattr(profile, 'leadership', None)
    return NEUTRAL if value is None else value


def rating(officer):
    return profile_rating(officer.profile)


def scale(leadership):
    """Per mille, shared by attack against field/fortified troops and defence."""
    return BASE + 6 * (leadership - NEUTRAL)


class Panel(NamedTuple):
    leadership: int = NEUTRAL
    counter: int = BASE
    synergy: int = 0
    ally: int | str | None = None

    @property
    def power(self):
        return scale(self.leadership)*(100+self.synergy)//100


NEUTRAL_PAIR = (Panel(), Panel())


def governor(state, city):
    row = getattr(state, 'extension', {}).get('treasury', {}).get('cities', {}).get(city, {})
    return row.get('governor')


def resistance(state, city):
    officer = state.officers.get(governor(state, city))
    return scale(rating(officer)) if officer else BASE


def panels(state, battle, units, *, fort=None, grid=None):
    """One batch for a decision or view. Only the home garrison on a fort counters."""
    ratings = {u['id']: rating(state.officers[u['id']]) for u in units}
    posts = set()
    if fort is not None or grid is not None:
        for unit in battle['defenders']:
            ident = unit['id']
            if ident in ratings and (ident == fort or (grid and grid.tile_class(battle, unit) == 5)):
                posts.add(ident)
    counter = BASE
    if posts:
        ident = governor(state, battle['target'])
        guard = scale(ratings[ident]) if ident in ratings else resistance(state, battle['target'])
        counter = (BASE + guard) // 2
    from . import officer_bonds
    pairs=officer_bonds.support(state,battle,ratings)
    return {i: Panel(v,counter if i in posts else BASE,*pairs.get(i,(0,None))) for i,v in ratings.items()}


def losses(amount, command):
    """One half-up division; apply the troop cap and guard separately."""
    acting, target = command
    divisor = target.power * BASE
    return (amount * acting.power * acting.counter + divisor // 2) // divisor


def burst(profile):
    """Base of a direct troop-damaging tactic. Accuracy is still intellect-based."""
    return (6 * profile.martial_strength + 4 * profile.intellect) // 5


def wins_at_sea(state, fleet, guard, strength, defence, stages=0):
    """Keep stages and grain pricing independent of the two command multipliers."""
    attack = scale(rating(state.officers[fleet['captain']]))
    defend = (scale(rating(state.officers[guard['captain']])) if guard
              else resistance(state, fleet['target']))
    return strength * attack + stages * BASE > defence * defend
