from dataclasses import dataclass
from ..recorders.contracts import token
from ..windows.contracts import Window
from ..limits.contracts import DICTIONARIES, RECORDED_DICTIONARY

__all__ = ['RECORDED_DICTIONARY', 'DICTIONARIES', 'Publish', 'Metric', 'Edition', 'Compare']


@dataclass(frozen=True)
class Publish:
    name: str
    window: Window
    dictionary: str = RECORDED_DICTIONARY

    def __post_init__(self):
        token(self.name, 'edition name')
        token(self.dictionary, 'dictionary')
        if self.dictionary not in DICTIONARIES:
            raise ValueError('unknown dictionary')

    @classmethod
    def from_mapping(cls, raw):
        if not isinstance(raw, dict) or not set(raw) <= {'name', 'window', 'dictionary'} \
                or 'name' not in raw or 'window' not in raw:
            raise ValueError('publish accepts name, window and optional dictionary')
        return cls(raw['name'], Window.from_mapping(raw['window']),
                   raw.get('dictionary', RECORDED_DICTIONARY))


@dataclass(frozen=True)
class Metric:
    edition: str
    fleet: str
    key: str = 'distribution'

    def __post_init__(self):
        token(self.edition, 'edition name')
        token(self.fleet, 'fleet')
        token(self.key, 'metric key')


@dataclass(frozen=True)
class Edition:
    name: str
    window: Window
    reports: dict
    dictionary: str = RECORDED_DICTIONARY

    def __post_init__(self):
        token(self.name, 'edition name')
        token(self.dictionary, 'dictionary')
        if not self.reports:
            raise ValueError('cannot seal a window without assigned fleets')
        for fleet in self.reports:
            token(fleet, 'edition fleet')

    def for_storage(self):
        return {'edition': self.name, 'window': self.window.to_mapping(), 'dictionary': self.dictionary,
                'reports': {fleet: metric.to_mapping() for fleet, metric in self.reports.items()}}

    def index(self):
        return {'edition': self.name, 'dictionary': self.dictionary,
                'window': self.window.to_mapping(), 'scope': sorted(self.reports)}


@dataclass(frozen=True)
class Compare:
    older: str
    newer: str
    fleet: str | None = None
    limit: int = 5

    def __post_init__(self):
        token(self.older, 'older edition')
        token(self.newer, 'newer edition')
        if self.fleet is not None:
            token(self.fleet, 'fleet')
        if type(self.limit) is not int or not 1 <= self.limit <= 100:
            raise ValueError('compare limit outside supported range')

    @classmethod
    def from_mapping(cls, payload):
        if not isinstance(payload, dict):
            raise ValueError('compare accepts an object')
        try:
            return cls(**payload)
        except TypeError as exc:
            raise ValueError('compare requires older and newer edition names') from exc
