from dataclasses import dataclass
from ..recorders.contracts import natural


@dataclass(frozen=True)
class Distribution:
    counts: tuple[tuple[int, int], ...]
    samples: int
    rail_slots: int
    tick_ns: int | None
    rail: int | None

    def __post_init__(self):
        if type(self.samples) is not int or self.samples < 0:
            raise ValueError('invalid sample count')
        if type(self.rail_slots) is not int or not 0 <= self.rail_slots <= self.samples:
            raise ValueError('invalid rail slot count')
        if self.samples == 0:
            if self.counts or self.tick_ns is not None or self.rail is not None:
                raise ValueError('empty group cannot declare a recorder resolution')
            return
        natural(self.rail, 'rail', minimum=1, maximum=65535)
        natural(self.tick_ns, 'tick_ns', minimum=1, maximum=10**9)
        previous = -1
        total = 0
        for code, frequency in self.counts:
            natural(code, 'recorded code', minimum=previous + 1, maximum=self.rail)
            natural(frequency, 'frequency', minimum=1)
            previous = code
            total += frequency
        if self.samples != total or self.rail_slots != dict(self.counts).get(self.rail, 0):
            raise ValueError('recorded counts do not conserve samples')

    def quantile(self, numerator, denominator):
        natural(denominator, 'quantile denominator', minimum=1)
        natural(numerator, 'quantile numerator', minimum=1, maximum=denominator)
        if self.samples == 0:
            return None
        position = (self.samples * numerator + denominator - 1) // denominator
        seen = 0
        for code, count in self.counts:
            seen += count
            if seen >= position:
                return code
        raise AssertionError('distribution did not cover quantile rank')

    def to_mapping(self):
        return {'samples': self.samples, 'rail_slots': self.rail_slots, 'tick_ns': self.tick_ns,
                'rail': self.rail, 'counts': [list(pair) for pair in self.counts],
                'p50_code': self.quantile(1, 2), 'p95_code': self.quantile(95, 100)}

    @classmethod
    def from_mapping(cls, raw):
        if not isinstance(raw, dict) or set(raw) != {'samples', 'rail_slots', 'tick_ns', 'rail', 'counts', 'p50_code', 'p95_code'}:
            raise ValueError('distribution has unknown or missing fields')
        try:
            counts = tuple(tuple(pair) for pair in raw['counts'])
            metric = cls(counts, raw['samples'], raw['rail_slots'], raw['tick_ns'], raw['rail'])
        except (TypeError, ValueError) as exc:
            raise ValueError('invalid distribution') from exc
        if metric.to_mapping() != raw:
            raise ValueError('distribution presentation is inconsistent')
        return metric
