"""Sum the actual household generator over one entire period of its talent draw."""
import itertools
import json
from unittest.mock import patch

from remake import households


def reference():
    size = len(households.STATS)
    pairs = iter(itertools.combinations_with_replacement(range(1, 101), 2))
    rows = []
    # Share the draw across five independent test cases. Never read a save's seed.
    with patch.object(households.staff, '_seed', new=lambda key: draw):
        while batch := list(itertools.islice(pairs, size)):
            parents = tuple(zip(*batch))
            totals = [0] * len(batch)
            for draw in range(1700):
                stats = households.abilities('reference', parents)
                for i, key in enumerate(households.STATS[:len(batch)]):
                    totals[i] += stats[key]
            rows.extend((x, y, total) for (x, y), total in zip(batch, totals))
    return rows


if __name__ == '__main__':
    print(json.dumps(reference(), separators=(',', ':')))
