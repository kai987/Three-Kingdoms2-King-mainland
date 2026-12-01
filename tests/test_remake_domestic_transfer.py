"""Controlled cargo/transfer integration on the ordinary campaign services."""
from copy import deepcopy
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'source'), str(ROOT / 'tools/economy-balance')]
from remake import command_books, compact_save, domestic_transfer, grain_units, logistics, logistics_strategy
from remake import transport_capacity, transport_coordination
from remake.campaign import Catalog, digest
from remake.errors import GameError
from remake.march_core import backend_status
from campaign_fixtures import controlled_catalog
from common import HeadlessCampaign
from v3073_bindings import encoded
from v3073_protocol import config, controlled_event, shared_directory
from v3073_trace import AUTO, DANGEROUS, ELIGIBLE, PRESENT, RATIONS, SAFE, EligibilityTrace, brief_march, snapshot
from v3072_evidence import spans

SOURCE, TARGET, OWNER = 'xiangyang', 'nanjun', 'shu'
FIXTURE_SCOPE = dict(owner=OWNER, source=SOURCE, target=TARGET, purchase_target=TARGET, officers=[])
UNSET = object()


def controlled_rules():
    return config()[0]['controlled']


def persist(label, record):
    # Per-test identities are printed by ordinary CI. Local receipts remain separate from source.
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        root = shared_directory() / 'controlled-receipts'
        root.mkdir(parents=True, exist_ok=True)
        with (root / (label + '.json')).open('xb') as stream:
            stream.write(encoded(record))
    print('V3073_CONTROL ' + json.dumps(dict(label=label, **record['summary']), sort_keys=True))


def fixture(label, version, people):
    controlled_event('runner', label, operation='new')
    specification = controlled_rules()
    data = controlled_catalog().data
    data['initial_owners'][TARGET] = OWNER
    if people == 3:
        data['initial_officers'] = [row for row in data['initial_officers']
                                    if row['person_id'] != specification['negative_omits']]
    with TemporaryDirectory(prefix='v3073-catalog-') as directory:
        path = Path(directory) / 'fixture.json'
        path.write_bytes(encoded(data))
        game = HeadlessCampaign(Catalog(path), record_journal=False)
    parameters = dict(faction=OWNER, seed=specification['seed'])
    if version is not UNSET:
        parameters[domestic_transfer.FIELD] = version
    game.command('new', parameters, 0)
    actual = {game.state.officers[ident].person_id: game.state.officers[ident].troops
              for ident in game.state.cities[SOURCE].roster.officer_ids}
    expected = dict(specification['positive_people'])
    if people == 3:
        del expected[specification['negative_omits']]
    if actual != expected:
        raise AssertionError(('Unexpected controlled participants', actual, expected))
    policy = {name: specification[name] for name in
              ('reserve_officers', 'reserve_gold', 'reserve_grain', 'reserve_reserves', 'target_officers')}
    game.command('set_logistics', dict(city=SOURCE, policy=dict(policy, enabled=True, target_city=TARGET)),
                 game.revision)
    escort = next(ident for ident, person in game.state.officers.items()
                  if person.person_id == specification['escort'])
    payload = dict(source=SOURCE, target=TARGET, officers=[escort], route_mode=specification['mode'],
                   cargo=specification['cargo'])
    return game, payload


def dispatch(game, payload, label):
    controlled_event('service', label, service='dispatch_transport')
    game.command('dispatch_transport', payload, game.revision)
    row, = game.state.extension['logistics']['convoys']
    if (row['status'] != 'outbound' or set(row['officers']) != set(payload['officers'])
            or not set(row['officers']).issubset(game._march_ids(game.state))):
        raise AssertionError('Official dispatch did not retain escort custody')
    return row


def traced_automatic(game, state, label, *, non_grain=False):
    _, _, binding = config()
    trace = EligibilityTrace(binding, scope=FIXTURE_SCOPE)
    controlled_event('service', label, service='auto_dispatch_city')
    with trace.installed(), grain_units.using(state):
        trace.begin('controlled', label, 1)
        result = logistics.auto_dispatch_city(game, state, SOURCE, non_grain=non_grain)
        coverage = trace.end()
    spans(trace.rows, coverage)
    row, = trace.calls
    if row['result']['value'] is not result:
        raise AssertionError('Recorded return does not equal official service')
    return result, row, coverage


def calendar(game, action, label, payload=None):
    controlled_event('entered', label, action=action, turn=game.state.turn)
    try:
        game.command(action, payload or {}, game.revision)
    except BaseException as exc:
        controlled_event('failed', label, action=action, message=str(exc))
        raise
    controlled_event('committed', label, action=action, turn=game.state.turn)


def full_envelope(game, value, *, compact):
    envelope = game.export_save()
    envelope.pop('checksum')
    envelope['state']['extension'][domestic_transfer.FIELD] = value
    if compact:
        envelope = compact_save.pack(envelope)
    return dict(envelope, checksum=digest(envelope))


def restore(game, envelope, label):
    controlled_event('runner', label, operation='restore', version=envelope['version'])
    other = HeadlessCampaign(game.catalog, record_journal=False)
    other.load_save(envelope, 0)
    return other


class DomesticTransferRulesTests(unittest.TestCase):
    def test_real_dispatch_then_separate_transfer_or_shared_retention_stop(self):
        backend = backend_status()['engine']
        reports = {}
        for name, people, version in (('off4', 4, UNSET), ('on4', 4, 3073),
                                      ('off3', 3, 0), ('on3', 3, 3073)):
            with self.subTest(case=name, backend=backend):
                reports[people, version == 3073] = self.scenario(backend + '-' + name, people, version)
        for people in (3, 4):
            if (people, False) in reports and (people, True) in reports:
                self.assertEqual(reports[people,False]['comparable_post_dispatch'],
                                 reports[people,True]['comparable_post_dispatch'])

    def scenario(self, label, people, version):
        game, payload = fixture(label, version, people)
        opening = deepcopy(game.state)
        treasury = snapshot(game.state, SOURCE)
        convoy = dispatch(game, payload, label)
        state = game.state
        before = deepcopy(state)
        after_dispatch = snapshot(state, SOURCE)
        self.assertEqual(transport_capacity.dispatch_count(state, state.cities[SOURCE].id), 1)
        self.assertEqual(after_dispatch['orders'] - treasury['orders'], 1)
        for field, loaded in payload['cargo'].items():
            debit = loaded + (convoy['journeys'][0]['supply']['loaded'] if field == 'grain' else 0)
            self.assertEqual(treasury[field] - after_dispatch[field], debit)
        self.assertEqual(set(game._march_ids(state)), set(payload['officers']))
        result, checked, coverage = traced_automatic(game, state, label)
        self.assertEqual([item['reason'] for item in checked['preview']], ['already_dispatched'])
        self.assertEqual(coverage['eligibility_counts']['remake.logistics.preview:entered'], 1)
        self.assertEqual('candidate' in checked, version == 3073)
        self.assertEqual(result, version == 3073 and people == 4)
        # Compare the paired post-dispatch business state without the candidate field.
        matched_state = asdict(before)
        matched_state['extension'].pop(domestic_transfer.FIELD, None)
        evidence = dict(opening=treasury, after_dispatch=after_dispatch, convoy=deepcopy(convoy),
                        comparable_post_dispatch=digest(matched_state), auto=checked, coverage=coverage)
        if not result:
            self.assertEqual(state, before)
            if version == 3073:
                checked_transfer, = checked['transfers']
                self.assertEqual(checked_transfer['marks']['slots']['slots'], 0)
                self.assertEqual([row['function'] for row in checked_transfer['calculations']], [PRESENT])
                self.assertEqual(checked_transfer['calculations'][0]['value'], 2)
                self.assertEqual(checked_transfer['calculations'][0]['absent_from_source'], payload['officers'])
                self.assertNotIn('travel', checked_transfer['marks'])
            else:
                self.assertFalse(checked['transfers'])
            evidence['summary'] = dict(result='retained' if version == 3073 else 'disabled', people=people)
            persist(label, evidence)
            return evidence

        transfer, = state.extension['travel']['marches']
        new = brief_march(transfer)
        self.assertEqual(checked['transfers'][0]['created']['id'], new['id'])
        self.assertEqual(len(checked['transfers']), 1)
        self.assertEqual([n for n in checked['transfers'][0]['calculations'] if n['function'] == PRESENT][0]['value'], 3)
        self.assertEqual(new['path'], controlled_rules()['expected_quote']['path'])
        self.assertEqual(transfer['quote']['days'], controlled_rules()['expected_quote']['days'])
        self.assertEqual(new['kind'], 'transfer')
        self.assertEqual(len(new['officers']), 1)
        self.assertTrue(set(new['officers']).isdisjoint(payload['officers']))
        self.assertEqual(len(state.cities[SOURCE].roster.officer_ids) - len(game._march_ids(state)), 2)
        self.assertEqual(command_books.remaining(before, OWNER)-command_books.remaining(state, OWNER), 1)
        self.assertEqual(after_dispatch['grain'] - state.cities[SOURCE].grain, new['loaded'])
        self.assertEqual(state.extension['logistics'], before.extension['logistics'])
        self.assertEqual(state.rng, before.rng)
        again = deepcopy(state)
        result, repeated, _ = traced_automatic(game, state, label)
        self.assertFalse(result)
        self.assertEqual(state, again)
        self.assertEqual(repeated['transfers'][0]['marks']['slots']['slots'], 0)
        self.assertEqual(repeated['transfers'][0]['marks']['slots']['inbound'], 1)
        self.assertEqual(repeated['transfers'][0]['calculations'][0]['absent_from_source'],
                         [ident for ident in state.cities[SOURCE].roster.officer_ids
                          if ident in {*payload['officers'], *new['officers']}])
        game.validate(state)
        def paid_boundary(value, compact):
            envelope = full_envelope(game, value, compact=compact)
            restored = restore(game, envelope, label)
            self.assertEqual(domestic_transfer.enabled(restored.state), value == 3073)
            if value:
                self.assertEqual(restored.to_dict(), game.to_dict())
                self.assertEqual(restored.export_save(compact=compact), game.export_save(compact=compact))
                return restored
            else:
                actual = restored.to_dict()
                expected = game.to_dict()
                expected['extension'].pop(domestic_transfer.FIELD)
                self.assertEqual(actual, expected)
                self.assertNotIn(domestic_transfer.FIELD, actual['extension'])
        compact = backend_status()['engine'] == 'rust'
        resumed = paid_boundary(3073, compact)
        paid_boundary(0, compact)
        evidence['same_turn_retry'] = repeated
        evidence['save_format'] = 'compact' if compact else 'full'
        evidence['boundaries'] = self.boundaries(game, opening, before, payload, label)
        records = []
        # Continue the restored campaign through the same formal player calendar.
        with logistics_strategy.observing(lambda kind, row: records.append(dict(deepcopy(row), event=kind))):
            for _ in range(controlled_rules()['positive_calendar_cycles_max']):
                calendar(resumed, 'end_turn', label)
                calendar(resumed, 'ai', label, {'turn': resumed.state.turn})
                if resumed.state.phase == 'arrivals':
                    calendar(resumed, 'arrivals', label)
                if new['officers'][0] in resumed.state.cities[TARGET].roster.officer_ids:
                    break
        reached, = [row for row in records if row['event'] == 'unit_meal_settled'
                    and row['unit_kind'] == 'march' and row['unit_id'] == new['id'] and row['reached_route_endpoint']]
        received, = [row for row in records if row['event'] == 'road_march_transition'
                     and row['unit_id'] == new['id'] and row['action'] == 'city_received']
        self.assertEqual(received['city'], TARGET)
        self.assertGreaterEqual(received['tick'], reached['tick'])
        self.assertEqual(received['stored_grain'], reached['remaining_rations'])
        self.assertEqual({str(row['id']): row['troops'] for row in received['people']}, new['departure_troops'])
        for ident in new['officers']:
            self.assertNotIn(ident, resumed._march_ids(resumed.state))
            self.assertNotIn(ident, resumed.state.cities[SOURCE].roster.officer_ids)
            self.assertIn(ident, resumed.state.cities[TARGET].roster.officer_ids)
        self.assertTrue(domestic_transfer.enabled(resumed.state))
        evidence.update(march=new, result_events=records,
                        summary=dict(result='received', physical_tick=reached['tick'], received_tick=received['tick'],
                                     remaining_grain=received['stored_grain'], member=new['officers'][0], bag_grain=new['loaded']))
        persist(label, evidence)
        return evidence

    def boundaries(self, game, opening, dispatched, payload, label):
        checks = {}
        def denied(name, state, preview='already_dispatched', transfer=False, *, non_grain=False):
            before = deepcopy(state)
            result, read, covered = traced_automatic(game, state, label + '-' + name, non_grain=non_grain)
            self.assertFalse(result, name)
            self.assertEqual(state, before, name)
            self.assertEqual([row['reason'] for row in read['preview']], [preview], name)
            self.assertEqual(bool(read['transfers']), transfer, name)
            checks[name] = dict(call=read, coverage=covered)
            return read
        def policy(state):
            return state.extension['logistics']['cities'][SOURCE]['policy']
        for key in ('gold', 'grain', 'reserves'):
            state = deepcopy(dispatched)
            setattr(state.cities[SOURCE], key, policy(state)['reserve_'+key]-1)
            read = denied('floor-' + key, state)
            self.assertIn('candidate', read)
            self.assertNotIn('passed_floors', read['candidate'])
        equal = deepcopy(dispatched)
        for key in ('gold', 'grain', 'reserves'):
            setattr(equal.cities[SOURCE], key, policy(equal)['reserve_'+key])
        checked = denied('equal-floors-then-rations', equal, transfer=True)
        self.assertTrue(any(row['function'] == RATIONS and row['value'] > 0
                            for row in checked['transfers'][0]['calculations']))
        empty = deepcopy(dispatched)
        while command_books.can_spend(empty, OWNER, 'dispatch_transport'):
            command_books.spend(empty, empty.cities[SOURCE], 'transfer')
        self.assertNotIn('candidate', denied('books', empty, preview='command_books'))
        wrong = deepcopy(dispatched)
        policy(wrong)['target_city'] = 'nanyang'
        self.assertNotIn('slots', denied('hostile-target', wrong, transfer=True)['transfers'][0]['marks'])
        exhausted = deepcopy(dispatched)
        policy(exhausted)['target_officers'] = game._city_occupancy(exhausted, exhausted.cities[TARGET])
        self.assertEqual(denied('fulfilled-demand', exhausted, transfer=True)['transfers'][0]['marks']['slots']['wanted'], 0)
        size = game._city_occupancy(dispatched, dispatched.cities[TARGET])
        with patch.object(game.catalog, 'rules', replace(game.catalog.rules, city_officer_capacity=size)):
            reported = denied('full-target', deepcopy(dispatched), transfer=True)
        self.assertEqual(reported['transfers'][0]['marks']['slots']['room'], 0)
        unhealthy = deepcopy(dispatched)
        for ident in unhealthy.cities[SOURCE].roster.officer_ids:
            unhealthy.officers[ident].health = 0
        recorded = denied('no-eligible', unhealthy, transfer=True)
        self.assertEqual([row['value'] for row in recorded['transfers'][0]['calculations']
                          if row['function'] == ELIGIBLE], [[]])
        # Controlled route inputs isolate the two existing guard outcomes.
        with patch.object(logistics, '_safe_options', return_value=[]):
            recorded = denied('no-route', deepcopy(dispatched), transfer=True)
        self.assertIn((SAFE, False), [(row['function'], row['value'])
                                      for row in recorded['transfers'][0]['calculations']])
        actual_path = game._travel_path
        def dangerous_path(state, source, target, owner, mode='fastest', **kw):
            quote = actual_path(state, source, target, owner, mode, **kw)
            if source == SOURCE and target == TARGET and quote:
                quote = deepcopy(quote)
                quote['routes'][0].update(mode='sea')
            return quote
        # First keep the actual safe transport quote. Present the transfer's
        # second, different path quote as unsafe in this isolated guard case.
        with grain_units.using(dispatched):
            safe = logistics._safe_options(game, dispatched, dispatched.cities[SOURCE],
                                            dispatched.cities[TARGET], policy(dispatched))
        self.assertTrue(safe)
        with patch.object(logistics, '_safe_options', return_value=safe), \
                patch.object(game, '_travel_path', side_effect=dangerous_path):
            recorded = denied('risk', deepcopy(dispatched), transfer=True)
        self.assertIn((DANGEROUS, True), [(row['function'], row['value'])
                                          for row in recorded['transfers'][0]['calculations']])

        self.assertNotIn('candidate', denied('non-grain', deepcopy(dispatched), non_grain=True))
        coordinated = deepcopy(dispatched)
        transport_coordination.initialize(coordinated, transport_coordination.VERSION)
        self.assertNotIn('candidate', denied('coordination', coordinated))
        capped = deepcopy(opening)
        transport_capacity.initialize(capped, transport_capacity.VERSION, dict.fromkeys(transport_capacity.FEATURES, False))
        with grain_units.using(capped):
            controlled_event('service', label, service='dispatch_303')
            logistics.dispatch(game, capped, payload, OWNER)
        self.assertNotIn('candidate', denied('capacity', capped))
        for value in (True, False, None, '3073', -1, 3072, 3073.0):
            before = game.export_save()
            controlled_event('rejected_input', label, variant=repr(value))
            with self.assertRaises(GameError):
                game.command('new', dict(faction=OWNER, seed=4059, **{domestic_transfer.FIELD: value}), game.revision)
            for compact in (False, True):
                with self.assertRaises(GameError):
                    game.load_save(full_envelope(game, value, compact=compact), game.revision)
            self.assertEqual(game.export_save(), before)
        return checks
