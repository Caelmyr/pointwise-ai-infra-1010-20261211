from contextlib import closing, contextmanager
import json
import sqlite3
from .contracts import DDL, CaptureConflict, Ingested, Snapshot, canonical, fingerprint
from ..frames.service import check_frame, decode_bit, decode_frame
from ..recorders.service import Registry


class Journal:
    def __init__(self, path):
        self.path = str(path)
        with closing(self._connect()) as conn:
            conn.execute('PRAGMA journal_mode=WAL')
            conn.executescript(DDL)

    def _connect(self):
        return sqlite3.connect(self.path, isolation_level=None, timeout=4)

    @contextmanager
    def _transaction(self, *, write=False):
        with closing(self._connect()) as conn:
            conn.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
            try:
                yield conn
                conn.commit()
            except BaseException:
                conn.rollback()
                raise

    def configure(self, config):
        registry = Registry.load(config)
        spec = canonical(registry.dump())
        with self._transaction(write=True) as conn:
            known = conn.execute('SELECT spec FROM config WHERE slot=1').fetchone()
            if known and known[0] != spec:
                raise ValueError('this journal is already bound to a recorder registry')
            conn.execute('INSERT OR IGNORE INTO config VALUES (1, ?)', (spec,))
        return fingerprint(registry.dump())

    def _profile_registry(self, conn):
        row = conn.execute('SELECT spec FROM config WHERE slot=1').fetchone()
        if row is None:
            raise ValueError('load a recorder registry first')
        return Registry.load(json.loads(row[0]))

    def append(self, envelopes):
        frames = replays = bits = 0
        with self._transaction(write=True) as conn:
            registry = self._profile_registry(conn)
            for envelope in envelopes:
                if not isinstance(envelope, dict) or envelope.keys() != {'kind', 'data'}:
                    raise ValueError('expected an envelope with kind and data')
                if envelope['kind'] == 'frame':
                    added = self._frame(conn, check_frame(envelope['data'], registry))
                    frames += added
                    replays += 1 - added
                elif envelope['kind'] == 'bit':
                    bit = decode_bit(envelope['data'])
                    args = (*bit.origin.as_tuple(), bit.slot, bit.mark, bit.received)
                    bits += conn.execute('INSERT OR IGNORE INTO rail_bits VALUES (?,?,?,?,?,?,?)', args).rowcount
                else:
                    raise ValueError('unknown capture message kind')
        return Ingested(frames, replays, bits)

    def _frame(self, conn, frame):
        key = frame.origin.as_tuple()
        row = conn.execute('SELECT payload,received FROM frames WHERE fleet=? AND recorder=? AND boot=? AND seq=?', key).fetchone()
        body = canonical(frame.to_mapping())
        if row is None:
            conn.execute('INSERT INTO frames VALUES (?,?,?,?,?,?,?)', (*key, frame.event, frame.received, body))
            return 1
        if decode_frame(json.loads(row[0])).payload_identity() != frame.payload_identity():
            raise CaptureConflict(f'capture identity conflict {key}')
        if frame.received < row[1]:
            conn.execute('UPDATE frames SET received=?,payload=? WHERE fleet=? AND recorder=? AND boot=? AND seq=?',
                         (frame.received, body, *key))
        return 0

    def sample(self, start, stop, cutoff):
        with self._transaction() as conn:
            registry = self._profile_registry(conn)
            matched = conn.execute('''SELECT payload FROM frames WHERE event>=? AND event<? AND received<?
                                      ORDER BY fleet, recorder, boot, seq''', (start, stop, cutoff))
            captures = tuple(decode_frame(json.loads(row[0])) for row in matched)
            bit_rows = conn.execute('''SELECT b.* FROM rail_bits b JOIN frames f USING (fleet, recorder, boot, seq)
                                       WHERE f.event>=? AND f.event<? AND f.received<? AND b.received<?
                                       ORDER BY b.fleet,b.recorder,b.boot,b.seq,b.slot,b.received,b.mark''',
                                    (start, stop, cutoff, cutoff))
            keys = ('fleet', 'recorder', 'boot', 'seq', 'slot', 'mark', 'received')
            bits = tuple(decode_bit(dict(zip(keys, row))) for row in bit_rows)
        return Snapshot(registry, captures, bits)

    def persist(self, name, payload):
        digest = fingerprint(payload)
        body = canonical(payload)
        with self._transaction(write=True) as conn:
            previous = conn.execute('SELECT digest FROM editions WHERE name=?', (name,)).fetchone()
            if previous and previous[0] != digest:
                raise ValueError(f'edition {name} is already sealed')
            conn.execute('INSERT OR IGNORE INTO editions VALUES (?,?,?)', (name, digest, body))
        return digest

    def receipt(self, name):
        with self._transaction() as conn:
            row = conn.execute('SELECT digest,payload FROM editions WHERE name=?', (name,)).fetchone()
        if row is None:
            raise LookupError(f'unknown edition {name}')
        payload = json.loads(row[1])
        if fingerprint(payload) != row[0]:
            raise ValueError('damaged edition payload')
        return row[0], payload

    def editions(self, prefix='', limit=50):
        if type(limit) is not int or not 1 <= limit <= 500:
            raise ValueError('edition list limit outside supported range')
        if not isinstance(prefix, str) or len(prefix) > 40:
            raise ValueError('edition prefix is invalid')
        with self._transaction() as conn:
            if prefix:
                query = '''SELECT name,digest FROM editions
                           WHERE substr(name,1,?)=? ORDER BY name LIMIT ?'''
                rows = conn.execute(query, (len(prefix), prefix, limit)).fetchall()
            else:
                query = 'SELECT name,digest FROM editions ORDER BY name LIMIT ?'
                rows = conn.execute(query, (limit,)).fetchall()
        return [{'name': name, 'digest': digest} for name, digest in rows]

    def status(self):
        with self._transaction() as conn:
            rows = conn.execute('''SELECT fleet,count(*),min(event),max(event),max(received)
                                   FROM frames GROUP BY fleet ORDER BY fleet''').fetchall()
            staged = conn.execute('SELECT count(*) FROM rail_bits').fetchone()[0]
            issued = conn.execute('SELECT count(*) FROM editions').fetchone()[0]
        fleet = [{'fleet': name, 'frames': count, 'first_event': begin, 'last_event': end,
                  'latest_receipt': received} for name, count, begin, end, received in rows]
        return {'fleet': fleet, 'stored_bits': staged, 'editions': issued}

    def recorder_trace(self, fleet, recorder, boot, sequence):
        identity = fleet, recorder, boot, sequence
        with self._transaction() as conn:
            stored = conn.execute('''SELECT payload FROM frames
                                     WHERE fleet=? AND recorder=? AND boot=? AND seq=?''', identity).fetchone()
            bits = conn.execute('''SELECT slot,mark,received FROM rail_bits
                                   WHERE fleet=? AND recorder=? AND boot=? AND seq=?
                                   ORDER BY slot,received,mark''', identity).fetchall()
            if not stored and not bits:
                raise LookupError('no capture or auxiliary message matches recorder origin')
            if stored:
                frame = decode_frame(json.loads(stored[0]))
                profile = self._profile_registry(conn).get(frame.profile)
                return self._trace_frame(frame, profile, bits)
        return {
            'capture': None,
            'marks': [{'slot': slot, 'mark': mark, 'received': received} for slot, mark, received in bits],
        }

    @staticmethod
    def _trace_frame(frame, profile, bits):
        return {
            'capture': frame.to_mapping(),
            'profile': profile.to_mapping(),
            'slots': [{'slot': slot, 'code': code} for slot, code in frame.slots()],
            'marks': [{'slot': slot, 'mark': mark, 'received': received} for slot, mark, received in bits],
        }
