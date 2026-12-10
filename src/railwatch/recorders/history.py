from bisect import bisect_right


class Timeline:
    def __init__(self):
        self.assignments = []
        self.starts = []

    def add(self, assignment):
        index = bisect_right(self.starts, assignment.start)
        former = self.assignments[index - 1] if index > 0 else None
        latter = self.assignments[index] if index < len(self.assignments) else None
        if former == assignment:
            return
        for neighbor in (former, latter):
            if neighbor is not None and neighbor.overlaps(assignment):
                raise ValueError(f'overlapping assignments for {assignment.fleet}/{assignment.recorder}')
        self.assignments.insert(index, assignment)
        self.starts.insert(index, assignment.start)

    def at(self, timestamp):
        index = bisect_right(self.starts, timestamp) - 1
        if index >= 0 and self.assignments[index].contains(timestamp):
            return self.assignments[index]
        return None

    def during(self, begin, end):
        after = bisect_right(self.starts, begin)
        if after > 0 and self.assignments[after - 1].contains(begin):
            yield self.assignments[after - 1]
        for index in range(after, len(self.starts)):
            if self.starts[index] >= end:
                break
            yield self.assignments[index]
