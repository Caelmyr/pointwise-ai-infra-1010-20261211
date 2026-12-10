from itertools import permutations
from unittest import TestCase
from railwatch.counters.contracts import Distribution
from railwatch.counters.service import combine, code_fraction, describe_shape


class TestCounters(TestCase):
    def test_constant_with_large_recorded_code(self):
        report = Distribution(((65000, 7),), 7, 0, 1, 65535)
        self.assertEqual(describe_shape(report)['variance_ticks'], {'numerator': 0, 'denominator': 1})
        self.assertTrue(describe_shape(report)['constant'])

    def test_empty_distribution_has_no_fraction(self):
        report = Distribution((), 0, 0, None, None)
        self.assertIsNone(code_fraction(report, 0, 1))
        self.assertIsNone(report.quantile(1, 2))

    def test_permutation_invariant_combination(self):
        first = Distribution(((10, 2),), 2, 2, 1, 10)
        second = Distribution(((0, 1),), 1, 0, 1, 10)
        third = Distribution(((9, 1),), 1, 0, 1, 10)
        for order in permutations((first, second, third)):
            self.assertEqual(combine(order).counts, ((0, 1), (9, 1), (10, 2)))

    def test_mixed_resolution_is_rejected(self):
        a = Distribution(((9, 1),), 1, 0, 1, 10)
        b = Distribution(((9, 1),), 1, 0, 2, 10)
        with self.assertRaisesRegex(ValueError, 'different code spaces'):
            combine((a, b))

    def test_quantile_uses_rank_over_samples(self):
        result = Distribution(((1, 2), (9, 3), (10, 1)), 6, 1, 1, 10)
        self.assertEqual([result.quantile(1, 6), result.quantile(1, 2), result.quantile(95, 100)], [1, 9, 10])

    def test_tampered_rail_misses_conservation(self):
        with self.assertRaisesRegex(ValueError, 'conserve'):
            Distribution(((10, 2),), 2, 1, 1, 10)

    def test_width_clips_final_block(self):
        from railwatch.counters.service import coarse_codes

        report = Distribution(((1, 3), (7, 2), (8, 1), (10, 4)), 10, 4, 1, 10)
        self.assertEqual(coarse_codes(report, 8), [
            {'start_code': 0, 'stop_code': 8, 'count': 5},
            {'start_code': 8, 'stop_code': 11, 'count': 5},
        ])

    def test_largest_changes_ties_use_code_order(self):
        from railwatch.counters.service import largest_changes

        first = Distribution(((9, 6), (10, 1)), 7, 1, 1, 10)
        second = Distribution(((9, 2), (10, 5)), 7, 5, 1, 10)
        self.assertEqual(largest_changes(first, second), [(9, -4), (10, 4)])
