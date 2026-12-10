from railwatch.journal.contracts import CaptureConflict
from railwatch.journal.service import Journal
from support import WithJournal, captures, config


class TestJournalTests(WithJournal):
    def test_chunk_replay_does_not_amplify_capture(self):
        messages = captures()
        self.journal.append(messages[:3])
        self.journal.append(messages[3:])
        result = self.journal.append(messages[::-1])
        self.assertEqual((result.frames, result.replays, result.bits), (0, 6, 0))
        self.assertEqual(len(self.journal.sample(100, 110, 110).captures), 6)

    def test_conflicting_retry_rolls_back_peers(self):
        frame = captures()[0]
        self.journal.append([frame])
        altered = {'kind': 'frame', 'data': dict(frame['data'], codes=[4])}
        with self.assertRaises(CaptureConflict):
            self.journal.append([captures()[1], altered])
        self.assertEqual(len(self.journal.sample(100, 110, 110).captures), 1)

    def test_earliest_transport_time_survives_reversed_replay(self):
        frame = captures()[0]
        late = {'kind': 'frame', 'data': dict(frame['data'], received=130)}
        self.journal.append([late, frame])
        self.assertEqual(self.journal.sample(100, 109, 109).captures[0].received, 102)

    def test_wrong_boot_mark_is_not_joined(self):
        self.journal.append(captures())
        snap = self.journal.sample(100, 110, 110)
        self.assertEqual(len(snap.bits), 3)
        self.assertTrue(all(bit.origin.boot == 'new' for bit in snap.bits))

    def test_registry_binding_survives_restart(self):
        changed = config()
        changed['profiles'][0]['tick_ns'] = 3
        with self.assertRaisesRegex(ValueError, 'already bound'):
            Journal(self.path).configure(changed)

    def test_persist_immutable_after_reopen(self):
        digest = self.journal.persist('export-a', {'rail': 9})
        restarted = Journal(self.path)
        self.assertEqual(restarted.receipt('export-a'), (digest, {'rail': 9}))
        with self.assertRaisesRegex(ValueError, 'already sealed'):
            restarted.persist('export-a', {'rail': 10})

    def test_write_status_counts_distinct_frames(self):
        self.journal.append(captures())
        self.journal.append(captures())
        report = self.journal.status()
        self.assertEqual([fleet['frames'] for fleet in report['fleet']], [3, 3])
        self.assertEqual(report['stored_bits'], 4)

    def test_trace_preserves_orphan_bit(self):
        self.journal.append(captures())
        output = self.journal.recorder_trace('south', 'timer', 'old', 2)
        self.assertIsNone(output['capture'])
        self.assertEqual(output['marks'], [{'slot': 0, 'mark': 'above', 'received': 106}])
        with self.assertRaises(LookupError):
            self.journal.recorder_trace('south', 'timer', 'unseen', 2)
