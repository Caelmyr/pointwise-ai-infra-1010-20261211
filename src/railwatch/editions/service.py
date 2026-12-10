from ..counters.contracts import Distribution
from ..counters.service import largest_changes, summarize
from ..limits.contracts import (
    DICTIONARIES,
    LIMIT_DICTIONARIES,
    MERGED_LIMIT_DICTIONARY,
    RECORDED_DICTIONARY,
    LimitEdition,
    dictionary_metrics,
)
from ..limits.service import evaluate, evidence_rows, seal
from .panel import compare_reports, panel_value
from .export import csv_text
from ..recorders.contracts import token
from ..windows.contracts import Window
from ..windows.service import activity, from_journal, profile_activity
from .contracts import Edition, Metric


class Distributor:
    def __init__(self, journal):
        self.journal = journal

    def _selection(self, window):
        return from_journal(self.journal, window)

    def preview(self, window):
        selection = self._selection(window)
        reports = summarize(selection)
        evidence = evaluate(selection, reports)
        return {
            'collection': activity(selection),
            'profiles': profile_activity(selection),
            'dictionary': RECORDED_DICTIONARY,
            'fleets': {fleet: item.to_mapping() for fleet, item in reports.items()},
            'limit_evidence': evidence_rows(evidence),
            'dictionaries': self._dictionary_plan(selection, reports, evidence),
        }

    @staticmethod
    def _dictionary_plan(selection, reports, evidence):
        catalog = []
        for dictionary in LIMIT_DICTIONARIES:
            supported = []
            excluded = []
            for fleet in selection.fleets:
                proof = evidence[fleet]
                if reports[fleet].samples == 0:
                    ready, reason = False, 'no-observations'
                elif dictionary == MERGED_LIMIT_DICTIONARY:
                    ready, reason = proof.merged_ready, None
                else:
                    ready, reason = proof.fine_ready, None
                if ready:
                    supported.append(fleet)
                else:
                    excluded.append({'fleet': fleet,
                                     'reason': reason or 'unresolved-rail-marks'})
            catalog.append({'dictionary': dictionary,
                            'metrics': dictionary_metrics(dictionary),
                            'scope': sorted(supported),
                            'excluded': sorted(excluded, key=lambda row: row['fleet'])})
        return catalog

    def publish(self, proposal):
        selection = self._selection(proposal.window)
        if proposal.dictionary == RECORDED_DICTIONARY:
            edition = Edition(proposal.name, proposal.window, summarize(selection))
            digest = self.journal.persist(edition.name, edition.for_storage())
            return {**edition.index(), 'digest': digest}
        reports = summarize(selection)
        evidence = evaluate(selection, reports)
        edition = seal(proposal.name, proposal.window, proposal.dictionary,
                       selection, reports, evidence)
        digest = self.journal.persist(edition.name, edition.for_storage())
        return {**edition.index(), 'digest': digest,
                'excluded': [item.to_mapping() for item in edition.excluded],
                'metrics': dictionary_metrics(edition.dictionary)}

    def _load(self, name):
        digest, raw = self.journal.receipt(name)
        if raw.get('dictionary') in LIMIT_DICTIONARIES:
            if raw.get('edition') != name:
                raise ValueError('edition identity mismatch')
            return digest, LimitEdition.from_storage(name, raw)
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
        if isinstance(edition, LimitEdition):
            return {**edition.index(), 'digest': digest,
                    'metrics': dictionary_metrics(edition.dictionary),
                    'excluded': [item.to_mapping() for item in edition.excluded]}
        return {**edition.index(), 'digest': digest,
                'empty': [fleet for fleet, report in edition.reports.items() if report.samples == 0]}

    def open(self, request: Metric):
        digest, edition = self._load(request.edition)
        if request.fleet not in edition.reports:
            raise LookupError('fleet is outside edition scope')
        if isinstance(edition, LimitEdition):
            output = edition.reports[request.fleet].value_for(edition.dictionary, request.key)
        else:
            output = panel_value(edition.reports[request.fleet], request.key)
        return {
            'edition': edition.name,
            'digest': digest,
            'fleet': request.fleet,
            'dictionary': edition.dictionary,
            'key': request.key,
            'value': output,
        }

    def dictionary_catalog(self):
        return [{'dictionary': name, 'metrics': dictionary_metrics(name)} for name in DICTIONARIES]

    def compare_indexes(self, older, newer):
        _, left = self._load(older)
        _, right = self._load(newer)
        if left.dictionary != right.dictionary:
            raise ValueError('cannot compare editions issued under different dictionaries')
        return compare_reports(left.reports, right.reports)

    def compare(self, request):
        left_digest, left = self._load(request.older)
        right_digest, right = self._load(request.newer)
        if left.dictionary != right.dictionary:
            raise ValueError('cannot compare editions issued under different dictionaries')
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
            if isinstance(left, LimitEdition):
                result['changes'] = self._limit_changes(before, after, request.limit)
            else:
                result['changes'] = [{'code': code, 'delta': change} for code, change in
                                     largest_changes(before, after, request.limit)]
        return result

    @staticmethod
    def _limit_changes(before, after, limit):
        fields = ('at_rail', 'above_rail', 'at_or_above')
        changes = [{'metric': field, 'delta': getattr(after, field) - getattr(before, field)}
                   for field in fields if getattr(before, field) is not None
                   and getattr(after, field) is not None]
        return [row for row in changes if row['delta']][:limit]

    def export(self, name, fleets=None):
        token(name, 'edition name')
        digest, edition = self._load(name)
        if isinstance(edition, LimitEdition):
            raise ValueError('limit dictionaries do not provide CSV export')
        if fleets is None:
            fleets = sorted(edition.reports)
        elif not fleets or len(set(fleets)) != len(fleets):
            raise ValueError('export requires a set of distinct fleets')
        return csv_text(edition, digest, fleets)
