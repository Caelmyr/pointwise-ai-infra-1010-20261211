import argparse
from dataclasses import asdict
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .console.service import serve
from .editions.contracts import Metric, Publish
from .editions.service import Distributor
from .frames.service import decode_file, envelope_origins
from .journal.service import Journal
from .limits.contracts import DICTIONARIES, RECORDED_DICTIONARY
from .windows.contracts import Window
from .frames.contracts import Origin
from .workload import benchmark, fuzz


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def demo(folder):
    folder = Path(folder)
    with TemporaryDirectory() as tmp:
        journal = Journal(Path(tmp) / 'demo.sqlite')
        journal.configure(read_json(folder / 'rack-profiles.json'))
        ingested = journal.append(decode_file(folder / 'rail-captures.jsonl'))
        window = Window(100, 110, 110)
        distributor = Distributor(journal)
        issued = distributor.publish(Publish('shift-report', window))
        return {'ingested': asdict(ingested), 'report': distributor.preview(window), 'issued': issued,
                'panel': distributor.open(Metric('shift-report', 'south'))}


def build_parser():
    parser = argparse.ArgumentParser(prog='railwatch')
    parser.add_argument('--db', default='railwatch.sqlite')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('demo').add_argument('--data', default='sample_data')
    sub.add_parser('configure').add_argument('file')
    sub.add_parser('ingest').add_argument('file')
    sub.add_parser('inspect-capture').add_argument('file')
    for name in ('run', 'publish'):
        cmd = sub.add_parser(name)
        cmd.add_argument('start', type=int)
        cmd.add_argument('stop', type=int)
        cmd.add_argument('--cutoff', type=int)
        cmd.add_argument('--fleet', action='append', default=[])
        if name == 'publish':
            cmd.add_argument('name')
            cmd.add_argument('--dictionary', default=RECORDED_DICTIONARY,
                            choices=DICTIONARIES)
    cmd = sub.add_parser('open')
    cmd.add_argument('edition')
    cmd.add_argument('fleet')
    cmd.add_argument('--metric', default='distribution')
    cmd = sub.add_parser('trace')
    cmd.add_argument('fleet')
    cmd.add_argument('recorder')
    cmd.add_argument('boot')
    cmd.add_argument('sequence', type=int)
    cmd = sub.add_parser('export')
    cmd.add_argument('edition')
    cmd.add_argument('--fleet', action='append')
    cmd = sub.add_parser('serve')
    cmd.add_argument('--bind', default='127.0.0.1')
    cmd.add_argument('--port', type=int, default=8080)
    sub.add_parser('bench').add_argument('--size', type=int, default=2048)
    cmd = sub.add_parser('fuzz')
    cmd.add_argument('--rounds', type=int, default=12)
    cmd.add_argument('--seed', type=int, default=518)
    return parser


def execute(args):
    if args.command == 'demo':
        return demo(args.data)
    if args.command == 'bench':
        if not 1 <= args.size <= 500000:
            raise ValueError('invalid frame count')
        return benchmark(args.size)
    if args.command == 'fuzz':
        if not 1 <= args.rounds <= 2000:
            raise ValueError('invalid replay count')
        return fuzz(args.rounds, args.seed)
    if args.command == 'inspect-capture':
        return {'origins': envelope_origins(decode_file(args.file))}
    journal = Journal(args.db)
    if args.command == 'configure':
        return {'registry': journal.configure(read_json(args.file))}
    if args.command == 'ingest':
        return asdict(journal.append(decode_file(args.file)))
    if args.command == 'serve':
        serve(journal, args.bind, args.port)
        return None
    distributor = Distributor(journal)
    if args.command == 'trace':
        origin = Origin(args.fleet, args.recorder, args.boot, args.sequence)
        return journal.recorder_trace(*origin.as_tuple())
    if args.command == 'export':
        return distributor.export(args.edition, args.fleet)
    if args.command == 'open':
        return distributor.open(Metric(args.edition, args.fleet, args.metric))
    cutoff = args.stop if args.cutoff is None else args.cutoff
    window = Window(args.start, args.stop, cutoff, tuple(sorted(args.fleet)))
    if args.command == 'run':
        return distributor.preview(window)
    return distributor.publish(Publish(args.name, window, args.dictionary))


def main():
    parser = build_parser()
    try:
        output = execute(parser.parse_args())
    except (ValueError, LookupError, OSError) as exc:
        parser.exit(2, json.dumps({'error': str(exc)}, ensure_ascii=False) + '\n')
    if isinstance(output, str):
        print(output, end='')
    elif output is not None:
        print(json.dumps(output, ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
