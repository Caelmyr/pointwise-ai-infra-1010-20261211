from unittest import TestCase
from railwatch.frames.service import check_frame, decode_bit, decode_frame, encode_messages, gap_ranges
from support import captures, registry


class TestFrames(TestCase):
    def test_stride_skips_other_lane(self):
        message = captures()[0]['data']
        result = check_frame(message, registry())
        self.assertEqual(list(result.slots()), [(0, 9)])
        self.assertEqual(result.codes[1], 65535)

    def test_partial_tail_is_legal_when_declared(self):
        raw = {**captures()[0]['data'], 'codes': [4, 65535, 3], 'used': 2}
        self.assertEqual(list(check_frame(raw, registry()).slots()), [(0, 4), (1, 3)])

    def test_unbacked_tail_is_rejected(self):
        raw = {**captures()[0]['data'], 'used': 2}
        with self.assertRaisesRegex(ValueError, 'used slots'):
            decode_frame(raw)

    def test_used_slots_cannot_exceed_registered_rail(self):
        raw = {**captures()[0]['data'], 'codes': [11, 0]}
        with self.assertRaisesRegex(ValueError, 'physical rail'):
            check_frame(raw, registry())

    def test_gap_check_keeps_boots_apart(self):
        raw = captures()[0]['data']
        frames = [decode_frame(dict(raw, seq=seq, boot=boot)) for boot, seq in [('a', 0), ('b', 1), ('a', 2)]]
        self.assertEqual(list(gap_ranges(frames)), [('north', 'timer', 'a', 1, 2)])

    def test_bit_can_round_trip_without_a_frame(self):
        item = decode_bit(captures()[-1]['data'])
        line, = encode_messages([item])
        self.assertIn('"kind":"bit"', line)
        self.assertEqual(item.origin.boot, 'old')

    def test_origin_inventory_keeps_bit_only_boot(self):
        from railwatch.frames.service import envelope_origins

        rows = envelope_origins(captures())
        old, = (row for row in rows if row['boot'] == 'old')
        self.assertEqual(old['fleet'], 'south')
        self.assertEqual((old['frame'], old['bit']), (0, 1))

    def test_diagnostic_pack_respects_odd_tail(self):
        from railwatch.frames.contracts import Origin
        from railwatch.frames.service import diagnostic_frame

        origin = Origin('north', 'timer', 'new', 40)
        frame = diagnostic_frame(origin, 104, 'r10', [2, 10], lanes=3)
        self.assertEqual(frame.codes, (2, 65535, 65535, 10, 65535, 65535))
        self.assertEqual(list(frame.slots()), [(0, 2), (1, 10)])
