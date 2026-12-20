"""Diagnostic probes for the 16-slot per-group cache, independent of shared reuse."""
from pathlib import Path
import argparse
import os
import shlex
import subprocess as sp
import tempfile
from fixture import generate, src

here = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--before', help='compare against an earlier DLL revision')
parser.add_argument('--strict', action='store_true', help='return failure for any stale result or early deletion')
args = parser.parse_args()
setup = (here/'bench.cpp').read_text().split('static void profile()')[0]
setup = setup.replace('#include "reachable.inc"', """
static const CvReachablePlotSet* watched=nullptr;
static bool deleted=false;
#include "reachable.inc"
""")
probe = r'''
static bool contains(const Set& s, int plot) {return s.find(tiles+plot)!=s.end();}

static int run(int mask){
    int failures=0;
    setup(true);
    SmartUnits::enabled=mask&1;
    TurnIndexes::mapEnabled=mask&2;
    SmartPath::enabled=mask&4;
    auto& group=army[0];
    UnitWork::Frame frame(&totals,&group.head,true,timer);
    {
        Set initial(&group,0,4);
        assert(contains(initial,1));
    }
    tiles[1].blocked=true;
    TravelCache::changed(tiles[1]);
    TurnIndexes::localChange(tiles[1]);
    {
        Set repeated(&group,0,4), cold(&group,0,4,false);
        assert(!contains(cold,1));
        failures+=contains(repeated,1);
        UnitWork::Frame second(&totals,&army[1].head,true,timer);
        Set other(&army[1],0,4);
        assert(!contains(other,1));
        std::printf("mask=%d same_group=%d cold=%d other_group=%d",mask,
            contains(repeated,1),contains(cold,1),contains(other,1));
    }
    Set::ClearCache();
    {
        Set after(&group,0,4);
        std::printf(" cleared=%d",contains(after,1));
        assert(!contains(after,1));
    }
    // Observe destruction without ever dereferencing an evicted proxy.
    Set::ClearCache();
    {
        Set outer(&group,0,4);
        watched=&*outer.m_proxyTo;
        deleted=false;
        for(int i=1;i<=PLOT_SET_CACHE_SIZE;++i){
            Set nested(army+i,0,4);
            assert(contains(nested,0));
        }
        failures+=deleted;
        std::printf(" outer_deleted=%d\n",deleted);
#ifndef BASELINE
        assert(!deleted && contains(outer,0));
        Set::ClearCache();
        assert(!deleted && contains(outer,0));
#endif
    }
#ifndef BASELINE
    assert(deleted); // The final holder releases the evicted result.
    TurnIndexes::sectors.reset(0,0,0,false,false); // Exercise lazy sector initialization.
    {
        Set held(&group,0,4);
        auto it=held.begin();
        auto first=it.plot();
        held.find(tiles).setOpaqueInfo(ACTIVITY_ID_EXPLORE,21);
        int before=edges;
        Set again(&group,0,4);
        assert(before==edges && again.find(tiles).getOpaqueInfo(ACTIVITY_ID_EXPLORE)==21);
        Set larger(&group,0,8);
        assert(larger.find(tiles).getOpaqueInfo(ACTIVITY_ID_EXPLORE)==21);
        assert(contains(larger,8) && !contains(held,8));
        assert(it.plot()==first);
        ++it;
        assert(it!=held.end());
        watched=&*larger.m_proxyTo;
        deleted=false;
        Set::ClearCache();
        assert(!deleted && contains(larger,8));
        assert(contains(held,0) && !contains(held,1));
    }
    assert(deleted);
    // Re-populate the same wrapper, leaving the previous snapshot live.
    Set held(&group,0,4), live(&group,0,4);
    auto check=[&](int radius){
        live.Populate(radius);
        Set cold(&group,0,radius,false);
        assert(ReachReuse::equal(*live.m_proxyTo->m_reachablePlots,*cold.m_reachablePlots));
    };
    tiles[1].blocked=false;
    TravelCache::changed(tiles[1]);
    check(4);
    assert(contains(live,1) && !contains(held,1));
    tiles[1].revealed=false;
    TurnIndexes::localChange(tiles[1],1);
    check(4);
    tiles[1].revealed=true;
    tiles[1].occupants=1;
    tiles[1].enemy=true;
    TurnIndexes::localChange(tiles[1]);
    check(4);
    tiles[1].enemy=false;
    tiles[1].team=2;
    TravelCache::changed(tiles[1]);
    check(4);
    GC.open=true;
    TravelCache::diplomacy();
    check(4);
    tiles[1].peak=true;
    TravelCache::teamChanged(1);
    check(4);
    group.head.climb=true;
    check(4);
    assert(contains(live,1));
    tiles[1].blocked=true;
    UnitWork::invalidate();
    check(16); // Unshared range, stale frontier must be discarded.
    tiles[1].blocked=false;
    TravelCache::reset();
    check(16);
    assert(contains(live,1) && !contains(held,1));
#endif
    Set::ClearCache();
    return failures;
}
int main(){
    int issues=0;
    for(int mask=0;mask<8;++mask)issues+=run(mask);
    return issues?42:0;
}
'''

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    for rev in ([args.before, None] if args.before else [None]):
        generate(folder, rev)
        header = folder/'reachable.h'
        header.write_text(header.read_text().replace('protected:', 'public:'))
        body = folder/'reachable.inc'
        destructor = 'CvReachablePlotSet::~CvReachablePlotSet()\n{'
        text = body.read_text()
        assert text.count(destructor) == 1
        body.write_text(text.replace(destructor, destructor +
            '\n    if(this==watched){ deleted=true; watched=nullptr; }'))
        code = folder/'lifetime.cpp'
        code.write_text(setup + probe)
        exe = folder/'lifetime'
        sp.run([os.getenv('CXX','g++'), '-std=c++14', '-O2', *shlex.split(os.getenv('CXXFLAGS','')),
                *(['-DBASELINE'] if rev else []), '-I', folder, '-I', src, '-I', here, code, '-o', exe], check=True)
        print(rev or 'current', flush=True)
        result = sp.run([exe])
        if result.returncode == 42:
            print('Detected stale lookup or early deletion', flush=True)
            if args.strict and not rev:
                raise SystemExit(1)
        else:
            result.check_returncode()
