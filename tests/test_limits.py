from railwatch.editions.service import Distributor
from railwatch.limits.contracts import (
    FINE_LIMIT_DICTIONARY,
    MERGED_LIMIT_DICTIONARY,
    RECORDED_DICTIONARY,
)
from railwatch.windows.contracts import Window
from support import WithJournal, captures


WINDOW = Window(100, 110, 110)


class TestLimitEvidence(WithJournal):
    def setUp(self):
        super().setUp()
        self.distributor = Distributor(self.journal)

    def preview(self, sample='complete-rail-captures'):
        self.journal.append(captures(sample))
        return self.distributor.preview(WINDOW)

    def test_complete_marks_separate_at_and_above_exactly(self):
        report = self.preview()
        for fleet in ('north', 'south'):
            evidence = report['limit_evidence'][fleet]
            self.assertEqual(evidence['at_count'], 1)
            self.assertEqual(evidence['above_count'], 1)
            self.assertEqual(evidence['unknown_count'], 0)
            self.assertEqual(evidence['contradicted_count'], 0)
            self.assertEqual(evidence['rail_readings'], 2)
            self.assertEqual(evidence['below_rail_readings'], 1)
            self.assertEqual(evidence['strict_above_range'], {'minimum': 1, 'maximum': 1})
            self.assertTrue(evidence['fine_ready'])

    def test_wrong_boot_mark_leaves_strict_above_as_a_range(self):
        report = self.preview('rail-captures')
        north, south = (report['limit_evidence'][name] for name in ('north', 'south'))
        self.assertEqual(north['strict_above_range'], {'minimum': 1, 'maximum': 1})
        # The south "above" mark belongs to boot "old" while the frame is "new".
        self.assertEqual(south['at_count'], 1)
        self.assertEqual(south['above_count'], 0)
        self.assertEqual(south['unknown_count'], 1)
        self.assertEqual(south['strict_above_range'], {'minimum': 0, 'maximum': 1})
        self.assertFalse(south['fine_ready'])
        self.assertEqual(south['unknown_readings'], [
            {'fleet': 'south', 'recorder': 'timer', 'boot': 'new', 'seq': 2, 'slot': 0}])

    def test_catalog_shows_which_dictionary_can_carry_each_fleet(self):
        report = self.preview('rail-captures')
        catalog = {row['dictionary']: row for row in report['dictionaries']}
        fine = catalog[FINE_LIMIT_DICTIONARY]
        self.assertEqual(fine['scope'], ['north'])
        self.assertEqual(fine['metrics'], ['rail-at', 'rail-above'])
        self.assertEqual(fine['excluded'], [
            {'fleet': 'south', 'reason': 'unresolved-rail-marks'}])
        merged = catalog[MERGED_LIMIT_DICTIONARY]
        self.assertEqual(merged['scope'], ['north', 'south'])
        self.assertEqual(merged['excluded'], [])
        self.assertEqual(merged['metrics'], ['rail-at-or-above'])

    def test_code_below_rail_is_never_counted_as_crossing(self):
        report = self.preview('rail-captures')
        for fleet in ('north', 'south'):
            evidence = report['limit_evidence'][fleet]
            self.assertEqual(evidence['rail_readings'] + evidence['below_rail_readings'],
                             report['fleets'][fleet]['samples'])

    def test_mark_arriving_after_cutoff_is_not_evidence(self):
        messages = captures('complete-rail-captures')
        for envelope in messages:
            if envelope['kind'] == 'bit':
                envelope['data']['received'] = 111
        self.journal.append(messages)
        evidence = self.distributor.preview(WINDOW)['limit_evidence']['north']
        self.assertEqual(evidence['strict_above_range'], {'minimum': 0, 'maximum': 2})
        self.assertEqual(evidence['unknown_count'], 2)

    def test_mark_arriving_before_the_frame_event_is_rejected(self):
        messages = captures('complete-rail-captures')
        for envelope in messages:
            if envelope['kind'] == 'bit':
                envelope['data']['received'] = 100
        self.journal.append(messages)
        evidence = self.distributor.preview(WINDOW)['limit_evidence']['north']
        self.assertEqual(evidence['unknown_count'], 2)

    def test_contradictory_marks_are_not_treated_as_proof(self):
        messages = captures('rail-captures')
        messages.append({'kind': 'bit', 'data': {
            'fleet': 'south', 'recorder': 'timer', 'boot': 'new', 'seq': 2,
            'slot': 0, 'mark': 'at', 'received': 107}})
        messages.append({'kind': 'bit', 'data': {
            'fleet': 'south', 'recorder': 'timer', 'boot': 'new', 'seq': 2,
            'slot': 0, 'mark': 'above', 'received': 108}})
        self.journal.append(messages)
        evidence = self.distributor.preview(WINDOW)['limit_evidence']['south']
        self.assertEqual(evidence['contradicted_count'], 1)
        self.assertEqual(evidence['at_count'], 1)
        self.assertEqual(evidence['above_count'], 0)
        self.assertEqual(evidence['strict_above_range'], {'minimum': 0, 'maximum': 1})
        self.assertFalse(evidence['fine_ready'])

    def test_mark_for_a_below_rail_slot_cannot_prove_a_crossing(self):
        # seq 0 records code 9; a mark on that slot must be ignored.
        messages = captures('rail-captures')
        messages.append({'kind': 'bit', 'data': {
            'fleet': 'north', 'recorder': 'timer', 'boot': 'new', 'seq': 0,
            'slot': 0, 'mark': 'above', 'received': 105}})
        self.journal.append(messages)
        evidence = self.distributor.preview(WINDOW)['limit_evidence']['north']
        self.assertEqual(evidence['rail_readings'], 2)
        self.assertEqual(evidence['below_rail_readings'], 1)
        self.assertEqual(evidence['above_count'], 1)

    def test_replay_and_batching_leave_the_evidence_window_unchanged(self):
        messages = captures('complete-rail-captures')
        self.journal.append(messages[::2])
        self.journal.append(messages[1::2])
        first = self.distributor.preview(WINDOW)['limit_evidence']
        replayed = self.journal.append(list(reversed(messages)))
        self.assertEqual((replayed.frames, replayed.bits), (0, 0))
        second = self.distributor.preview(WINDOW)['limit_evidence']
        self.assertEqual(second, first)
        self.assertEqual(second['north']['at_mark_count'], 1)
        self.assertEqual(second['north']['above_mark_count'], 1)

    def test_supplementary_mark_narrows_the_range_on_a_later_round(self):
        self.journal.append(captures('rail-captures'))
        before = self.distributor.preview(WINDOW)['limit_evidence']['south']
        self.assertEqual(before['strict_above_range'], {'minimum': 0, 'maximum': 1})
        self.journal.append([{'kind': 'bit', 'data': {
            'fleet': 'south', 'recorder': 'timer', 'boot': 'new', 'seq': 2,
            'slot': 0, 'mark': 'above', 'received': 107}}])
        after = self.distributor.preview(WINDOW)['limit_evidence']['south']
        self.assertEqual(after['strict_above_range'], {'minimum': 1, 'maximum': 1})
        self.assertTrue(after['fine_ready'])

    def test_marks_join_per_logical_slot_on_multi_slot_frames(self):
        frame = {'kind': 'frame', 'data': {
            'fleet': 'north', 'recorder': 'timer', 'boot': 'new', 'seq': 0,
            'event': 101, 'received': 102, 'profile': 'r10',
            'codes': [10, 65535, 10, 65535], 'stride': 2, 'used': 2}}
        marks = [
            {'kind': 'bit', 'data': {'fleet': 'north', 'recorder': 'timer', 'boot': 'new',
                                     'seq': 0, 'slot': slot, 'mark': mark, 'received': 104}}
            for slot, mark in ((0, 'at'), (1, 'above'))]
        self.journal.append([frame, *marks])
        evidence = self.distributor.preview(WINDOW)['limit_evidence']['north']
        self.assertEqual(evidence['rail_readings'], 2)
        self.assertEqual(evidence['at_count'], 1)
        self.assertEqual(evidence['above_count'], 1)
        self.assertTrue(evidence['fine_ready'])

    def test_bit_ingested_before_the_frame_is_joined_when_the_frame_arrives(self):
        messages = captures('complete-rail-captures')
        bits = [item for item in messages if item['kind'] == 'bit']
        frames = [item for item in messages if item['kind'] == 'frame']
        self.journal.append(bits)
        self.journal.append(frames)
        evidence = self.distributor.preview(WINDOW)['limit_evidence']
        self.assertEqual(evidence['north']['fine_ready'], True)
        self.assertEqual(evidence['north']['at_count'], 1)
        self.assertEqual(evidence['north']['above_count'], 1)
