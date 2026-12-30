"""Conditional historical accessions after a change of control at court."""

from . import officer_relations


_DEPOSITIONS = {
    # Take the enthronement month when the records give separate removal and accession dates.
    (254, 10): ('wei', 'san14-candidate-0529', 'san14-candidate-0346', 'san14-candidate-0530'),  # 三國志卷04
    (258, 10): ('wu', 'san14-candidate-0578', 'san14-candidate-0569', 'san14-candidate-0548'),  # 三國志卷48
}


def process(game, state):
    """Apply a documented change if the court still matches at the month boundary."""
    if state.year == 189:
        from . import han_court
        return han_court.process(game, state)
    month = state.year, state.month
    rule = _DEPOSITIONS.get(month)
    if month == (260, 6):
        # Sima Zhao holds power between the assassination and Cao Huan's accession.
        # A different route to the same leader must not trigger the enthronement.
        from . import history_arc
        event = history_arc.kind('ganlu')
        capital = state.cities.get('henan')
        if (not capital or capital.owner != 'wei'
                or event not in state.extension.get(history_arc.RECEIPTS, {})
                or history_arc.decisions(state).get(event) != 'record'):
            return
        regent = history_arc.pid(history_arc.HEIRS['ganlu'])
        rule = ('wei', regent, regent, history_arc.pid(503))
    if rule is None:
        return
    faction, previous, regent, successor = rule
    ruler_id, regent_id, successor_id = (game.catalog.ids.get(pid) for pid in (previous, regent, successor))
    ruler, official = (state.officers.get(ident) for ident in (ruler_id, regent_id))
    if faction == 'wu' and ruler is not None and ruler.faction_id == 'sun_jian':
        faction = 'sun_jian'
    if (faction in state.extension['pending_succession']
            or not any(city.owner == faction for city in state.cities.values())):
        return
    leaders = state.extension['leaders']
    if ruler_id is None or successor_id is None or leaders.get(faction) != ruler_id:
        return
    if not all(officer is not None and officer.alive and officer.faction_id == faction
               for officer in (ruler, official)):
        return
    marching = game._march_ids(state)
    if ruler_id in marching or successor_id in marching:
        return

    from .succession import admit_nominee
    if not admit_nominee(game, state, faction, successor_id):
        return
    leaders[faction] = successor_id
    ruler.loyalty = min(99, ruler.loyalty)
    state.officers[successor_id].loyalty = 100
    officer_relations.apply_faction(game, state, faction)
    game._note(state, f'{game.person_name(state, successor_id)}接任势力主将。')
