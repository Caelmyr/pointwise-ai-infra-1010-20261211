from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ..editions.contracts import Compare, Metric, Publish
from ..editions.service import Distributor
from ..journal.contracts import CaptureConflict
from ..windows.contracts import Window
from .contracts import Request, Response, ROUTES
from .transport import json_media_type, payload_length, read_payload


class Console:
    def __init__(self, journal):
        self.journal = journal
        self.distributor = Distributor(journal)
        self._actions = {
            ('POST', '/api/registry'): self._configure,
            ('POST', '/api/captures'): self._capture,
            ('POST', '/api/window'): self._window,
            ('POST', '/api/publish'): self._publish,
            ('GET', '/api/edition'): self._edition,
            ('GET', '/api/open'): self._open,
            ('GET', '/api/status'): self._status,
            ('GET', '/api/editions'): self._editions,
            ('GET', '/api/dictionaries'): self._dictionaries,
            ('POST', '/api/compare'): self._compare,
        }

    def _configure(self, request):
        request.restrict()
        return {'registry': self.journal.configure(request.body)}

    def _capture(self, request):
        request.restrict()
        if not isinstance(request.body, list) or len(request.body) > 4096:
            raise ValueError('captures must be an array of at most 4096 messages')
        return asdict(self.journal.append(request.body))

    def _window(self, request):
        request.restrict()
        return self.distributor.preview(Window.from_mapping(request.body))

    def _publish(self, request):
        request.restrict()
        return self.distributor.publish(Publish.from_mapping(request.body))

    def _edition(self, request):
        request.restrict('name')
        return self.distributor.describe(request.param('name'))

    def _open(self, request):
        request.restrict('name', 'fleet', 'key')
        return self.distributor.open(Metric(request.param('name'), request.param('fleet'),
                                            request.param('key', 'distribution')))

    def _status(self, request):
        request.restrict()
        return self.journal.status()

    def _editions(self, request):
        request.restrict('starts', 'limit')
        prefix = request.param('starts') if 'starts' in request.query else ''
        limit_text = request.param('limit', '50')
        if not limit_text.isascii() or not limit_text.isdecimal() or len(limit_text) > 3:
            raise ValueError('limit must be a decimal value with at most three digits')
        return {'editions': self.journal.editions(prefix, int(limit_text))}

    def _compare(self, request):
        request.restrict()
        return self.distributor.compare(Compare.from_mapping(request.body))

    def _dictionaries(self, request):
        request.restrict()
        return {'dictionaries': self.distributor.dictionary_catalog()}

    def dispatch(self, method, target, blob=b''):
        try:
            request = Request.decode(method, target, blob)
            if request.method == 'GET' and request.path == '/healthz':
                return Response(200, {'status': 'ok'})
            if request.method == 'GET' and request.path == '/routes':
                return Response(200, ROUTES)
            endpoint = self._actions.get((request.method, request.path))
            if endpoint is None:
                return Response(404, {'error': 'unknown route'})
            return Response(200, endpoint(request))
        except CaptureConflict as exc:
            return Response(409, {'error': str(exc)})
        except LookupError as exc:
            return Response(404, {'error': str(exc)})
        except ValueError as exc:
            return Response(400, {'error': str(exc)})


def handler(console):
    class Endpoint(BaseHTTPRequestHandler):
        def do_GET(self):
            self._serve()

        def do_POST(self):
            self._serve()

        def _serve(self):
            try:
                body = read_payload(self.rfile, payload_length(self.headers))
                json_media_type(self.headers, body)
            except ValueError as exc:
                response = Response(413, {'error': str(exc)})
            else:
                response = console.dispatch(self.command, self.path, body)
            payload = response.encode()
            self.send_response(response.code)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    return Endpoint


def serve(journal, bind, port):
    with ThreadingHTTPServer((bind, port), handler(Console(journal))) as server:
        server.serve_forever()
