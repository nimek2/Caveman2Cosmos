"""Compare complete old/new native view engines and count redundant edge work."""
import json,subprocess
from NativeRegression import ROOT,compile_and_run
from TradeNetworkViewsRegression import fixture,without_includes

current=(ROOT/'Sources/TradeNetworkViews.cpp').read_text('latin1')
previous=subprocess.check_output(['git','show','db01ac8ec:Sources/TradeNetworkViews.cpp'],cwd=ROOT).decode('latin1')
marker=' printf("PASS production TradeNetworkViews:'
assert fixture.count(marker)==1
probe=r'''
 // Cold complete road components exercise the same visited-label shortcut
 // on both physical and threshold graphs. Keep all existing oracle cases.
 GC.current=0;CvMap&dense=GC.getMap();worldFreeTrade=false;
 for(int t=0;t<4;++t){teams[t]=CvTeam();players[t].team=t;}
 for(CvPlot&p:dense.plots){p.owner=0;p.road=0;p.rail=-1;p.terrain=0;p.river=false;p.impassable=false;p.fort=false;p.city=NULL;
  for(int t=0;t<4;++t){p.blocked[t]=0;p.revealed[t]=true;}}
 TradeNetworkViews::resetAll();
 unsigned long long e0=visitedEligibility,p0=visitedPhysical,t0=visitedTier;
 for(int rebuild=0;rebuild<1000;++rebuild){
  TradeNetworkViews::resetMap(0);
  require(TradeNetworkViews::component(0,&dense.plots[0])==&dense.plots[0]);
  require(TradeNetworkViews::landConnectionAtTier(0,dense.plots[0],dense.plots.back(),1));
 }
 FILE*metrics=fopen("trade-network-@VARIANT@.json","w");assert(metrics);
 fprintf(metrics,"{\"eligibility\":%llu,\"physical\":%llu,\"tier\":%llu}",visitedEligibility-e0,visitedPhysical-p0,visitedTier-t0);fclose(metrics);
 printf("@VARIANT@ dense edge probes: eligible=%llu physical=%llu tier=%llu\n",visitedEligibility-e0,visitedPhysical-p0,visitedTier-t0);
'''
records={}
for variant,engine in [('reference',previous),('current',current)]:
    body=without_includes(engine)
    for signature,counter in [('bool eligible(const CapabilityProfile& profile, const CvPlot& plot)','visitedEligibility'),
                              ('bool physicalEdge(const CapabilityProfile& profile, const CvPlot& from, const CvPlot& to)','visitedPhysical'),
                              ('int landEdgeTier(const CapabilityProfile& profile, const CvPlot& from, const CvPlot& to)','visitedTier')]:
        needle=signature+'\n    {'
        assert body.count(needle)==1
        body=body.replace(needle,needle+'\n        ++'+counter+';')
    body='unsigned long long visitedEligibility=0,visitedPhysical=0,visitedTier=0;\n'+body
    actual=fixture.replace(without_includes(current),body)
    actual=actual.replace(marker,probe.replace('@VARIANT@',variant)+marker)
    compile_and_run(actual,'trade_visited_'+variant)
    records[variant]=json.loads((ROOT/'Build/NativeAIRegression'/('trade-network-'+variant+'.json')).read_text())
for key in ('eligibility','physical','tier'):
    assert records['current'][key]<records['reference'][key]/2,(key,records)
(ROOT/'Build/NativeAIRegression/trade-visited-comparison.json').write_text(json.dumps(records,indent=2))
print('PASS complete old/new network engines against the independent oracle; existing labels omit over half the dense-component edge predicates; no game launched')
