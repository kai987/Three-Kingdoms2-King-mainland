"""Disaster 1.2. Local effects over the existing 1.1 shaking field.

The rates are tunable campaign parameters. A report covers one ten-day slot.
The secondary effect modifies the one debit, never another pass over a city.
"""
from hashlib import sha256

from . import city_development, public_granary, seismic_recovery, seismic_belts

VERSION = 3
# Intensity VI, VII, VIII, IX+. Losses per 10,000 before mitigation.
GRAIN = (50, 300, 900, 2000)
RESIDENTS = (0, 60, 200, 500)
EVACUATIONS = (20, 120, 400, 900)
DAMAGE = (1, 4, 10, 20)
# Additional grain, displaced population and facility damage for one hazard.
EXTRA = {'none': (0, 0, 0), 'landslide': (100, 40, 2), 'debris_flow': (250, 80, 4),
         'flood': (400, 40, 3), 'fire': (600, 20, 3)}
FIELDS = {'city', 'stock', 'residents', 'preparedness', 'prior_damage', 'level',
          'secondary', 'grain_loss', 'population_loss', 'damage_added'}
AFTER_FIELDS = FIELDS | {'unrepaired', 'extra_damage'}


def _roll(seed, event, city, cause):
    key = f'disaster-1.2|{seed}|{event}|{city}|{cause}'
    return int.from_bytes(sha256(key.encode()).digest()[:4], 'big') % 10_000


def secondary(catalog, seed, event, month, day, city, degree, residents, preparedness):
    """Screen slope, riverbank and settlement separately, in that order."""
    if degree < 7:
        return 'none'
    mountain = catalog.map_cities[city]['terrain'] == 'mountain'
    latitude = catalog.data['city_coordinates'][city][1]
    wet = (4 <= month <= 9 if latitude < 30 else 6 <= month <= 9)
    severity = degree - 6
    if mountain and _roll(seed, event, city, 'slope') < 1800 * severity:
        if wet and _roll(seed, event, city, 'rain') < 3500:
            return 'debris_flow'
        return 'landslide'
    # Never add an earthquake inundation on the regular monthly flood check.
    scheduled = day == 1 and month in catalog.data.get('facility_rules', {}).get('flood_months', (5, 6, 7))
    if wet and not scheduled and city in catalog.disaster_river_cities:
        bank = _roll(seed, event, city, 'bank')
        # Better protection can avert a breach. It must not turn an averted
        # breach into a more costly fire on the same seed.
        if bank < 1200 * severity:
            return 'flood' if bank < 12 * severity * (100-preparedness//2) else 'none'
    if (residents >= 10000 and _roll(seed, event, city, 'ignition')
            < (5 if wet else 15) * severity * (100-preparedness//2)):
        return 'fire'
    return 'none'


def estimate(catalog, seed, event, month, day, city, degree, *, stock, residents,
             preparedness, prior_damage, level, unrepaired=None, credit=None, guard=None, revised=False, unit=city_development.POPULATION_UNIT):
    """Integer settlement from pre-shock facts. Also used for read-only save checks."""
    from . import granary_safety
    hazard = secondary(catalog, seed, event, month, day, city, degree, residents, preparedness)
    extra_grain, extra_population, extra_damage = EXTRA[hazard]
    i = degree-6
    residual = 100 - preparedness*2//3
    grain = (stock * (GRAIN[i]+extra_grain) * residual * (100-10*level) // 100_000_000
             if credit is None else granary_safety.debit(stock, GRAIN[i]+extra_grain, credit, guard))
    rates = EVACUATIONS if revised else RESIDENTS
    displaced = residents * (rates[i]+extra_population) * residual // (1_000_000*unit) * unit
    damage = min(50-prior_damage, ((DAMAGE[i]+extra_damage)*residual+99)//100)
    loss = dict(city=city, stock=stock, residents=residents, preparedness=preparedness,
                prior_damage=prior_damage, level=level, secondary=hazard,
                grain_loss=grain, population_loss=displaced, damage_added=damage)
    if credit is not None:
        loss.update(credit=credit, guard=guard)
    if unrepaired is not None:
        # Only outstanding structural damage increases vulnerability. The
        # increment is included in the single debit, not another hazard roll.
        extra = min(50-prior_damage-damage, (unrepaired*(degree-5)+11)//12)
        loss.update(unrepaired=unrepaired, extra_damage=extra, damage_added=damage+extra)
    return loss


def apply(game, state, report):
    """The road disaster clock owns this call. No movement or road rolls here."""
    from . import granary_safety
    buildings = state.extension['facilities']
    levels = state.extension.get(public_granary.POOL, {}).get('levels', {})
    development = state.extension['city_development']['cities']
    sites = seismic_recovery.sites(state) if 'aftershock' in report else None
    losses = []
    for key, degree in report['towns']:
        city, site, district = state.cities[key], buildings['cities'][key], development[key]
        exposure = {}
        if granary_safety.enabled(state):
            exposure = granary_safety.protection(state, key, 'quake', 100-site['preparedness']*2//3,
                                                  levels.get(key, 0))
        result = estimate(game.catalog, state.seed, report['event'], state.month, state.day, key, degree,
                          **exposure, revised=seismic_belts.refugees(state), unit=seismic_belts.population_step(state), stock=city.grain, residents=district['population'], preparedness=site['preparedness'],
                          prior_damage=site['damage'], level=levels.get(key, 0),
                          unrepaired=sites.get(key, {}).get('damage', 0) if sites is not None else None)
        if exposure:
            rate = GRAIN[degree-6]+EXTRA[result['secondary']][0]
            cause = 'quake_'+result['secondary'] if result['secondary'] in ('fire', 'flood') else 'quake'
            granary_safety.charge(state, city, 'quake', rate, exposure=exposure, cause=cause,
                                  assessed=result['grain_loss'])
        else:
            city.grain -= result['grain_loss']
        district['population'] -= result['population_loss']
        site['damage'] += result['damage_added']
        if degree >= 7 and 'harvest' in buildings:
            buildings['harvest']['disasters'][key] = state.year
        losses.append(result)
    report['losses'] = losses


def validate(catalog, state, row, *, replay=False):
    """Validate shape on commands. On load, verify arithmetic against the receipt."""
    from . import granary_safety
    report = row['details']
    losses = report.get('losses')
    if type(losses) is not list or len(losses) != len(report['towns']):
        raise ValueError('Earthquake city receipt count')
    levels = state.extension.get(public_granary.POOL, {}).get('levels', {})
    after = 'aftershock' in report
    fields = AFTER_FIELDS if after else FIELDS
    if granary_safety.enabled(state):
        fields = fields | {'credit', 'guard'}
    for loss, (key, degree) in zip(losses, report['towns']):
        if (type(loss) is not dict or set(loss) != fields or loss['city'] != key
                or type(loss['secondary']) is not str or loss['secondary'] not in EXTRA
                or any(type(n) is not int or n < 0 for field, n in loss.items()
                       if field not in ('city', 'secondary'))
                or loss.get('guard', 0) > 15000 or loss.get('credit', 0)+loss['stock'] > public_granary.LIMIT
                or loss['grain_loss'] > loss['stock'] or loss['stock'] > public_granary.LIMIT
                or not city_development.valid_population(loss['residents'],state)
                or loss['population_loss'] > loss['residents']
                or loss['population_loss'] % seismic_belts.population_step(state)
                or loss['preparedness'] > 100 or loss['prior_damage'] + loss['damage_added'] > 50
                or after and (loss['unrepaired'] > loss['prior_damage']
                              or loss['extra_damage'] > loss['damage_added'])
                or loss['level'] > levels.get(key, 0)):
            raise ValueError('Earthquake city receipt')
        if replay:
            expected = estimate(catalog, state.seed, report['event'], row['month'], row['day'], key, degree,
                                credit=loss.get('credit'), guard=loss.get('guard'),
                                unrepaired=loss.get('unrepaired'), revised=seismic_belts.refugees(state), unit=seismic_belts.population_step(state),
                                **{k: loss[k] for k in ('stock', 'residents', 'preparedness', 'prior_damage', 'level')})
            if loss != expected:
                raise ValueError('Earthquake city loss mismatch')
