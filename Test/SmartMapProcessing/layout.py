"""Export only the fields needed for the visible-unit candidate benchmark."""
import struct
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'PhasedTurns'))
import sunlight


def export(data, target):
    plots, teams, units = (sunlight.records(data, name) for name in ('CvPlot','CvTeam','CvUnit'))
    assert (len(plots),len(teams),len(units)) == (13824,51,14671)
    live = []
    for i, pos in enumerate(teams):
        if i+1<len(teams) and teams[i+1]-pos<3000:
            continue
        if sunlight.field(data, teams[0], pos, b'CvTeam::m_iAliveCount', 'i') > 0:
            live.append(i)
    assert len(live)==42
    # The validated save has no stolen-visibility arrays. The dynamic tests
    # cover combined normal and stolen sight and independent fog transitions.
    assert data.find(b'CvPlot::m_aiStolenVisibilityCount') < 0

    def tag(name):
        off = data.find(b'CvPlot::'+name,plots[0],plots[1])
        assert off>0
        return data[off-9:off-5]

    sight = tag(b'm_aiVisibilityCount') + struct.pack('<I',51)
    resource = tag(b'm_eBonusType') + struct.pack('<I',2)
    visibility = bytearray()
    owners, bonuses = [], []
    for i, pos in enumerate(plots):
        end = plots[i+1] if i+1<len(plots) else pos+5000
        rec = data[pos:end]
        assert rec.count(sight)==1 and rec.count(resource)==1
        offset = rec.index(sight)+8
        visibility.extend(rec[offset:offset+102])
        bonuses.append(struct.unpack_from('<i', rec, rec.index(resource)+8)[0])
        owners.append(sunlight.field(data,plots[0],pos,b'CvPlot::m_eOwner','b'))
        x,y = (sunlight.field(data,plots[0],pos,b'CvPlot::m_i'+axis,'h') for axis in (b'X',b'Y'))
        assert x+y*144 == i
    counts = [0]*len(plots)
    for pos in units:
        x,y = (sunlight.field(data,units[0],pos,b'CvUnit::m_i'+axis,'i') for axis in (b'X',b'Y'))
        if x>=0 and y>=0:
            counts[x+y*144]+=1
    assert sum(counts)==14630 and sum(n>0 for n in counts)==2901
    with target.open('wb') as out:
        out.write(visibility)
        for values in (owners,counts,live,bonuses):
            out.write(struct.pack('<%di'%len(values),*values))


if __name__=='__main__':
    sunlight.export=export
    sunlight.main(Path(sys.argv[1]),Path(sys.argv[2]))
