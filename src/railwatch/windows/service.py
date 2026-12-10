from ..frames.service import gap_ranges
from .contracts import Reading, Selection
from .coverage import label_coverage, recorder_activity, slot_coverage


def select(snapshot, window):
    assigned = set(snapshot.registry.fleets(window.start, window.stop))
    missing = set(window.fleets) - assigned
    if missing:
        raise ValueError(f'no active recorder assignment for {sorted(missing)}')
    frames = [frame for frame in snapshot.captures
              if window.includes(frame.event, frame.received) and window.accepts(frame.origin.fleet)]
    readings = []
    ignored = 0
    by_origin = {}
    for frame in frames:
        profile = snapshot.registry.get(frame.profile)
        ignored += len(frame.codes) - frame.used
        by_origin[frame.origin] = frame
        for slot, code in frame.slots():
            readings.append(Reading(
                origin=frame.origin,
                event=frame.event,
                profile=profile.name,
                slot=slot,
                tick_ns=profile.tick_ns,
                rail=profile.rail,
                code=code,
            ))
    candidates = []
    for bit in snapshot.bits:
        frame = by_origin.get(bit.origin)
        if frame is None or not frame.event <= bit.received < window.cutoff:
            continue
        if bit.slot >= frame.used:
            continue
        candidates.append(bit)
    fleets = window.fleets or tuple(sorted(assigned))
    return Selection(
        request=window,
        fleets=fleets,
        readings=tuple(readings),
        frame_count=len(frames),
        empty_frames=sum(not frame.used for frame in frames),
        ignored_slots=ignored,
        open_gaps=tuple(gap_ranges(frames)),
        staged_bits=tuple(candidates),
        per_fleet=slot_coverage(frames),
        recorders=recorder_activity(frames),
    )


def activity(selection):
    return {
        'window': selection.request.to_mapping(),
        'fleets': list(selection.fleets),
        'frames': selection.frame_count,
        'empty_frames': selection.empty_frames,
        'inactive_slots': selection.ignored_slots,
        'retained_readings': len(selection.readings),
        'staged_marks': len(selection.staged_bits),
        'coverage': label_coverage(selection.per_fleet, selection.fleets),
        'recorders': list(selection.recorders),
        'gaps': [{'fleet': fleet, 'recorder': recorder, 'boot': boot, 'from': start, 'until': stop}
                 for fleet, recorder, boot, start, stop in selection.open_gaps],
    }


def profile_activity(selection):
    counts = {}
    for reading in selection.readings:
        key = reading.origin.fleet, reading.profile
        bounds = counts.setdefault(key, [0, reading.event, reading.event])
        bounds[0] += 1
        bounds[1] = min(bounds[1], reading.event)
        bounds[2] = max(bounds[2], reading.event)
    return [{'fleet': fleet, 'profile': profile, 'readings': count, 'first_event': first, 'last_event': last}
            for (fleet, profile), (count, first, last) in sorted(counts.items())]


def from_journal(journal, window):
    snapshot = journal.sample(window.start, window.stop, window.cutoff)
    return select(snapshot, window)
