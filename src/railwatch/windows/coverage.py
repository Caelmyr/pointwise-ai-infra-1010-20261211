from collections import Counter


def slot_coverage(frames):
    output = {}
    for frame in frames:
        usage = output.setdefault(frame.origin.fleet, Counter())
        usage['frames'] += 1
        usage['active'] += frame.used
        usage['retained'] += len(frame.codes)
        usage['empty'] += frame.used == 0
    return {fleet: dict(counts) for fleet, counts in sorted(output.items())}


def label_coverage(per_fleet, requested_fleets):
    rows = []
    for fleet in requested_fleets:
        usage = per_fleet.get(fleet, {})
        frames = usage.get('frames', 0)
        active = usage.get('active', 0)
        retained = usage.get('retained', 0)
        if not frames:
            status = 'no-frames'
        elif not active:
            status = 'no-active-slots'
        else:
            status = 'captured'
        rows.append({'fleet': fleet, 'status': status, 'frames': frames, 'readings': active,
                     'empty_frames': usage.get('empty', 0), 'ignored_slots': retained - active})
    return rows


def recorder_activity(frames):
    by_recorder = {}
    for frame in frames:
        source = frame.origin
        key = (source.fleet, source.recorder)
        if key not in by_recorder:
            by_recorder[key] = {'boots': set(), 'latest_event': frame.event, 'frames': 0}
        row = by_recorder[key]
        row['boots'].add(source.boot)
        row['latest_event'] = max(row['latest_event'], frame.event)
        row['frames'] += 1
    return tuple({'fleet': fleet, 'recorder': recorder, 'boots': sorted(info['boots']),
                  'latest_event': info['latest_event'], 'frames': info['frames']}
                 for (fleet, recorder), info in sorted(by_recorder.items()))
