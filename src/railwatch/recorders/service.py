from dataclasses import asdict
from .contracts import Assignment, Profile, natural, token
from .history import Timeline


class Registry:
    def __init__(self, profiles=(), assignments=()):
        self._profiles = {}
        self._assignments = {}
        for profile in profiles:
            self.add_profile(profile)
        for item in assignments:
            self.assign(item)

    @classmethod
    def load(cls, raw):
        if not isinstance(raw, dict) or raw.keys() != {'profiles', 'assignments'}:
            raise ValueError('registry requires profiles and assignments')
        if any(not isinstance(raw[key], list) for key in raw):
            raise ValueError('registry entries must be arrays')
        try:
            return cls([Profile.from_mapping(row) for row in raw['profiles']],
                       [Assignment(**row) for row in raw['assignments']])
        except TypeError as exc:
            raise ValueError('invalid assignment fields') from exc

    def dump(self):
        return {
            'profiles': [profile.to_mapping() for _, profile in sorted(self._profiles.items())],
            'assignments': [asdict(item) for rows in self._ordered() for item in rows],
        }

    def _ordered(self):
        for key in sorted(self._assignments):
            yield self._assignments[key].assignments

    def add_profile(self, profile):
        prior = self._profiles.get(profile.name)
        if prior is not None and prior != profile:
            raise ValueError(f'profile {profile.name} already has a definition')
        for other in self._profiles.values():
            if other.name != profile.name and (other.family, other.revision) == (profile.family, profile.revision):
                raise ValueError('recorder family revision already registered')
        self._profiles[profile.name] = profile

    def get(self, name):
        token(name, 'profile')
        if name not in self._profiles:
            raise ValueError(f'unknown profile {name}')
        return self._profiles[name]

    def assign(self, item):
        self.get(item.profile)
        key = (item.fleet, item.recorder)
        self._assignments.setdefault(key, Timeline()).add(item)

    def resolve(self, fleet, recorder, at):
        natural(at, 'event time')
        key = (token(fleet, 'fleet'), token(recorder, 'recorder'))
        history = self._assignments.get(key)
        item = history.at(at) if history is not None else None
        if item is not None:
            return self.get(item.profile)
        raise ValueError(f'no active recorder profile for {fleet}/{recorder} at {at}')

    def fleets(self, start, stop):
        natural(start, 'start')
        natural(stop, 'stop', minimum=start + 1)
        return sorted({fleet for (fleet, _), history in self._assignments.items()
                       if next(history.during(start, stop), None) is not None})

    def describe(self, fleet, at):
        natural(at, 'event time')
        token(fleet, 'fleet')
        return {item.recorder: item.profile for rows in self._ordered() for item in rows
                if item.fleet == fleet and item.contains(at)}

    def interval(self, fleet, recorder, start, stop):
        natural(start, 'start')
        natural(stop, 'stop', minimum=start + 1)
        key = token(fleet, 'fleet'), token(recorder, 'recorder')
        history = self._assignments.get(key)
        if history is None:
            return []
        return [asdict(item) for item in history.during(start, stop)]
