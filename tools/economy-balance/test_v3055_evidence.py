"""Tests of the capture boundary and the mathematical audit on real source slices."""
from collections import defaultdict
import gzip
from io import StringIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from v3055_capture import Capture, freeze
from v3055_road_counts import analyze
from v3055_verify import actual_city_meal, audit_refill, need_channel, original_stream_audit


FIXTURE = Path(__file__).with_name('fixtures')/'v3055-historical-slices.json'
CASES = json.loads(FIXTURE.read_bytes())


class DecisionEvidenceTests(unittest.TestCase):
    def test_original_record_receipts_detect_serialization_or_order_mismatch(self):
        from v3055_replay import OriginalStream
        cases=defaultdict(list)
        for row in CASES['B2-212']['rows']:
            cases[row['commit']].append(json.dumps(row,separators=(',',':'))+chr(10))
        ordered=''.join(line for batch in cases.values() for line in batch)
        sink=OriginalStream(StringIO(ordered))
        for command,batch in cases.items():
            sink.begin(command)
            for event in batch:
                sink.write(event)
            sink.finish()
        sink.verify_terminal()
        receipts=[dict(command=k,legacy=v) for k,v in sink.commands.items()]
        _, proof=original_stream_audit(gzip.compress(ordered.encode()),receipts)
        self.assertEqual(proof[-1],4)
        self.assertEqual(proof[1],sink.stream_hash.hexdigest())
        broken=''.join(reversed(ordered.splitlines(keepends=True)))
        with self.assertRaisesRegex(ValueError,'original ordered records'):
            original_stream_audit(gzip.compress(broken.encode()),receipts)

    def test_road_target_can_hit_same_condition_twice(self):
        raw=CASES['B2-212']['rows']
        counts, _, targets, examples = analyze(raw)
        self.assertEqual([rec['sequence'] for rec in examples],[92761,93984])
        self.assertEqual(len(targets),2)
        self.assertEqual((counts['searches'],counts['opportunities'],counts['evaluated_conditions']),(4,2,4))
        self.assertEqual(counts['conditions'],{'receiver_funded':4})
        with self.assertRaisesRegex(ValueError,'Missing or duplicate opportunity'):
            analyze(raw[1:])

    def test_observer_request_is_not_an_ai_plan_or_road_offer(self):
        observer=next(row for row in CASES['B1-211']['rows'] if row['kind']=='military_request_opened')
        self.assertEqual((observer['episode'],observer['tick']),('219:2',522))
        origin={'site':'army_relief.requirement','stack':['observer_v212.PublishedMeasurements.before_meal']}
        self.assertEqual(need_channel(origin),'observer_calculation')
        origin.update(stack=['army_relief.Planner.__init__','domestic.run_automatic'])
        self.assertEqual(need_channel(origin),'actual_ordinary_relief')
        origin.update(site='route_safety.Planner.offers',stack=['route_safety.open_ai'])
        self.assertEqual(need_channel(origin),'road_rescue')

    def test_actual_refill_with_protection_off_and_later_nonzero_city_meal(self):
        records=CASES['B1-211']['rows']
        military=next(r for r in records if r['kind']=='unit_meal_settled')
        raw=military['refill']
        city=next(r for r in records if r['kind']=='city_meal_settled')
        self.assertEqual((raw['city_essential_rations'],city['required_grain']),(0,819))
        bag={'remaining':0,'credit_units':2500000}
        before={'units':10100,'budget':905000,'divisor':5000000,'supply':bag,'tick':620}
        allowance={'supply':dict(bag),'stock':raw['warehouse_before'],
                   'wanted':raw['requested_refill'],'amount':raw['actual_received_grain']}
        self.assertEqual(audit_refill(before,allowance,{'supply':dict(bag,remaining=1828)}),(1828,1828))
        premeal={'ledger_cursor':city['sequence']-1,'city':{'grain':164},'required':819}
        postmeal={'ledger_cursor':city['sequence'],'city':{'grain':0}}
        credit={'legacy_sequence':military['sequence'],'warehouse_after':164}
        self.assertTrue(actual_city_meal(city,premeal,postmeal,credit))
        self.assertFalse(actual_city_meal(city,dict(premeal,city={'grain':1992}),postmeal,credit))

    def test_real_failed_transaction_rolls_back_buffer_and_call_counts(self):
        from common import HeadlessCampaign, ROOT
        from remake.campaign import Catalog, digest
        from remake.errors import GameError

        game=HeadlessCampaign(Catalog(ROOT/'game/data/campaigns/208-10.json'),record_journal=False)
        game.command('new',dict(faction='observer',seed=2026),0)
        trace=Capture()
        def advance():
            return game.command('observe_turn',{},game.revision)
        def fail_validation(candidate):
            validate(candidate)
            self.assertGreater(candidate.turn,game.state.turn)
            self.assertGreater(len(trace.pending),0)
            raise GameError('deliberate late validation failure')
        with trace.installed():
            committed=trace.command(advance,number=43,ledger_position=lambda:0)
            self.assertGreater(len(committed),0)
            meals=defaultdict(list)
            for row in committed:
                if row['event'] in ('before_city_meal','after_city_meal'):
                    meals[row['city']['id']].append(row)
            self.assertEqual(set(meals),{'danyang','jiujiang','xindu'})
            for before,after in meals.values():
                self.assertEqual((before['event'],after['event']),('before_city_meal','after_city_meal'))
                self.assertTrue({'paid','missing'}.isdisjoint(before))
                self.assertEqual(before['due'],before['required'])
                self.assertEqual(after['paid']+after['missing'],before['due'])
                self.assertEqual(before['city']['grain']-after['city']['grain'],after['paid'])
            old=(trace.sequence,dict(trace.last_counts),game.revision,digest(game.to_dict()))
            validate=game.validate
            with patch.object(game,'validate',side_effect=fail_validation):
                with self.assertRaisesRegex(GameError,'deliberate late validation failure'):
                    trace.command(advance,number=44,ledger_position=lambda:0)
            self.assertEqual((trace.sequence,trace.last_counts,game.revision,digest(game.to_dict())),old)
            self.assertIsNone(trace.pending)
            self.assertIsNone(trace._calls)
            self.assertEqual(trace._plan_book,[])
            resumed=trace.command(advance,number=44,ledger_position=lambda:0)
        self.assertEqual(resumed[0]['sequence'],old[0]+1)
        self.assertEqual(game.revision,old[2]+1)

    def test_capture_snapshot_survives_same_command_resource_changes(self):
        source={'grain':43913,'holds':[7111]}
        first=freeze(source)
        source['grain']-=16688+152
        source['holds'].append(0)
        self.assertEqual(first,{'grain':43913,'holds':[7111]})
        self.assertEqual(freeze(source),{'grain':27073,'holds':[7111,0]})


if __name__=='__main__':
    unittest.main()
