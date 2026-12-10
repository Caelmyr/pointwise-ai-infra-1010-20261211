from collections import defaultdict

from .contracts import (
    MERGED_LIMIT_DICTIONARY,
    REASON_NO_OBSERVATIONS,
    REASON_UNRESOLVED_MARKS,
    Exclusion,
    LimitEdition,
    LimitReport,
    RailEvidence,
)


def _reading_key(reading):
    origin = reading.origin
    return origin.fleet, origin.recorder, origin.boot, origin.seq, reading.slot


def _reading_label(reading):
    origin = reading.origin
    return {'fleet': origin.fleet, 'recorder': origin.recorder, 'boot': origin.boot,
            'seq': origin.seq, 'slot': reading.slot}


def _bit_key(bit):
    origin = bit.origin
    return origin.fleet, origin.recorder, origin.boot, origin.seq, bit.slot


def evaluate(selection, distributions):
    """Correlate rail-code readings with the staged auxiliary marks.

    The window layer only retains marks that join a frame on the full origin
    (fleet, recorder, boot, sequence), arrive after the frame event and before
    the receipt cutoff, and target an active logical slot. Marks for slots
    whose code is below the rail cannot prove a rail crossing and are ignored.
    Repeated deliveries collapse onto the same reading key, so the result is
    independent of arrival order and batching.
    """
    marks = defaultdict(set)
    deliveries = defaultdict(lambda: [0, 0])
    for bit in selection.staged_bits:
        marks[_bit_key(bit)].add(bit.mark)
        deliveries[bit.origin.fleet][0 if bit.mark == 'at' else 1] += 1

    evidence = {}
    for fleet in selection.fleets:
        rail_readings = []
        below = 0
        at_marks, above_marks = deliveries.get(fleet, (0, 0))
        for reading in selection.readings:
            if reading.origin.fleet != fleet:
                continue
            if reading.code == reading.rail:
                rail_readings.append(reading)
            else:
                below += 1
        at_count = above_count = unknown_count = contradicted = 0
        unknown_labels = []
        contradicted_labels = []
        for reading in rail_readings:
            kinds = marks.get(_reading_key(reading), frozenset())
            if kinds == frozenset({'at'}):
                at_count += 1
            elif kinds == frozenset({'above'}):
                above_count += 1
            elif {'at', 'above'} <= kinds:
                contradicted += 1
                contradicted_labels.append(_reading_label(reading))
            else:
                unknown_count += 1
                unknown_labels.append(_reading_label(reading))
        evidence[fleet] = RailEvidence(
            rail_readings=len(rail_readings),
            below_rail_readings=below,
            at_count=at_count,
            above_count=above_count,
            unknown_count=unknown_count,
            contradicted_count=contradicted,
            at_mark_count=at_marks,
            above_mark_count=above_marks,
            unknown_readings=tuple(unknown_labels),
            contradicted_readings=tuple(contradicted_labels),
        )
    return evidence


def evidence_rows(evidence):
    return {fleet: item.to_mapping() for fleet, item in sorted(evidence.items())}


def _exclusion(fleet, reason, detail):
    return Exclusion(fleet, reason, detail)


def plan(dictionary, selection, distributions, evidence):
    """Decide which fleets the dictionary can actually deliver results for."""
    reports = {}
    excluded = []
    for fleet in selection.fleets:
        result = distributions[fleet]
        proof = evidence[fleet]
        if result.samples == 0:
            excluded.append(_exclusion(fleet, REASON_NO_OBSERVATIONS,
                                       'no captured readings inside the window'))
            continue
        if dictionary == MERGED_LIMIT_DICTIONARY:
            reports[fleet] = LimitReport(
                samples=result.samples, tick_ns=result.tick_ns, rail=result.rail,
                at_rail=None, above_rail=None, at_or_above=result.rail_slots)
            continue
        if not proof.fine_ready:
            unresolved = proof.unknown_count + proof.contradicted_count
            detail = (f'{unresolved} of {proof.rail_readings} rail reading(s) lack a '
                      'non-contradictory at/above mark before the cutoff')
            excluded.append(_exclusion(fleet, REASON_UNRESOLVED_MARKS, detail))
            continue
        reports[fleet] = LimitReport(
            samples=result.samples, tick_ns=result.tick_ns, rail=result.rail,
            at_rail=proof.at_count, above_rail=proof.above_count,
            at_or_above=proof.at_count + proof.above_count)
    if not reports:
        raise ValueError('no fleet has sufficient evidence for this dictionary in this window')
    return reports, tuple(sorted(excluded, key=lambda item: item.fleet))


def seal(name, window, dictionary, selection, distributions, evidence):
    reports, excluded = plan(dictionary, selection, distributions, evidence)
    return LimitEdition(name, window, dictionary, reports, excluded)
