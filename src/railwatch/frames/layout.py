from ..recorders.contracts import natural


def decode_layout(codes, stride, used):
    natural(stride, 'stride', minimum=1, maximum=16)
    natural(used, 'used', maximum=4096)
    if len(codes) > 65536:
        raise ValueError('overlong capture')
    if used and (used - 1) * stride >= len(codes):
        raise ValueError('used slots exceed capture length')
    for code in codes:
        natural(code, 'physical slot', maximum=65535)


def encode_diagnostic(codes, lane_count, selected_lane, pad_code):
    natural(lane_count, 'lane count', minimum=1, maximum=16)
    natural(selected_lane, 'selected lane', maximum=lane_count - 1)
    natural(pad_code, 'pad code', maximum=65535)
    cells = []
    for code in codes:
        natural(code, 'physical slot', maximum=65535)
        for lane in range(lane_count):
            cells.append(code if lane == selected_lane else pad_code)
    return tuple(cells)


def occupied_addresses(size, stride, used):
    for slot in range(used):
        address = slot * stride
        if address >= size:
            raise ValueError('capture length changed after frame validation')
        yield slot, address
