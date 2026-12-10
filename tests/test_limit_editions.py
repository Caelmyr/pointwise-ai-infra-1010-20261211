from railwatch.editions.contracts import Metric, Publish
from railwatch.editions.service import Distributor
from railwatch.journal.service import Journal
from railwatch.limits.contracts import (
    FINE_LIMIT_DICTIONARY,
    MERGED_LIMIT_DICTIONARY,
)
from railwatch.windows.contracts import Window
from support import WithJournal, captures


WINDOW = Window(100, 110, 110)


class TestLimitEditions(WithJournal):
    def setUp(self):
        super().setUp()
        self.distributor = Distributor(self.journal)

    def publish(self, name, dictionary, sample='rail-captures'):
        self.journal.append(captures(sample))
        return self.distributor.publish(Publish(name, WINDOW, dictionary))

    def test_complete_input_issues_fine_edition_for_both_fleets(self):
        ticket = self.publish('fine', FINE_LIMIT_DICTIONARY, 'complete-rail-captures')
        self.assertEqual(ticket['scope'], ['north', 'south'])
        self.assertEqual(ticket['excluded'], [])
        self.assertEqual(ticket['metrics'], ['rail-at', 'rail-above'])
        for fleet in ('north', 'south'):
            at = self.distributor.open(Metric('fine', fleet, 'rail-at'))
            above = self.distributor.open(Metric('fine', fleet, 'rail-above'))
            self.assertEqual(at['value']['count'], 1)
            self.assertEqual(above['value']['count'], 1)
            self.assertEqual(at['value']['total'], 3)

    def test_partial_fine_edition_carries_only_the_proven_fleet(self):
        ticket = self.publish('partial-fine', FINE_LIMIT_DICTIONARY)
        self.assertEqual(ticket['scope'], ['north'])
        self.assertEqual([row['fleet'] for row in ticket['excluded']], ['south'])
        self.assertEqual(ticket['excluded'][0]['reason'], 'unresolved-rail-marks')
        with self.assertRaisesRegex(LookupError, 'outside edition scope'):
            self.distributor.open(Metric('partial-fine', 'south', 'rail-above'))

    def test_merged_edition_reaches_both_fleets_with_combined_totals(self):
        ticket = self.publish('partial-merged', MERGED_LIMIT_DICTIONARY)
        self.assertEqual(ticket['scope'], ['north', 'south'])
        for fleet in ('north', 'south'):
            value = self.distributor.open(
                Metric('partial-merged', fleet, 'rail-at-or-above'))['value']
            self.assertEqual(value, {'count': 2, 'total': 3, 'tick_ns': 1, 'rail': 10})

    def test_fine_metric_is_not_readable_from_a_merged_dictionary(self):
        self.publish('merged', MERGED_LIMIT_DICTIONARY)
        with self.assertRaisesRegex(LookupError, 'outside this limit dictionary'):
            self.distributor.open(Metric('merged', 'north', 'rail-at'))

    def test_merged_metric_is_not_readable_from_a_fine_dictionary(self):
        self.publish('fine', FINE_LIMIT_DICTIONARY, 'complete-rail-captures')
        with self.assertRaisesRegex(LookupError, 'outside this limit dictionary'):
            self.distributor.open(Metric('fine', 'north', 'rail-at-or-above'))

    def test_recorded_metric_is_not_readable_from_a_limit_dictionary(self):
        self.publish('fine', FINE_LIMIT_DICTIONARY, 'complete-rail-captures')
        with self.assertRaisesRegex(LookupError, 'outside this limit dictionary'):
            self.distributor.open(Metric('fine', 'north', 'distribution'))

    def test_limit_metric_is_not_readable_from_recorded_dictionary(self):
        self.journal.append(captures())
        self.distributor.publish(Publish('recorded', WINDOW))
        with self.assertRaisesRegex(LookupError, 'outside recorded dictionary'):
            self.distributor.open(Metric('recorded', 'north', 'rail-at'))

    def test_restart_reads_back_the_signed_limit_edition(self):
        ticket = self.publish('partial-fine', FINE_LIMIT_DICTIONARY)
        reopened = Distributor(Journal(self.path))
        read = reopened.open(Metric('partial-fine', 'north', 'rail-above'))
        self.assertEqual(read['digest'], ticket['digest'])
        self.assertEqual(read['dictionary'], FINE_LIMIT_DICTIONARY)
        described = reopened.describe('partial-fine')
        self.assertEqual(described['scope'], ['north'])
        self.assertEqual(described['excluded'], ticket['excluded'])

    def test_supplement_keeps_the_old_edition_but_allows_a_new_round(self):
        first = self.publish('round-one', FINE_LIMIT_DICTIONARY)
        self.journal.append([{'kind': 'bit', 'data': {
            'fleet': 'south', 'recorder': 'timer', 'boot': 'new', 'seq': 2,
            'slot': 0, 'mark': 'above', 'received': 107}}])
        restarted = Distributor(Journal(self.path))
        old = restarted.open(Metric('round-one', 'north', 'rail-above'))
        self.assertEqual(old['digest'], first['digest'])
        with self.assertRaises(LookupError):
            restarted.open(Metric('round-one', 'south', 'rail-above'))
        second = restarted.publish(Publish('round-two', WINDOW, FINE_LIMIT_DICTIONARY))
        self.assertEqual(second['scope'], ['north', 'south'])
        self.assertEqual(
            restarted.open(Metric('round-two', 'south', 'rail-above'))['value']['count'], 1)

    def test_sealed_name_is_immutable_even_with_new_evidence(self):
        first = self.publish('fixed', FINE_LIMIT_DICTIONARY)
        self.journal.append([{'kind': 'bit', 'data': {
            'fleet': 'south', 'recorder': 'timer', 'boot': 'new', 'seq': 2,
            'slot': 0, 'mark': 'above', 'received': 107}}])
        with self.assertRaisesRegex(ValueError, 'already sealed'):
            Distributor(Journal(self.path)).publish(
                Publish('fixed', WINDOW, FINE_LIMIT_DICTIONARY))
        self.assertEqual(self.journal.receipt('fixed')[0], first['digest'])

    def test_publishing_a_dictionary_without_any_supported_fleet_fails(self):
        # Empty window: no fleet has observations, so neither dictionary can issue.
        with self.assertRaisesRegex(ValueError, 'sufficient evidence'):
            self.distributor.publish(Publish('empty-fine', WINDOW, FINE_LIMIT_DICTIONARY))
        with self.assertRaisesRegex(ValueError, 'sufficient evidence'):
            self.distributor.publish(Publish('empty-merged', WINDOW, MERGED_LIMIT_DICTIONARY))

    def test_recorded_dictionary_still_seals_empty_fleets(self):
        ticket = self.distributor.publish(Publish('legacy', WINDOW))
        self.assertEqual(ticket['dictionary'], 'recorded-code-v1')
        self.assertEqual(ticket['scope'], ['north', 'south'])

    def test_cross_dictionary_compare_is_rejected(self):
        self.publish('fine', FINE_LIMIT_DICTIONARY, 'complete-rail-captures')
        self.publish('merged', MERGED_LIMIT_DICTIONARY, 'complete-rail-captures')
        from railwatch.editions.contracts import Compare

        with self.assertRaisesRegex(ValueError, 'different dictionaries'):
            self.distributor.compare(Compare('fine', 'merged'))

    def test_limit_editions_compare_within_the_same_dictionary(self):
        from railwatch.editions.contracts import Compare

        self.publish('one', FINE_LIMIT_DICTIONARY, 'complete-rail-captures')
        other = Distributor(Journal(self.path))
        result = other.compare(Compare('one', 'one', fleet='north'))
        self.assertEqual(result['sample_delta'], 0)
        self.assertEqual(result['changes'], [])

    def test_csv_export_rejects_limit_editions(self):
        self.publish('fine', FINE_LIMIT_DICTIONARY, 'complete-rail-captures')
        with self.assertRaisesRegex(ValueError, 'do not provide CSV export'):
            self.distributor.export('fine')

    def test_below_rail_only_fleet_is_merged_ready_with_zero_total(self):
        frame = {'kind': 'frame', 'data': {
            'fleet': 'north', 'recorder': 'timer', 'boot': 'new', 'seq': 0,
            'event': 101, 'received': 102, 'profile': 'r10',
            'codes': [9, 65535], 'stride': 2, 'used': 1}}
        self.journal.append([frame])
        ticket = self.distributor.publish(Publish('low', WINDOW, MERGED_LIMIT_DICTIONARY))
        self.assertEqual(ticket['scope'], ['north'])
        value = self.distributor.open(
            Metric('low', 'north', 'rail-at-or-above'))['value']
        self.assertEqual(value['count'], 0)
        self.assertEqual(value['total'], 1)
        with self.assertRaisesRegex(ValueError, 'sufficient evidence'):
            self.distributor.publish(Publish('low-fine', WINDOW, FINE_LIMIT_DICTIONARY))

    def test_no_observations_fleet_is_excluded_with_reason(self):
        # South has no captures at all; north has rail codes without marks.
        frame = {'kind': 'frame', 'data': {
            'fleet': 'north', 'recorder': 'timer', 'boot': 'new', 'seq': 0,
            'event': 101, 'received': 102, 'profile': 'r10',
            'codes': [10, 65535], 'stride': 2, 'used': 1}}
        self.journal.append([frame])
        ticket = self.distributor.publish(Publish('m', WINDOW, MERGED_LIMIT_DICTIONARY))
        self.assertEqual(ticket['scope'], ['north'])
        exclusion, = ticket['excluded']
        self.assertEqual(exclusion['fleet'], 'south')
        self.assertEqual(exclusion['reason'], 'no-observations')
        with self.assertRaises(LookupError):
            self.distributor.open(Metric('m', 'south', 'rail-at-or-above'))

    def test_historical_recorded_edition_payload_still_loads(self):
        from railwatch.editions.contracts import Edition
        from railwatch.counters.service import summarize
        from railwatch.windows.service import from_journal

        self.journal.append(captures())
        edition = Edition('legacy', WINDOW, summarize(from_journal(self.journal, WINDOW)))
        digest = self.journal.persist(edition.name, edition.for_storage())
        raw = self.journal.receipt('legacy')[1]
        self.assertEqual(set(raw), {'edition', 'window', 'dictionary', 'reports'})
        reopened = Distributor(Journal(self.path))
        read = reopened.open(Metric('legacy', 'north', 'rail-share'))
        self.assertEqual(read['digest'], digest)
        self.assertEqual(read['value'], {'count': 2, 'total': 3})
