from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from railwatch.__main__ import read_json
from railwatch.frames.service import decode_file
from railwatch.journal.service import Journal
from railwatch.recorders.service import Registry

DATA = Path(__file__).resolve().parents[1] / 'sample_data'


def config():
    return read_json(DATA / 'rack-profiles.json')


def registry():
    return Registry.load(config())


def captures(stem='rail-captures'):
    return list(decode_file(DATA / (stem + '.jsonl')))


class WithJournal(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'test.sqlite'
        self.journal = Journal(self.path)
        self.journal.configure(config())
