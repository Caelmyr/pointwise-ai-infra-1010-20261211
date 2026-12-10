import csv
from io import StringIO
from railwatch.__main__ import build_parser, execute, read_json
from railwatch.editions.service import Distributor
from railwatch.frames.service import decode_file
from railwatch.journal.service import Journal
from railwatch.windows.contracts import Window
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

    def test_run_reports_strict_above_ranges_for_both_inputs(self):
        self.load('complete-rail-captures')
        complete = self.call('run', '100', '110')['limit_evidence']
        self.assertEqual(complete['north']['strict_above_range'], {'minimum': 1, 'maximum': 1})
        self.assertEqual(complete['south']['strict_above_range'], {'minimum': 1, 'maximum': 1})

        other = self.path.with_name('partial.sqlite')
        Journal(other).configure(read_json(DATA / 'rack-profiles.json'))
        Journal(other).append(decode_file(DATA / 'rail-captures.jsonl'))
        partial = Distributor(Journal(other)).preview(Window(100, 110, 110))
        self.assertEqual(partial['limit_evidence']['south']['strict_above_range'],
                         {'minimum': 0, 'maximum': 1})

    def test_cli_issues_and_opens_a_fine_limit_edition(self):
        self.load('complete-rail-captures')
        ticket = self.call('publish', '100', '110', 'fine-shift',
                           '--dictionary', 'rail-limit-fine-v1')
        self.assertEqual(ticket['scope'], ['north', 'south'])
        read = self.call('open', 'fine-shift', 'south', '--metric', 'rail-at')
        self.assertEqual(read['digest'], ticket['digest'])
        self.assertEqual(read['dictionary'], 'rail-limit-fine-v1')
        self.assertEqual(read['value']['count'], 1)
        with self.assertRaises(LookupError):
            self.call('open', 'fine-shift', 'north', '--metric', 'rail-at-or-above')

    def test_cli_merged_edition_covers_fleet_missing_from_fine(self):
        self.load()
        fine = self.call('publish', '100', '110', 'fine-shift',
                         '--dictionary', 'rail-limit-fine-v1')
        self.assertEqual(fine['scope'], ['north'])
        merged = self.call('publish', '100', '110', 'merged-shift',
                           '--dictionary', 'rail-limit-merged-v1')
        self.assertEqual(merged['scope'], ['north', 'south'])
        value = self.call('open', 'merged-shift', 'south',
                          '--metric', 'rail-at-or-above')['value']
        self.assertEqual(value['count'], 2)
        with self.assertRaises(LookupError):
            self.call('open', 'fine-shift', 'south', '--metric', 'rail-above')
