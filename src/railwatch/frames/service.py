import json
from pathlib import Path
from .contracts import Frame, Origin, RailBit
from .layout import encode_diagnostic

_ORIGIN = ('fleet', 'recorder', 'boot', 'seq')
_CELLS = frozenset(('event', 'received', 'profile', 'codes', 'stride', 'used'))
def diagnostic_frame(source, event, profile, values, lanes=2):
    codes = encode_diagnostic(values, lanes, 0, 65535)
    return Frame(source, event, event, profile, codes, lanes, len(values))


_MARK = frozenset(('slot', 'mark', 'received'))


def _split(raw, fields):
    if not isinstance(raw, dict) or raw.keys() != fields.union(_ORIGIN):
        raise ValueError('wrong recorder message fields')
    return Origin(*(raw[key] for key in _ORIGIN)), {key: raw[key] for key in fields}


def decode_frame(raw):
    source, payload = _split(raw, _CELLS)
    if not isinstance(payload['codes'], list):
        raise ValueError('codes must be an array')
    payload['codes'] = tuple(payload['codes'])
    return Frame(source, **payload)


def decode_bit(raw):
    source, payload = _split(raw, _MARK)
    return RailBit(source, **payload)


def check_frame(raw, registry):
    frame = decode_frame(raw)
    profile = registry.resolve(frame.origin.fleet, frame.origin.recorder, frame.event)
    if profile.name != frame.profile:
        raise ValueError(f'capture profile {frame.profile} differs from assigned {profile.name}')
    if frame.used > profile.slots:
        raise ValueError('capture exceeds recorder slot count')
    if any(code > profile.rail for _, code in frame.slots()):
        raise ValueError('used slot exceeds physical rail')
    return frame


def decode_file(path):
    path = Path(path)
    with path.open(encoding='utf-8') as stream:
        for number, text in enumerate(stream, 1):
            if not text.strip():
                continue
            try:
                raw = json.loads(text)
                if not isinstance(raw, dict) or set(raw) != {'kind', 'data'}:
                    raise ValueError('malformed capture envelope')
                if raw['kind'] not in ('frame', 'bit'):
                    raise ValueError('unknown capture message kind')
            except ValueError as exc:
                raise ValueError(f'{path.name}:{number}: {exc}') from exc
            yield raw


def gap_ranges(frames):
    by_stream = {}
    for frame in frames:
        origin = frame.origin
        stream = origin.fleet, origin.recorder, origin.boot
        by_stream.setdefault(stream, set()).add(origin.seq)
    for stream, sequences in sorted(by_stream.items()):
        ordered = sorted(sequences)
        for previous, later in zip(ordered, ordered[1:]):
            if later > previous + 1:
                yield (*stream, previous + 1, later)


def encode_messages(messages):
    for item in messages:
        kind = 'frame' if isinstance(item, Frame) else 'bit'
        if not isinstance(item, (Frame, RailBit)):
            raise TypeError('expected recorder message')
        envelope = {'kind': kind, 'data': item.to_mapping()}
        yield json.dumps(envelope, separators=(',', ':'), sort_keys=True)


def envelope_origins(envelopes):
    boots = {}
    for raw in envelopes:
        if not isinstance(raw, dict) or raw.keys() != {'kind', 'data'}:
            raise ValueError('malformed recorder envelope')
        if raw['kind'] == 'frame':
            item = decode_frame(raw['data'])
        elif raw['kind'] == 'bit':
            item = decode_bit(raw['data'])
        else:
            raise ValueError('unknown capture message kind')
        fleet, device, boot, _ = item.origin.as_tuple()
        key = fleet, device, boot
        counters = boots.setdefault(key, {'frame': 0, 'bit': 0})
        counters[raw['kind']] += 1
    return [{'fleet': fleet, 'recorder': device, 'boot': boot, **counts}
            for (fleet, device, boot), counts in sorted(boots.items())]
