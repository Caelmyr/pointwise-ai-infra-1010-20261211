from email.message import Message
import json
from railwatch.console.service import Console
from railwatch.console.transport import payload_length
from support import WithJournal, captures


class TestConsoleTests(WithJournal):
    def setUp(self):
        super().setUp()
        self.console = Console(self.journal)

    def test_health(self):
        result = self.console.dispatch('GET', '/healthz')
        self.assertEqual(result.code, 200)
        self.assertEqual(result.payload, {'status': 'ok'})

    def test_routes_describe_captures(self):
        self.assertIn('/api/captures', self.console.dispatch('GET', '/routes').payload['POST'])

    def test_repeated_parameters_fail_validation(self):
        response = self.console.dispatch('GET', '/api/edition?name=a&name=b')
        self.assertEqual(response.code, 400)

    def test_length_validation_rejects_ambiguity(self):
        headers = Message()
        headers['Content-Length'] = '1'
        headers['Content-Length'] = '2'
        with self.assertRaisesRegex(ValueError, 'single'):
            payload_length(headers)

    def test_edit_cycle_uses_committed_data(self):
        accepted = self.console.dispatch('POST', '/api/captures', json.dumps(captures()).encode())
        self.assertEqual(accepted.payload['frames'], 6)
        request = {'name': 'shift', 'window': {'start': 100, 'stop': 110, 'cutoff': 110}}
        issued = self.console.dispatch('POST', '/api/publish', json.dumps(request).encode())
        read = self.console.dispatch('GET', '/api/open?name=shift&fleet=north')
        self.assertEqual(read.payload['digest'], issued.payload['digest'])

    def test_wrong_scope_returns_not_found(self):
        request = {'name': 'north', 'window': {'start': 100, 'stop': 110, 'cutoff': 110, 'fleets': ['north']}}
        self.assertEqual(self.console.dispatch('POST', '/api/publish', json.dumps(request).encode()).code, 200)
        self.assertEqual(self.console.dispatch('GET', '/api/open?name=north&fleet=south').code, 404)

    def test_edition_list_has_literal_prefix_matching(self):
        for name in ('prod_a', 'prod-b', 'stage-a'):
            request = {'name': name, 'window': {'start': 100, 'stop': 110, 'cutoff': 110}}
            result = self.console.dispatch('POST', '/api/publish', json.dumps(request).encode())
            self.assertEqual(result.code, 200)
        result = self.console.dispatch('GET', '/api/editions?starts=prod_')
        rows = result.payload['editions']
        self.assertEqual([row['name'] for row in rows], ['prod_a'])

    def test_compare_rejects_unknown_published_name(self):
        request = json.dumps({'older': 'one', 'newer': 'two'}).encode()
        result = self.console.dispatch('POST', '/api/compare', request)
        self.assertEqual(result.code, 404)
        self.assertIn('unknown edition one', result.payload['error'])

    def test_dictionary_catalog_lists_limit_metrics(self):
        result = self.console.dispatch('GET', '/api/dictionaries')
        self.assertEqual(result.code, 200)
        catalog = {row['dictionary']: row['metrics'] for row in result.payload['dictionaries']}
        self.assertEqual(catalog['rail-limit-fine-v1'], ['rail-at', 'rail-above'])
        self.assertEqual(catalog['rail-limit-merged-v1'], ['rail-at-or-above'])

    def test_limit_publish_excludes_unproven_fleet_and_open_fails(self):
        accepted = self.console.dispatch('POST', '/api/captures', json.dumps(captures()).encode())
        self.assertEqual(accepted.payload['frames'], 6)
        request = {'name': 'fine', 'window': {'start': 100, 'stop': 110, 'cutoff': 110},
                   'dictionary': 'rail-limit-fine-v1'}
        issued = self.console.dispatch('POST', '/api/publish', json.dumps(request).encode())
        self.assertEqual(issued.payload['scope'], ['north'])
        self.assertEqual(issued.payload['excluded'][0]['fleet'], 'south')
        allowed = self.console.dispatch('GET', '/api/open?name=fine&fleet=north&key=rail-above')
        self.assertEqual(allowed.payload['value']['count'], 1)
        denied = self.console.dispatch('GET', '/api/open?name=fine&fleet=south&key=rail-above')
        self.assertEqual(denied.code, 404)
        wrong_key = self.console.dispatch(
            'GET', '/api/open?name=fine&fleet=north&key=rail-at-or-above')
        self.assertEqual(wrong_key.code, 404)

    def test_unknown_dictionary_is_a_bad_request(self):
        request = {'name': 'fine', 'window': {'start': 100, 'stop': 110, 'cutoff': 110},
                   'dictionary': 'made-up'}
        result = self.console.dispatch('POST', '/api/publish', json.dumps(request).encode())
        self.assertEqual(result.code, 400)
