import unittest

from kong_deck_gateway.change_window import route_change_window_violations


class RouteChangeWindowTests(unittest.TestCase):
    def test_approved_time_window_passes(self):
        change = {'route': 'catalog', 'starts_at': '2026-10-19T12:00:00Z', 'ends_at': '2026-10-19T13:00:00Z', 'change_reference': 'CHG-42'}
        self.assertEqual((), route_change_window_violations([change]))

    def test_duplicate_reversed_unzoned_and_unreferenced_change_fails(self):
        change = {'route': 'catalog', 'starts_at': '2026-10-19T13:00:00', 'ends_at': '2026-10-19T12:00:00Z', 'change_reference': ''}
        violations = route_change_window_violations([change, change])
        self.assertIn('change_0:window_timestamps_must_be_timezone_aware', violations)
        self.assertIn('change_0:change_reference_is_required', violations)
        self.assertIn('change_1:route_must_be_unique', violations)
