from dataclasses import dataclass
import hashlib
import json


DDL = '''
CREATE TABLE IF NOT EXISTS config (
    slot INTEGER PRIMARY KEY CHECK (slot=1),
    spec TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS frames (
    fleet TEXT NOT NULL, recorder TEXT NOT NULL, boot TEXT NOT NULL, seq INTEGER NOT NULL,
    event INTEGER NOT NULL, received INTEGER NOT NULL, payload TEXT NOT NULL,
    PRIMARY KEY(fleet, recorder, boot, seq)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS frames_event ON frames(event, received);
CREATE TABLE IF NOT EXISTS rail_bits (
    fleet TEXT NOT NULL, recorder TEXT NOT NULL, boot TEXT NOT NULL, seq INTEGER NOT NULL,
    slot INTEGER NOT NULL, mark TEXT NOT NULL, received INTEGER NOT NULL,
    PRIMARY KEY(fleet, recorder, boot, seq, slot, mark, received)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS bits_received ON rail_bits(received);
CREATE TABLE IF NOT EXISTS editions (
    name TEXT PRIMARY KEY, digest TEXT NOT NULL, payload TEXT NOT NULL
) WITHOUT ROWID;
'''


def canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(',', ':'))


def fingerprint(mapping):
    return hashlib.sha256(canonical(mapping).encode()).hexdigest()


@dataclass(frozen=True)
class Ingested:
    frames: int = 0
    replays: int = 0
    bits: int = 0


@dataclass(frozen=True)
class Snapshot:
    registry: object
    captures: tuple
    bits: tuple


class CaptureConflict(ValueError):
    """Two payloads laid claim to the same recorder identity."""
