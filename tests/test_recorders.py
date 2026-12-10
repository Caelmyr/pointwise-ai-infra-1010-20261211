from unittest import TestCase
from railwatch.recorders.contracts import Assignment, Profile
from support import registry


class TestRecorders(TestCase):
    def test_endpoint_has_one_owner(self):
        source = registry()
        source.add_profile(Profile('old', 'hotpath', 2, 9, 1, 2))
        source.assign(Assignment('north', 'timer', 'old', 0, 90))
        self.assertEqual(source.resolve('north', 'timer', 89).name, 'old')
        self.assertEqual(source.resolve('north', 'timer', 90).name, 'r10')

    def test_overlapping_assignment_rejected(self):
        source = registry()
        with self.assertRaisesRegex(ValueError, 'overlapping'):
            source.assign(Assignment('north', 'timer', 'r10', 89, 91))

    def test_profile_revisions_are_immutable(self):
        source = registry()
        with self.assertRaises(ValueError):
            source.add_profile(Profile('r10', 'hotpath', 1, 8, 1, 2))
        self.assertEqual(source.get('r10').rail, 10)

    def test_bool_is_not_a_physical_integer(self):
        with self.assertRaises(ValueError):
            Profile('tiny', 'timer', 1, True, 1, 3)

    def test_exact_retry_preserves_catalog(self):
        source = registry()
        before = source.dump()
        source.assign(Assignment('north', 'timer', 'r10', 90))
        self.assertEqual(source.dump(), before)

    def test_window_fleets_do_not_include_future(self):
        source = registry()
        source.assign(Assignment('east', 'late', 'r10', 110))
        self.assertEqual(source.fleets(100, 110), ['north', 'south'])
        self.assertIn('east', source.fleets(110, 111))

    def test_ordered_history_skips_gaps(self):
        source = registry()
        source.assign(Assignment('north', 'timer', 'r10', 10, 20))
        source.assign(Assignment('north', 'timer', 'r10', 25, 30))
        with self.assertRaisesRegex(ValueError, 'no active'):
            source.resolve('north', 'timer', 20)
        rows = source.interval('north', 'timer', 18, 29)
        self.assertEqual([row['start'] for row in rows], [10, 25])

    def test_profile_snapshot_roundtrip(self):
        source = registry()
        snapshot = source.dump()
        restored = type(source).load(snapshot)
        self.assertEqual(restored.dump(), snapshot)
        self.assertEqual(restored.describe('north', 100), {'timer': 'r10'})
