"""Diagnostic only: measure a JSON/WASM boundary with the actual July projection inputs."""
import json
from time import perf_counter
from remake import ai_core, winter_forecast

_actual_project = winter_forecast._project
_projections = []
_numeric_seconds = 0.0


def _capture(legs, ordinal, start, flags, visible, ice, conservative, *, meals=None):
    global _numeric_seconds
    now = perf_counter()
    result = _actual_project(legs, ordinal, start, flags, visible, ice, conservative, meals=meals)
    _numeric_seconds += perf_counter() - now
    _projections.append(((legs, ordinal, start, flags, visible, ice, conservative, meals is not None),
                         (result, tuple(meals) if meals is not None else None)))
    return result


winter_forecast._project = _capture


def _compact(rows):
    # Identity sharing only within this packet; all referenced inputs remain alive.
    tables = [[], [], [], []]
    ids = [{}, {}, {}, {}]
    def index(slot, value):
        key = id(value)
        if key not in ids[slot]:
            ids[slot][key] = len(tables[slot])
            tables[slot].append(value)
        return ids[slot][key]
    jobs = [(index(0, legs), ordinal, start, index(1, flags), index(2, visible), index(3, ice),
             conservative, daily) for (legs, ordinal, start, flags, visible, ice, conservative, daily), _ in rows]
    return tables, jobs


def _probe(width):
    prepare = encode = bridge = decode = 0.
    sent = received = calls = 0
    for i in range(0, len(_projections), width):
        a = perf_counter()
        rows = _projections[i:i+width]
        tables, jobs = _compact(rows)
        b = perf_counter()
        raw = json.dumps(dict(op='city_grain_forecasts', opening=0, limit=999999, cities=[],
                              tables=tables, jobs=jobs), separators=(',', ':'), ensure_ascii=False)
        c = perf_counter()
        reply = ai_core._web_call(raw)
        d = perf_counter()
        if json.loads(reply) != {'ok': True, 'value': []}:
            raise ValueError('Empty batch receipt changed')
        # Decode an oracle-sized reply separately. The stub returned no forecast
        # values and did not pay to encode those results or copy them out of WASM.
        reference = json.dumps([result for _, result in rows], separators=(',', ':'))
        e = perf_counter()
        decoded = json.loads(reference)
        f = perf_counter()
        if len(decoded) != len(rows):
            raise ValueError('Wrong result count')
        sent += len(raw.encode())
        received += len(reference)
        calls += 1
        prepare += b-a
        encode += c-b
        bridge += d-c
        decode += f-e
    return dict(calls=calls, input_bytes=sent, modeled_output_bytes=received, prepare_ms=prepare*1000,
                json_input_ms=encode*1000, js_wasm_parse_reply_ms=bridge*1000, oracle_decode_ms=decode*1000)


def _read():
    winter_forecast._project = _actual_project
    trials = {width: [] for width in (1, 32)}
    for width in (1,32,32,1,1,32):
        trials[width].append(_probe(width))
    return dict(functions={}, owners_ms={}, projects=len(_projections), numeric_ms=_numeric_seconds*1000,
                daily_profiles=sum(row[0][-1] for row in _projections), trials=trials)
