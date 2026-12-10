from collections import Counter
import heapq
from .contracts import Distribution
from .shape import modes, recorded_moments


class Accumulator:
    def __init__(self):
        self.counts = Counter()
        self.resolution = None

    def add(self, reading):
        resolution = (reading.tick_ns, reading.rail)
        if self.resolution is None:
            self.resolution = resolution
        elif self.resolution != resolution:
            raise ValueError(f'fleet {reading.origin.fleet} mixes recorder resolutions in one window')
        self.counts[reading.code] += 1

    def finish(self):
        if not self.counts:
            return Distribution((), 0, 0, None, None)
        tick_ns, rail = self.resolution
        return Distribution(tuple(sorted(self.counts.items())), sum(self.counts.values()),
                            self.counts[rail], tick_ns, rail)


def summarize(selection):
    counters = {fleet: Accumulator() for fleet in selection.fleets}
    for reading in selection.readings:
        counters[reading.origin.fleet].add(reading)
    return {fleet: item.finish() for fleet, item in counters.items()}


def combine(distributions):
    active = [item for item in distributions if item.samples]
    if not active:
        return Distribution((), 0, 0, None, None)
    first = active[0]
    if any((item.tick_ns, item.rail) != (first.tick_ns, first.rail) for item in active):
        raise ValueError('cannot combine distributions in different code spaces')
    counts = Counter()
    for item in active:
        counts.update(dict(item.counts))
    return Distribution(tuple(sorted(counts.items())), sum(counts.values()), counts[first.rail],
                        first.tick_ns, first.rail)


def busiest(distributions, maximum):
    return heapq.nsmallest(maximum, distributions, key=lambda key: (-distributions[key].samples, key))


def describe_shape(distribution):
    return {**recorded_moments(distribution), 'modes': modes(distribution)}


def display_bounds(distribution):
    if not distribution.samples:
        return None
    lo, hi = distribution.counts[0][0], distribution.counts[-1][0]
    return {'min_recorded_ns': lo * distribution.tick_ns,
            'max_recorded_ns': hi * distribution.tick_ns}


def code_fraction(distribution, lower, upper):
    if lower >= upper:
        raise ValueError('code range must be increasing')
    if not distribution.samples:
        return None
    hits = sum(count for code, count in distribution.counts if lower <= code < upper)
    return {'count': hits, 'total': distribution.samples}


def coarse_codes(distribution, step):
    if type(step) is not int or not 1 <= step <= 65536:
        raise ValueError('bucket step outside supported range')
    if not distribution.samples:
        return []
    bins = []
    bucket = -1
    seen = 0
    for code, count in distribution.counts:
        cell = code // step * step
        if cell != bucket and seen:
            bins.append((bucket, min(bucket + step, distribution.rail + 1), seen))
            seen = 0
        bucket = cell
        seen += count
    bins.append((bucket, min(bucket + step, distribution.rail + 1), seen))
    return [{'start_code': begin, 'stop_code': end, 'count': hits}
            for begin, end, hits in bins]


def largest_changes(old, new, maximum=5):
    if type(maximum) is not int or not 1 <= maximum <= 100:
        raise ValueError('change limit outside supported range')
    if (old.tick_ns, old.rail) != (new.tick_ns, new.rail):
        raise ValueError('cannot compare different code dictionaries')
    before = dict(old.counts)
    after = dict(new.counts)
    delta = [(code, after.get(code, 0) - before.get(code, 0))
             for code in before.keys() | after.keys()]
    return heapq.nsmallest(maximum, ((code, change) for code, change in delta if change),
                          key=lambda pair: (-abs(pair[1]), pair[0]))
