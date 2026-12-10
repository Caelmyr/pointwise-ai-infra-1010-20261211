from dataclasses import asdict, dataclass
import re

_TOKEN = re.compile(r'[a-z][a-z0-9_-]{0,39}\Z')


def token(value: object, field: str) -> str:
    if not isinstance(value, str) or not _TOKEN.fullmatch(value):
        raise ValueError(f'invalid {field}')
    return value


def natural(value: object, field: str, *, minimum: int = 0, maximum: int = 2**53 - 1) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f'{field} must be an integer in [{minimum}, {maximum}]')
    return value


@dataclass(frozen=True)
class Profile:
    name: str
    family: str
    revision: int
    rail: int
    tick_ns: int
    slots: int
    clock: str = 'event'

    def __post_init__(self):
        token(self.name, 'profile')
        token(self.family, 'family')
        natural(self.revision, 'revision', minimum=1, maximum=2**31 - 1)
        natural(self.rail, 'rail', minimum=1, maximum=65535)
        natural(self.tick_ns, 'tick_ns', minimum=1, maximum=10**9)
        natural(self.slots, 'slots', minimum=1, maximum=4096)
        if self.clock != 'event':
            raise ValueError('only event-time recorders can share a window')

    @classmethod
    def from_mapping(cls, raw):
        if not isinstance(raw, dict):
            raise ValueError('profile must be an object')
        try:
            return cls(**raw)
        except TypeError as exc:
            raise ValueError('unknown or missing profile fields') from exc

    def to_mapping(self):
        return asdict(self)

    @property
    def resolution(self):
        return self.tick_ns, self.rail


@dataclass(frozen=True)
class Assignment:
    fleet: str
    recorder: str
    profile: str
    start: int
    stop: int | None = None

    def __post_init__(self):
        token(self.fleet, 'fleet')
        token(self.recorder, 'recorder')
        token(self.profile, 'profile')
        natural(self.start, 'assignment start')
        if self.stop is not None:
            natural(self.stop, 'assignment stop', minimum=self.start + 1)

    def contains(self, at):
        return self.start <= at and (self.stop is None or at < self.stop)

    def overlaps(self, other):
        return ((self.stop is None or other.start < self.stop)
                and (other.stop is None or self.start < other.stop))
