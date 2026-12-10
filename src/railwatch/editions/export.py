import csv
from io import StringIO


_COLUMNS = (
    'edition', 'digest', 'dictionary', 'fleet', 'tick_ns', 'rail', 'code', 'count', 'samples',
)


def export_rows(edition, digest, selected):
    for fleet in selected:
        if fleet not in edition.reports:
            raise LookupError('fleet is outside edition scope')
        report = edition.reports[fleet]
        identity = {
            'edition': edition.name,
            'digest': digest,
            'dictionary': edition.dictionary,
            'fleet': fleet,
            'tick_ns': report.tick_ns,
            'rail': report.rail,
            'samples': report.samples,
        }
        if not report.counts:
            yield {**identity, 'code': None, 'count': 0}
            continue
        for code, counts in report.counts:
            yield {**identity, 'code': code, 'count': counts}


def csv_text(edition, digest, selected):
    target = StringIO(newline='')
    writer = csv.DictWriter(target, fieldnames=_COLUMNS, lineterminator='\n')
    writer.writeheader()
    writer.writerows(export_rows(edition, digest, selected))
    return target.getvalue()
