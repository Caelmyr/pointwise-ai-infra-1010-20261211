from fractions import Fraction


def recorded_moments(distribution):
    if distribution.samples == 0:
        return {'mean_ticks': None, 'variance_ticks': None, 'constant': None}
    origin = distribution.counts[0][0]
    distance = 0
    square = 0
    for code, count in distribution.counts:
        delta = code - origin
        distance += delta * count
        square += delta * delta * count
    total = distribution.samples
    mean = Fraction(distance, total) + origin
    variance = Fraction(square * total - distance**2, total**2)
    return {'mean_ticks': _parts(mean), 'variance_ticks': _parts(variance),
            'constant': variance == 0}


def _parts(fraction):
    return {'numerator': fraction.numerator, 'denominator': fraction.denominator}


def modes(distribution):
    if not distribution.samples:
        return []
    largest = max(frequency for _, frequency in distribution.counts)
    return [code for code, frequency in distribution.counts if frequency == largest]
