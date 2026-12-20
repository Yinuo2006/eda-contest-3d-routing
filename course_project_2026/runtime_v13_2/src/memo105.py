class BestMemo:
    """A valid best proposal stays best when occupation only removes proposals.

    The reference ordering, score, geometry and access radius are unchanged.
    A best proposal touching newly occupied sites must be recomputed from the
    FULL original proposal generator, including any formerly truncated choices.
    """
    def __init__(self, reference):
        self.reference = reference
        self.cache = {}
        self.occupied = None
        self.geometry = None
        self.calls = self.evaluations = self.hits = 0

    def __call__(self, net, rows, units, die, pitch, origin, size, occupied, pitches=2):
        self.calls += 1
        fixed = (units, tuple(die), pitch, tuple(origin), tuple(size), pitches)
        if self.geometry is None:
            self.geometry = fixed
        if fixed != self.geometry:
            raise ValueError('Geometry/access mode changed within a selection')
        now = frozenset(occupied)
        if self.occupied is not None and not self.occupied <= now:
            raise ValueError('Occupation must increase monotonically')
        self.occupied = now
        if net in self.cache:
            old_rows, best = self.cache[net]
            if rows is not old_rows:
                raise ValueError('Original terminal rows changed')
            if best is None or all(tuple(best[k]) not in now for k in ('source_site_dbu', 'return_site_dbu')):
                self.hits += 1
                return [] if best is None else [best]
        self.evaluations += 1
        result = self.reference(net, rows, units, die, pitch, origin, size, occupied, pitches)
        best = result[0] if result else None
        self.cache[net] = (rows, best)
        return [] if best is None else [best]
