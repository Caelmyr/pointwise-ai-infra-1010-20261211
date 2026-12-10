"""End-to-end verification for the rail-limit dictionaries.

Runs against throwaway SQLite journals under /tmp and never touches the
sample data directory. Uses isolated mode per the workspace guidance.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, '/workspace/src')

from railwatch.editions.contracts import Metric, Publish
from railwatch.editions.service import Distributor
from railwatch.frames.service import decode_file
from railwatch.journal.service import Journal
from railwatch.windows.contracts import Window

DATA = Path('/workspace/sample_data')
WINDOW = Window(100, 110, 110)


def open_journal(path, sample):
    journal = Journal(path)
    journal.configure(json.loads((DATA / 'rack-profiles.json').read_text()))
    journal.append(list(decode_file(DATA / sample)))
    return journal


def main():
    partial = Path('/tmp/rw-verify-partial.sqlite')
    partial.unlink(missing_ok=True)
    journal = open_journal(partial, 'rail-captures.jsonl')
    distributor = Distributor(journal)

    # 1. First issuance while south still has an unproven rail reading.
    first = distributor.publish(Publish('partial-fine', WINDOW, 'rail-limit-fine-v1'))
    assert first['scope'] == ['north'], first
    first_digest = first['digest']

    # 2. Legal supplementary arrival: same fleet/recorder/boot/seq/slot,
    #    received after the frame event (103) and before the cutoff (110).
    supplement = [{
        'kind': 'bit',
        'data': {'fleet': 'south', 'recorder': 'timer', 'boot': 'new', 'seq': 2,
                 'slot': 0, 'mark': 'above', 'received': 107},
    }]
    journal.append(supplement)

    # 3. Restart: a brand new process reading the same journal file.
    restarted = Distributor(Journal(partial))
    evidence = restarted.preview(WINDOW)['limit_evidence']
    assert evidence['south']['fine_ready'] is True, evidence
    assert evidence['south']['strict_above_range'] == {'minimum': 1, 'maximum': 1}, evidence

    # 4. The already-signed edition reads back identically.
    old = restarted.open(Metric('partial-fine', 'north', 'rail-above'))
    assert old['digest'] == first_digest, (old['digest'], first_digest)
    described = restarted.describe('partial-fine')
    assert described['scope'] == ['north'], described
    try:
        restarted.open(Metric('partial-fine', 'south', 'rail-above'))
    except LookupError:
        pass
    else:
        raise AssertionError('old edition must keep south out of scope')

    # 5. A later round can issue a new edition covering both fleets.
    second = restarted.publish(Publish('partial-fine-complete', WINDOW, 'rail-limit-fine-v1'))
    assert second['scope'] == ['north', 'south'], second
    south = restarted.open(Metric('partial-fine-complete', 'south', 'rail-above'))
    assert south['value']['count'] == 1, south

    # 6. Replay the original messages again, split into differently sized
    #    batches. Repeated deliveries must not change the evidence window.
    replayed = Journal(partial)
    original = list(decode_file(DATA / 'rail-captures.jsonl'))
    replayed.append(original[::2])
    replayed.append(original[1::2])
    replayed.append(list(reversed(original)))
    again = Distributor(replayed).preview(WINDOW)['limit_evidence']
    assert again == evidence, (again, evidence)
    # The new edition still has the identical digest after replay.
    assert replayed.receipt('partial-fine-complete')[0] == second['digest']

    print(json.dumps({'status': 'ok',
                      'first_digest': first_digest,
                      'second_digest': second['digest'],
                      'south_after_supplement': evidence['south']}, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
