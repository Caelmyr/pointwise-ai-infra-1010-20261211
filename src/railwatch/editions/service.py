from ..counters.contracts import Distribution
from ..counters.service import largest_changes, summarize
from .panel import compare_reports, panel_value
from .export import csv_text
from ..recorders.contracts import token
from ..windows.contracts import Window
from ..windows.service import activity, from_journal, profile_activity
from .contracts import Edition, Metric, RECORDED_DICTIONARY


class Distributor:
    def __init__(self, journal):
        self.journal = journal

    def preview(self, window):
        selection = from_journal(self.journal, window)
        reports = summarize(selection)
        return {
            'collection': activity(selection),
            'profiles': profile_activity(selection),
            'dictionary': RECORDED_DICTIONARY,
            'fleets': {fleet: item.to_mapping() for fleet, item in reports.items()},
        }

    def publish(self, proposal):
        collection = from_journal(self.journal, proposal.window)
        edition = Edition(proposal.name, proposal.window, summarize(collection))
        digest = self.journal.persist(edition.name, edition.for_storage())
        return {**edition.index(), 'digest': digest}

    def _load(self, name):
        digest, raw = self.journal.receipt(name)
        if raw.get('edition') != name:
            raise ValueError('edition identity mismatch')
        if raw.get('dictionary') != RECORDED_DICTIONARY:
            raise ValueError('unknown recorded dictionary')
        reports = {
            fleet: Distribution.from_mapping(value)
            for fleet, value in raw['reports'].items()
        }
        edition = Edition(
            name=name,
            window=Window.from_mapping(raw['window']),
            reports=reports,
            dictionary=raw['dictionary'],
        )
        if edition.for_storage() != raw:
            raise ValueError('invalid edition representation')
        return digest, edition

    def describe(self, name):
        digest, edition = self._load(name)
        return {**edition.index(), 'digest': digest,
                'empty': [fleet for fleet, report in edition.reports.items() if report.samples == 0]}

    def open(self, request: Metric):
        digest, edition = self._load(request.edition)
        if request.fleet not in edition.reports:
            raise LookupError('fleet is outside edition scope')
        metric = edition.reports[request.fleet]
        output = panel_value(metric, request.key)
        return {
            'edition': edition.name,
            'digest': digest,
            'fleet': request.fleet,
            'dictionary': edition.dictionary,
            'key': request.key,
            'value': output,
        }

    def compare_indexes(self, older, newer):
        _, left = self._load(older)
        _, right = self._load(newer)
        return compare_reports(left.reports, right.reports)

    def compare(self, request):
        left_digest, left = self._load(request.older)
        right_digest, right = self._load(request.newer)
        summary = compare_reports(left.reports, right.reports)
        result = {
            'older': left_digest,
            'newer': right_digest,
            'scope': summary,
        }
        if request.fleet is not None:
            if request.fleet not in left.reports or request.fleet not in right.reports:
                raise LookupError('fleet requires coverage in both editions')
            before = left.reports[request.fleet]
            after = right.reports[request.fleet]
            result['fleet'] = request.fleet
            result['sample_delta'] = after.samples - before.samples
            result['changes'] = [{'code': code, 'delta': change} for code, change in
                                 largest_changes(before, after, request.limit)]
        return result

    def export(self, name, fleets=None):
        token(name, 'edition name')
        digest, edition = self._load(name)
        if fleets is None:
            fleets = sorted(edition.reports)
        elif not fleets or len(set(fleets)) != len(fleets):
            raise ValueError('export requires a set of distinct fleets')
        return csv_text(edition, digest, fleets)
