"""Regenerate the group-size histogram from the same local Sunlight88 save."""
import sys
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'PhasedTurns'))
import sunlight


def histogram(data, target):
    units = sunlight.records(data, "CvUnit")
    assert len(units) == 14671
    groups = Counter()
    for pos in units:
        owner, gid, x, y = (sunlight.field(data, units[0], pos, b"CvUnit::" + key, 'i')
                            for key in (b'm_eOwner', b'm_iGroupID', b'm_iX', b'm_iY'))
        if x >= 0 and y >= 0:
            assert 0 <= owner < 51 and gid >= 0
            groups[owner, gid] += 1
    assert len(groups) == 10603 and sum(groups.values()) == 14630
    counts = Counter((owner, n) for (owner, gid), n in groups.items())
    target.write_text(''.join('%d %d %d\n' % (owner, n, count)
                              for (owner, n), count in sorted(counts.items())))


if __name__ == '__main__':
    sunlight.export = histogram
    sunlight.main(Path(sys.argv[1]), Path(sys.argv[2]))
