from dataclasses import asdict, dataclass
from ..frames.contracts import Origin
from ..recorders.contracts import natural, token


@dataclass(frozen=True)
class Window:
    start: int
    stop: int
    cutoff: int
    fleets: tuple[str, ...] = ()

    def __post_init__(self):
        natural(self.start, 'window start')
        natural(self.stop, 'window stop', minimum=self.start + 1)
        natural(self.cutoff, 'window cutoff', minimum=self.stop)
        for fleet in self.fleets:
            token(fleet, 'selected fleet')
        if tuple(sorted(set(self.fleets))) != self.fleets:
            raise ValueError('window fleets must be distinct and sorted')

    @classmethod
    def from_mapping(cls, raw):
        if not isinstance(raw, dict):
            raise ValueError('window requires an object')
        fields = dict(raw)
        fleets = fields.pop('fleets', [])
        if not isinstance(fleets, list) or any(not isinstance(item, str) for item in fleets):
            raise ValueError('window fleets must be a list of fleet names')
        try:
            return cls(**fields, fleets=tuple(sorted(fleets)))
        except TypeError as exc:
            raise ValueError('wrong window fields') from exc

    def to_mapping(self):
        raw = asdict(self)
        raw['fleets'] = list(self.fleets)
        return raw

    def includes(self, event, received):
        return self.start <= event < self.stop and received < self.cutoff

    def accepts(self, fleet):
        return not self.fleets or fleet in self.fleets


@dataclass(frozen=True)
class Reading:
    origin: Origin
    event: int
    profile: str
    slot: int
    tick_ns: int
    rail: int
    code: int

    @property
    def duration(self):
        return self.tick_ns * self.code

    @property
    def at_rail(self):
        return self.code == self.rail


@dataclass(frozen=True)
class Selection:
    request: Window
    fleets: tuple[str, ...]
    readings: tuple[Reading, ...]
    frame_count: int
    empty_frames: int
    ignored_slots: int
    open_gaps: tuple
    staged_bits: tuple
    per_fleet: dict
    recorders: tuple
