"""Extra outer strategic decision timers on top of the broad turn probe."""
import sys
from remake import city_development, diplomacy, diplomacy_ai, domestic, equipment, facilities, treasures

# These same services can also be called from arrivals or view setup.
# The broad timer still sees that time in its original outer owner.
_ai_depth = 0
_broad_ai = strategic_ai.run
def _inside_strategy(*args, **kwargs):
    global _ai_depth
    _ai_depth += 1
    try:
        return _broad_ai(*args, **kwargs)
    finally:
        _ai_depth -= 1
strategic_ai.run = _inside_strategy

def _strategic_stage(obj, name, label):
    original = getattr(obj, name)
    def timed(*args, **kwargs):
        if not _ai_depth:
            return original(*args, **kwargs)
        with _span(label):
            return original(*args, **kwargs)
    setattr(obj,name,timed)

_ai = strategic_ai.StrategicAI
for obj, name, label in (
    (strategic_ai,'_open_ai_queue','AI queue opening'),
    (diplomacy_ai,'orders','diplomacy proposals'),
    (diplomacy,'execute','diplomacy execution'),
    (_ai,'plan','objectives and attack scheduling'),
    (_ai,'leading_attack','leading attack'),
    (_ai,'depart','attack and departure'),
    (_ai,'provisioned','military provisioning'),
    (_ai,'war_budget','war budget'),
    (_ai,'reinforce','reinforcement planning'),
    (_ai,'support_frontline','frontline supply decisions'),
    (_ai,'support_endgame','endgame supply decisions'),
    (_ai,'prepare','military preparation'),
    (_ai,'personnel_or_recruit','recruitment and personnel'),
    (domestic,'prepare_ai','domestic preparation'),
    (domestic,'_hire_staff','automatic personnel'),
    (domestic,'recruitment_preview','recruitment evaluation'),
    (domestic,'training_preview','training evaluation'),
    (domestic,'allocation_preview','allocation evaluation'),
    (domestic,'prioritize_grain','domestic grain priority'),
    (domestic,'finish_faction_turn','faction maintenance'),
    (domestic,'run_automatic','automatic domestic decisions'),
    (domestic,'synchronize','domestic synchronization'),
    (facilities,'synchronize','facilities synchronization'),
    (treasures,'synchronize','treasure synchronization'),
    (facilities,'auto_turn','automatic facility actions'),
    (treasures,'auto_turn','automatic treasure actions'),
    (treasures,'ai_idle_turn','idle treasure actions'),
    (city_development,'auto_turn','automatic development'),
):
    _strategic_stage(obj,name,label)

_items=Counter()
_original_owned=equipment.owned_for
def _owned(game,state,ident):
    frame=sys._getframe(1)
    if not _ai_depth or frame.f_code.co_name!='auto_turn':
        return _original_owned(game,state,ident)
    with _span('AI stored-item previews'):
        rows=_original_owned(game,state,ident)
    _items['calls']+=1
    _items['items']+=len(rows)
    _items['requested_slot_items']+=sum(row['slot']==frame.f_locals['slot'] for row in rows)
    return rows
equipment.owned_for=_owned

_plan=faction_economy.plan
_plan_callers=Counter()
_plan_time=Counter()
def _read_plan(*args, **kwargs):
    name=sys._getframe(1).f_code.co_qualname
    _plan_callers[name]+=1
    start=perf_counter()
    try:
        return _plan(*args, **kwargs)
    finally:
        _plan_time[name]+=(perf_counter()-start)*1000
faction_economy.plan=_read_plan
_broad_read=_read
def _read():
    return dict(_broad_read(),economic_callers=dict(_plan_callers),plan_ms_by_caller=dict(_plan_time),stored_equipment=dict(_items))
