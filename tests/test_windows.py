from railwatch.windows.contracts import Window
from railwatch.windows.service import activity, from_journal, profile_activity
from support import WithJournal, captures


class TestWindows(WithJournal):
    def test_stop_and_cutoff_are_exclusive(self):
        self.journal.append(captures())
        selected = from_journal(self.journal, Window(100, 103, 103))
        self.assertEqual([cell.event for cell in selected.readings], [101, 101])
        self.assertEqual(selected.staged_bits, ())

    def test_fleet_selection_restricts_coverage(self):
        self.journal.append(captures())
        selected = from_journal(self.journal, Window(100, 110, 110, ('south',)))
        self.assertEqual(selected.frame_count, 3)
        self.assertEqual([row['fleet'] for row in activity(selected)['coverage']], ['south'])

    def test_assigned_empty_fleet_is_visible(self):
        selected = from_journal(self.journal, Window(100, 110, 110))
        self.assertEqual([row['status'] for row in activity(selected)['coverage']], ['no-frames'] * 2)

    def test_empty_frame_does_not_add_readings(self):
        frame = captures()[0]
        frame['data']['used'] = 0
        self.journal.append([frame])
        selected = from_journal(self.journal, Window(100, 110, 110))
        self.assertEqual(activity(selected)['coverage'][0]['status'], 'no-active-slots')
        self.assertEqual(selected.readings, ())

    def test_profile_activity_has_real_event_range(self):
        self.journal.append(captures())
        selected = from_journal(self.journal, Window(100, 110, 110))
        self.assertEqual(profile_activity(selected)[0], {'fleet': 'north', 'profile': 'r10', 'readings': 3,
                                                         'first_event': 101, 'last_event': 103})

    def test_repeated_fleet_arguments_are_errors(self):
        with self.assertRaisesRegex(ValueError, 'distinct'):
            Window.from_mapping(dict(start=100, stop=110, cutoff=110, fleets=['north', 'north']))

    def test_collection_counts_boots_without_crossing_them(self):
        frame = captures()[0]
        prior = {'kind': 'frame', 'data': dict(frame['data'], boot='old')}
        self.journal.append([frame, prior])
        selected = from_journal(self.journal, Window(100, 110, 110))
        self.assertEqual(activity(selected)['recorders'], [
            {'fleet': 'north', 'recorder': 'timer', 'boots': ['new', 'old'], 'latest_event': 101, 'frames': 2},
        ])

    def test_cutoff_includes_just_the_delayed_frames_now_visible(self):
        raw = captures()[0]
        raw['data']['received'] = 115
        self.journal.append([raw])
        first = from_journal(self.journal, Window(100, 110, 110))
        second = from_journal(self.journal, Window(100, 110, 116))
        self.assertEqual(first.frame_count, 0)
        self.assertEqual(second.frame_count, 1)
        self.assertEqual(second.readings[0].event, 101)
