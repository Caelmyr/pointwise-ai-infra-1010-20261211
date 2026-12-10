import csv
from io import StringIO
from railwatch.__main__ import build_parser, execute
from support import DATA, WithJournal


class TestShiftWorkflow(WithJournal):
    def call(self, *arguments):
        parser = build_parser()
        args = parser.parse_args(['--db', str(self.path), *arguments])
        return execute(args)

    def load(self, sample='rail-captures'):
        return self.call('ingest', str(DATA / (sample + '.jsonl')))

    def test_demo_exercises_a_stored_edition(self):
        output = self.call('demo', '--data', str(DATA))
        self.assertEqual(output['ingested'], {'frames': 6, 'replays': 0, 'bits': 4})
        self.assertEqual(output['panel']['edition'], output['issued']['edition'])
        self.assertEqual(output['panel']['digest'], output['issued']['digest'])
        self.assertEqual(output['report']['collection']['frames'], 6)

    def test_capture_inventory_can_run_before_ingest(self):
        result = self.call('inspect-capture', str(DATA / 'rail-captures.jsonl'))
        older, = [row for row in result['origins'] if row['boot'] == 'old']
        self.assertEqual(older['bit'], 1)
        self.assertEqual(older['frame'], 0)
        self.assertEqual(self.call('run', '100', '110')['collection']['frames'], 0)

    def test_complete_input_shows_four_retained_marks(self):
        self.load('complete-rail-captures')
        result = self.call('run', '100', '110')
        self.assertEqual(result['collection']['staged_marks'], 4)
        self.assertEqual(result['fleets']['north']['counts'], result['fleets']['south']['counts'])

    def test_cutoff_predates_rail_marks(self):
        self.load()
        result = self.call('run', '100', '104', '--cutoff', '104')
        self.assertEqual(result['collection']['staged_marks'], 0)
        self.assertEqual(result['fleets']['north']['counts'], [[9, 1], [10, 1]])
        self.assertEqual(result['fleets']['south']['samples'], 2)

    def test_sealed_edition_is_opened_via_cli_arguments(self):
        self.load()
        ticket = self.call('publish', '100', '110', 'north-edition', '--fleet', 'north')
        report = self.call('open', 'north-edition', 'north', '--metric', 'recorded-shape')
        self.assertEqual(report['digest'], ticket['digest'])
        self.assertEqual(report['value']['mean_ticks'], {'numerator': 29, 'denominator': 3})
        self.assertEqual(report['value']['variance_ticks'], {'numerator': 2, 'denominator': 9})
        with self.assertRaises(LookupError):
            self.call('open', 'north-edition', 'south')

    def test_export_empty_edition_preserves_assigned_fleet(self):
        self.call('publish', '100', '110', 'empty')
        result = self.call('export', 'empty', '--fleet', 'south')
        row, = csv.DictReader(StringIO(result))
        self.assertEqual(row['fleet'], 'south')
        self.assertEqual(row['code'], '')
        self.assertEqual(row['samples'], '0')

    def test_trace_reports_captured_tick_and_physical_profile(self):
        self.load()
        result = self.call('trace', 'south', 'timer', 'new', '2')
        self.assertEqual(result['capture']['codes'], [10, 65535])
        self.assertEqual(result['profile']['tick_ns'], 1)
        self.assertEqual(result['marks'], [])
        self.assertEqual(result['slots'], [{'slot': 0, 'code': 10}])
