from dataclasses import dataclass

from ..recorders.contracts import natural, token

# Dictionary identifiers recognized by the panel. The recorded-code-v1
# dictionary keeps its historical meaning and storage layout.
RECORDED_DICTIONARY = 'recorded-code-v1'
FINE_LIMIT_DICTIONARY = 'rail-limit-fine-v1'
MERGED_LIMIT_DICTIONARY = 'rail-limit-merged-v1'

LIMIT_DICTIONARIES = (FINE_LIMIT_DICTIONARY, MERGED_LIMIT_DICTIONARY)
DICTIONARIES = (RECORDED_DICTIONARY,) + LIMIT_DICTIONARIES

FINE_METRICS = ('rail-at', 'rail-above')
MERGED_METRICS = ('rail-at-or-above',)
LIMIT_METRICS = FINE_METRICS + MERGED_METRICS

REASON_NO_OBSERVATIONS = 'no-observations'
REASON_UNRESOLVED_MARKS = 'unresolved-rail-marks'


@dataclass(frozen=True)
class RailEvidence:
    """What the auxiliary marks prove for one fleet inside a window.

    A reading is a (frame origin, logical slot) pair whose recorded code is
    the recorder rail. Only marks joined on the same fleet, recorder, boot
    generation, frame sequence and logical slot count as evidence. Marks
    carrying both ``at`` and ``above`` for the same reading contradict each
    other and cannot prove either side.
    """

    rail_readings: int
    below_rail_readings: int
    at_count: int
    above_count: int
    unknown_count: int
    contradicted_count: int
    at_mark_count: int
    above_mark_count: int
    unknown_readings: tuple
    contradicted_readings: tuple

    def __post_init__(self):
        for field in ('rail_readings', 'below_rail_readings', 'at_count', 'above_count',
                      'unknown_count', 'contradicted_count', 'at_mark_count', 'above_mark_count'):
            natural(getattr(self, field), field)
        if self.at_count > self.rail_readings or self.above_count > self.rail_readings:
            raise ValueError('proven rail counts cannot exceed rail readings')
        if self.unknown_count + self.contradicted_count > self.rail_readings:
            raise ValueError('unresolved readings cannot exceed rail readings')
        if self.at_count + self.above_count + self.unknown_count + self.contradicted_count \
                != self.rail_readings:
            raise ValueError('rail evidence does not conserve rail readings')
        if self.at_mark_count < self.at_count or self.above_mark_count < self.above_count:
            raise ValueError('mark deliveries must cover proven readings')

    @property
    def strict_range(self):
        """Closed range of possible strictly-above-rail readings."""
        return {'minimum': self.above_count,
                'maximum': self.above_count + self.unknown_count + self.contradicted_count}

    @property
    def fine_ready(self):
        """Every rail reading has a non-contradictory at/above conclusion."""
        return self.rail_readings > 0 and not self.unknown_count and not self.contradicted_count

    @property
    def merged_ready(self):
        """At-or-above is exact as soon as the fleet produced observations."""
        return self.rail_readings > 0 or self.below_rail_readings > 0

    def to_mapping(self):
        return {
            'rail_readings': self.rail_readings,
            'below_rail_readings': self.below_rail_readings,
            'at_count': self.at_count,
            'above_count': self.above_count,
            'unknown_count': self.unknown_count,
            'contradicted_count': self.contradicted_count,
            'at_mark_count': self.at_mark_count,
            'above_mark_count': self.above_mark_count,
            'strict_above_range': self.strict_range,
            'fine_ready': self.fine_ready,
            'merged_ready': self.merged_ready,
            'unknown_readings': [dict(item) for item in self.unknown_readings],
            'contradicted_readings': [dict(item) for item in self.contradicted_readings],
        }


@dataclass(frozen=True)
class LimitReport:
    """Sealed per-fleet result stored inside a limit edition."""

    samples: int
    tick_ns: int
    rail: int
    at_rail: int | None
    above_rail: int | None
    at_or_above: int

    def __post_init__(self):
        natural(self.samples, 'samples')
        natural(self.tick_ns, 'tick_ns', minimum=1, maximum=10**9)
        natural(self.rail, 'rail', minimum=1, maximum=65535)
        natural(self.at_or_above, 'at_or_above', maximum=self.samples)
        if self.at_rail is not None:
            natural(self.at_rail, 'at_rail', maximum=self.samples)
        if self.above_rail is not None:
            natural(self.above_rail, 'above_rail', maximum=self.samples)
        if (self.at_rail is None) != (self.above_rail is None):
            raise ValueError('fine counts must be present together')
        if self.at_rail is not None and self.at_rail + self.above_rail != self.at_or_above:
            raise ValueError('fine counts must add up to the merged total')

    @property
    def fine(self):
        return self.at_rail is not None

    def value_for(self, dictionary, key):
        fine = dictionary == FINE_LIMIT_DICTIONARY
        if fine and key not in FINE_METRICS:
            raise LookupError('metric is outside this limit dictionary')
        if dictionary == MERGED_LIMIT_DICTIONARY and key not in MERGED_METRICS:
            raise LookupError('metric is outside this limit dictionary')
        if key == 'rail-at':
            if not self.fine:
                raise LookupError('metric is outside this limit dictionary')
            return {'count': self.at_rail, 'total': self.samples, 'tick_ns': self.tick_ns,
                    'rail': self.rail}
        if key == 'rail-above':
            if not self.fine:
                raise LookupError('metric is outside this limit dictionary')
            return {'count': self.above_rail, 'total': self.samples, 'tick_ns': self.tick_ns,
                    'rail': self.rail}
        if key == 'rail-at-or-above':
            return {'count': self.at_or_above, 'total': self.samples, 'tick_ns': self.tick_ns,
                    'rail': self.rail}
        raise LookupError('metric is outside this limit dictionary')

    def to_mapping(self):
        return {'samples': self.samples, 'tick_ns': self.tick_ns, 'rail': self.rail,
                'at_rail': self.at_rail, 'above_rail': self.above_rail,
                'at_or_above': self.at_or_above}

    @classmethod
    def from_mapping(cls, raw):
        if not isinstance(raw, dict) or set(raw) != {
                'samples', 'tick_ns', 'rail', 'at_rail', 'above_rail', 'at_or_above'}:
            raise ValueError('limit report has unknown or missing fields')
        try:
            report = cls(raw['samples'], raw['tick_ns'], raw['rail'], raw['at_rail'],
                         raw['above_rail'], raw['at_or_above'])
        except (TypeError, ValueError) as exc:
            raise ValueError('invalid limit report') from exc
        if report.to_mapping() != raw:
            raise ValueError('limit report presentation is inconsistent')
        return report


@dataclass(frozen=True)
class Exclusion:
    fleet: str
    reason: str
    detail: str

    def __post_init__(self):
        token(self.fleet, 'excluded fleet')
        if self.reason not in (REASON_NO_OBSERVATIONS, REASON_UNRESOLVED_MARKS):
            raise ValueError('unknown exclusion reason')
        if not isinstance(self.detail, str) or not 1 <= len(self.detail) <= 200:
            raise ValueError('invalid exclusion detail')

    def to_mapping(self):
        return {'fleet': self.fleet, 'reason': self.reason, 'detail': self.detail}

    @classmethod
    def from_mapping(cls, raw):
        if not isinstance(raw, dict) or set(raw) != {'fleet', 'reason', 'detail'}:
            raise ValueError('exclusion has unknown or missing fields')
        return cls(raw['fleet'], raw['reason'], raw['detail'])


@dataclass(frozen=True)
class LimitEdition:
    name: str
    window: object
    dictionary: str
    reports: dict
    excluded: tuple

    def __post_init__(self):
        token(self.name, 'edition name')
        token(self.dictionary, 'dictionary')
        if self.dictionary not in LIMIT_DICTIONARIES:
            raise ValueError('limit edition requires a limit dictionary')
        if not self.reports:
            raise ValueError('cannot seal a window without fleets supported by the dictionary')
        for fleet in self.reports:
            token(fleet, 'edition fleet')
        fine = self.dictionary == FINE_LIMIT_DICTIONARY
        for fleet, report in self.reports.items():
            if report.fine != fine:
                raise ValueError('stored report does not match the issued dictionary')
        scopes = set(self.reports)
        for exclusion in self.excluded:
            if exclusion.fleet in scopes:
                raise ValueError('fleet cannot be included and excluded at once')

    def index(self):
        return {'edition': self.name, 'dictionary': self.dictionary,
                'window': self.window.to_mapping(), 'scope': sorted(self.reports)}

    def for_storage(self):
        return {
            'edition': self.name,
            'window': self.window.to_mapping(),
            'dictionary': self.dictionary,
            'reports': {fleet: report.to_mapping() for fleet, report in sorted(self.reports.items())},
            'excluded': [item.to_mapping() for item in sorted(self.excluded, key=lambda row: row.fleet)],
        }

    @classmethod
    def from_storage(cls, name, raw):
        if not isinstance(raw, dict) or set(raw) != {'edition', 'window', 'dictionary', 'reports', 'excluded'}:
            raise ValueError('limit edition has unknown or missing fields')
        from ..windows.contracts import Window

        try:
            edition = cls(
                name=name,
                window=Window.from_mapping(raw['window']),
                dictionary=raw['dictionary'],
                reports={fleet: LimitReport.from_mapping(value)
                         for fleet, value in raw['reports'].items()},
                excluded=tuple(Exclusion.from_mapping(value) for value in raw['excluded']),
            )
        except (TypeError, ValueError) as exc:
            raise ValueError('invalid limit edition representation') from exc
        if edition.for_storage() != raw or edition.name != raw['edition']:
            raise ValueError('invalid limit edition representation')
        return edition


def dictionary_metrics(dictionary):
    if dictionary == FINE_LIMIT_DICTIONARY:
        return list(FINE_METRICS)
    if dictionary == MERGED_LIMIT_DICTIONARY:
        return list(MERGED_METRICS)
    if dictionary == RECORDED_DICTIONARY:
        return ['distribution', 'display-bounds', 'code-blocks', 'recorded-shape', 'rail-share']
    raise ValueError('unknown dictionary')
