from dataclasses import dataclass
import json
from urllib.parse import parse_qs, urlsplit


ROUTES = {
    'GET': ('/healthz', '/routes', '/api/edition', '/api/open', '/api/editions',
            '/api/status', '/api/dictionaries'),
    'POST': ('/api/registry', '/api/captures', '/api/window', '/api/publish', '/api/compare'),
}


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    query: dict[str, list[str]]
    body: object = None

    @classmethod
    def decode(cls, method, target, body):
        url = urlsplit(target)
        if url.scheme or url.netloc or url.fragment:
            raise ValueError('expected local HTTP target')
        parts = parse_qs(url.query, strict_parsing=True, keep_blank_values=True, max_num_fields=6)
        return cls(method, url.path, parts, json.loads(body) if body else None)

    def param(self, key, default=None):
        values = self.query.get(key)
        if values is None and default is not None:
            return default
        if not values or len(values) != 1 or not values[0]:
            raise ValueError(f'expected one query parameter {key}')
        return values[0]

    def restrict(self, *names):
        if set(self.query) - set(names):
            raise ValueError('unexpected query parameter')


@dataclass(frozen=True)
class Response:
    code: int
    payload: object

    def encode(self):
        return (json.dumps(self.payload, ensure_ascii=False, allow_nan=False, sort_keys=True) + '\n').encode()
