"""Edge cases for the read-only natural service screen."""
from unittest import TestCase
from unittest.mock import patch
import v3082_screen as screen


class WharfScreenTests(TestCase):
    def service(self, books, quote, need=100):
        with (patch.object(screen.command_books, 'can_spend', return_value=True),
              patch.object(screen.wharf, 'books_available', return_value=books),
              patch.object(screen.wharf, 'quote', side_effect=quote) as calls):
            result = screen.quote_service(None, None, 'shu', 'river', 'source', need, 50, 100)
        return result, calls.call_count

    def test_unfunded_handling_cannot_be_quoted(self):
        result, calls = self.service(False, None)
        self.assertEqual((result, calls), ((None, 'books'), 0))

    def test_smaller_load_can_meet_the_deadline_and_source_budget(self):
        def quote(_game, _state, _owner, _route, _source, batches, _deadline, **_):
            return dict(blocked='deadline' if batches[0] > 70 else None,
                        requested=batches[0], rations=35, net_low=batches[0]-1)
        (offer, reason), _ = self.service(True, quote)
        self.assertEqual((reason, offer['requested']), ('eligible', 65))

    def test_zero_freight_after_losses_does_not_cover_a_meal(self):
        (offer, reason), _ = self.service(True, lambda *args, **kwargs: dict(blocked=None, rations=0, net_low=0), 1)
        self.assertIsNone(offer)
        self.assertEqual(reason, 'no_net_delivery')
