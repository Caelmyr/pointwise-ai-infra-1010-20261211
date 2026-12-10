from dataclasses import asdict, dataclass
from ..recorders.contracts import natural, token
from .layout import decode_layout, occupied_addresses


@dataclass(frozen=True, order=True)
class Origin:
    fleet: str
    recorder: str
    boot: str
    seq: int

    def __post_init__(self):
        token(self.fleet, 'fleet')
        token(self.recorder, 'recorder')
        token(self.boot, 'boot')
        natural(self.seq, 'sequence')

    def as_tuple(self):
        return self.fleet, self.recorder, self.boot, self.seq


@dataclass(frozen=True)
class Frame:
    origin: Origin
    event: int
    received: int
    profile: str
    codes: tuple[int, ...]
    stride: int
    used: int

    def __post_init__(self):
        natural(self.event, 'event')
        natural(self.received, 'received', minimum=self.event)
        token(self.profile, 'profile')
        decode_layout(self.codes, self.stride, self.used)

    def slots(self):
        for slot, address in occupied_addresses(len(self.codes), self.stride, self.used):
            yield slot, self.codes[address]

    def to_mapping(self):
        raw = asdict(self)
        raw.update(raw.pop('origin'))
        raw['codes'] = list(self.codes)
        return raw

    def payload_identity(self):
        return self.event, self.profile, self.codes, self.stride, self.used


@dataclass(frozen=True)
class RailBit:
    origin: Origin
    slot: int
    mark: str
    received: int

    def __post_init__(self):
        natural(self.slot, 'mark slot', maximum=4095)
        natural(self.received, 'mark received')
        if self.mark not in ('at', 'above'):
            raise ValueError('invalid mark')

    def to_mapping(self):
        raw = asdict(self)
        raw.update(raw.pop('origin'))
        return raw
