from ..counters.service import coarse_codes, code_fraction, display_bounds, describe_shape


def panel_value(report, key):
    if key == 'distribution':
        return report.to_mapping()
    if key == 'display-bounds':
        return display_bounds(report)
    if key == 'code-blocks':
        return coarse_codes(report, 8)
    if key == 'recorded-shape':
        return describe_shape(report)
    if key == 'rail-share':
        return code_fraction(report, report.rail, report.rail + 1) if report.samples else None
    raise LookupError('metric is outside recorded dictionary')


def compare_reports(left, right):
    shared = left.keys() & right.keys()
    shifted = []
    empty = []
    for fleet in sorted(shared):
        prior, current = left[fleet], right[fleet]
        if bool(prior.samples) != bool(current.samples):
            empty.append(fleet)
        elif (prior.tick_ns, prior.rail) != (current.tick_ns, current.rail):
            shifted.append(fleet)
    return {'added': sorted(right.keys() - left.keys()), 'removed': sorted(left.keys() - right.keys()),
            'changed_resolution': shifted, 'changed_availability': empty}
