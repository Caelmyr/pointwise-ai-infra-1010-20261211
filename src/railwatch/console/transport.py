import re

_LENGTH = re.compile(r'[0-9]{1,9}\Z')


def payload_length(headers):
    encodings = headers.get_all('Transfer-Encoding', [])
    if encodings:
        raise ValueError('transfer encoding must be handled by the caller')
    lengths = headers.get_all('Content-Length', [])
    if not lengths:
        return 0
    if len(lengths) != 1 or not _LENGTH.fullmatch(lengths[0]):
        raise ValueError('expected a single decimal content length')
    size = int(lengths[0])
    if size > 8 * 1024**2:
        raise ValueError('content length outside accepted range')
    return size


def read_payload(stream, length):
    body = stream.read(length)
    if len(body) != length:
        raise ValueError('request body ended before declared length')
    return body


def json_media_type(headers, body):
    if not body:
        return
    types = headers.get_all('Content-Type', [])
    if len(types) > 1:
        raise ValueError('expected one content type')
    if types and types[0].split(';', 1)[0].strip().lower() != 'application/json':
        raise ValueError('capture requests use application/json')
