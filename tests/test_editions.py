from railwatch.editions.contracts import Metric, Publish
from railwatch.editions.service import Distributor
from railwatch.journal.service import Journal
from railwatch.windows.contracts import Window
from support import WithJournal, captures


class TestEditions(WithJournal):
    def setUp(self):
        super().setUp()
        self.journal.append(captures())
        self.distributor = Distributor(self.journal)
        self.window = Window(100, 110, 110)

    def test_restart_reads_issued_distribution(self):
        published = self.distributor.publish(Publish('shift-a', self.window))
        fresh = Distributor(Journal(self.path)).open(Metric('shift-a', 'south'))
        self.assertEqual(fresh['digest'], published['digest'])
        self.assertEqual(fresh['value']['counts'], [[9, 1], [10, 2]])

    def test_metric_restriction_instead_of_automatic_fallback(self):
        self.distributor.publish(Publish('shift-a', self.window))
        with self.assertRaisesRegex(LookupError, 'outside recorded dictionary'):
            self.distributor.open(Metric('shift-a', 'north', 'unmapped'))

    def test_missing_fleet_cannot_read_issued_report(self):
        window = Window(100, 110, 110, ('north',))
        self.distributor.publish(Publish('one', window))
        with self.assertRaisesRegex(LookupError, 'outside edition scope'):
            self.distributor.open(Metric('one', 'south'))

    def test_later_ingest_does_not_mutate_edition(self):
        self.distributor.publish(Publish('shift-a', self.window))
        request = Metric('shift-a', 'north', 'display-bounds')
        before = self.distributor.open(request)
        frame = captures()[0]
        frame['data'].update(seq=6, codes=[0], event=105, received=105)
        self.journal.append([frame])
        self.assertEqual(self.distributor.open(request), before)
        self.assertEqual(self.distributor.preview(self.window)['fleets']['north']['samples'], 4)

    def test_editions_compare_coverage(self):
        self.distributor.publish(Publish('all', self.window))
        self.distributor.publish(Publish('one', Window(100, 110, 110, ('north',))))
        self.assertEqual(self.distributor.compare_indexes('all', 'one')['removed'], ['south'])

    def test_rail_share_reports_recorded_denominator(self):
        self.distributor.publish(Publish('shift-a', self.window))
        metric = self.distributor.open(Metric('shift-a', 'north', 'rail-share'))
        self.assertEqual(metric['value'], {'count': 2, 'total': 3})

    def test_compare_reports_code_changes_after_a_second_issue(self):
        from railwatch.editions.contracts import Compare

        self.distributor.publish(Publish('first', self.window))
        frame = captures()[0]
        frame['data'].update(seq=8, codes=[0], event=104, received=104)
        self.journal.append([frame])
        self.distributor.publish(Publish('second', self.window))
        result = self.distributor.compare(Compare('first', 'second', 'north'))
        self.assertEqual(result['sample_delta'], 1)
        self.assertEqual(result['changes'], [{'code': 0, 'delta': 1}])

    def test_export_uses_stored_scope_in_csv(self):
        import csv
        from io import StringIO

        issued = self.distributor.publish(Publish('shift-a', self.window))
        data = csv.DictReader(StringIO(self.distributor.export('shift-a', ['north'])))
        self.assertEqual([(row['fleet'], row['digest'], row['code']) for row in data],
                         [('north', issued['digest'], '9'), ('north', issued['digest'], '10')])
        with self.assertRaises(LookupError):
            self.distributor.export('shift-a', ['east'])
