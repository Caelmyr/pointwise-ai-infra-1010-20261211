from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from time import perf_counter
import tracemalloc

from .frames.contracts import Origin
from .frames.service import diagnostic_frame
from .journal.service import Journal
from .editions.service import Distributor
from .recorders.contracts import Assignment, Profile
from .recorders.service import Registry
from .windows.contracts import Window


def synthetic(size, seed):
    gen = Random(seed)
    profile = Profile('synthetic', 'timer', 1, 10, 8, 16)
    registry = Registry([profile], [Assignment('lab', 'node', 'synthetic', 0)])
    frames = []
    for index in range(size):
        codes = tuple(gen.randrange(11) for _ in range(4))
        source = Origin('lab', 'node', 'boot', index)
        frame = diagnostic_frame(source, index, 'synthetic', codes)
        frames.append({'kind': 'frame', 'data': frame.to_mapping()})
    return registry.dump(), frames


def benchmark(size):
    config, frames = synthetic(size, 80)
    with TemporaryDirectory() as tmp:
        journal = Journal(Path(tmp) / 'captures.sqlite')
        journal.configure(config)
        journal.append(frames)
        reader = Distributor(journal)
        window = Window(0, size, size)
        times = []
        tracemalloc.start()
        try:
            for _ in range(5):
                start = perf_counter()
                output = reader.preview(window)
                times.append(perf_counter() - start)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
    return {'frames': size, 'readings': output['fleets']['lab']['samples'],
            'p95_ms': max(times) * 1000, 'readings_per_second': 4 * size * len(times) / sum(times),
            'peak_bytes': peak}


def fuzz(rounds, seed):
    rng = Random(seed)
    reads = 0
    with TemporaryDirectory() as tmp:
        for index in range(rounds):
            size = rng.randrange(1, 40)
            config, frames = synthetic(size, rng.randrange(2**32))
            left = Journal(Path(tmp) / f'ordered-{index}.sqlite')
            right = Journal(Path(tmp) / f'scrambled-{index}.sqlite')
            left.configure(config)
            right.configure(config)
            left.append(frames)
            submissions = frames + rng.choices(frames, k=rng.randrange(size))
            rng.shuffle(submissions)
            cursor = 0
            while cursor < len(submissions):
                step = rng.randrange(1, 9)
                right.append(submissions[cursor:cursor + step])
                cursor += step
            window = Window(0, size, size)
            if Distributor(left).preview(window) != Distributor(right).preview(window):
                raise ValueError(f'replayed window changed at seed {seed}, case {index}')
            reads += size * 4
    return {'trials': rounds, 'seed': seed, 'verified_readings': reads}
