// Build through test.py. Simulate the two bookkeeping paths with the actual
// CvCity/CvPlot function bodies. No rendering, AI, path search or save replay.
#include <cassert>
#include <chrono>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <stdint.h>
#include "TurnBatch.h"
using std::size_t;
typedef int BonusTypes;
typedef int PlayerTypes;
const int MAX_PLAYERS = 51;
const int GlobeLayer_DIRTY_BIT = 1;
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
#define FASSERT_BOUNDS(a,b,x) assert((x)>=(a) && (x)<(b))
#define SAFE_DELETE_ARRAY(p) do { delete[] (p); (p)=NULL; } while(0)
static bool phased;
namespace TurnBatch { bool enabled() { return phased; } }
static uint64_t digest;
struct Player { bool live; bool isAlive() const { return live; } } players[MAX_PLAYERS];
#define GET_PLAYER(n) players[n]
struct DLL {
	DLL* getInterfaceIFace() { return this; }
	void setDirty(int, bool) {}
} dll, *gDLL=&dll;
struct CvPlotGroup {
	static void startBulkRecalculate() {}
	static void endBulkRecalculate() {}
};
struct CvPlot {
	int index;
	bool m_bPlotGroupsDirty;
	static bool bDeferPlotGroupRecalculation;
	int getX() const { return index%144; }
	int getY() const { return index/144; }
	void updatePlotGroup(int player) { digest = digest*131 + index*53 + player; }
	void updatePlotGroup();
	static void setDeferredPlotGroupRecalculationMode(bool);
};
struct Globals {
	int bonuses;
	std::vector<CvPlot> plots;
	Globals& getMap() { return *this; }
	int getNumBonusInfos() const { return bonuses; }
	int numPlots() const { return int(plots.size()); }
	int plotNum(int x,int y) const { return y*144+x; }
	CvPlot* plotByIndex(int id) { return &plots[id]; }
} GC;
struct CvCity {
	int m_deferringBonusProcessingCount;
	int* m_paiStartDeferredSectionNumBonuses;
	int m_paiNumBonuses[902];
	struct { std::vector<int> values; } m_spreadResources;
	TurnBatch::BonusJournal m_deferredBonusChanges;
	CvCity() : m_deferringBonusProcessingCount(0), m_paiStartDeferredSectionNumBonuses(NULL) {}
	void startDeferredBonusProcessing();
	void endDeferredBonusProcessing();
	void changeNumBonuses(int index,int change);
	void processNumBonusChange(int i, int oldValue, int value)
	{
		if (oldValue != value) digest = digest*131 + i*177 + oldValue*43 + value;
	}
};
#include "bookkeeping.inc"

typedef std::chrono::steady_clock Clock;
static std::vector<CvCity> cities;
static std::vector<int> owners[MAX_PLAYERS];
static int work;
static double run(bool mode, int pass, int dirty, int scopes, int edits)
{
	phased=mode;
	digest=0;
	const Clock::time_point start=Clock::now();
	if (pass==0)
	{
		// One deferral window per city. Repeat one flag to test deduplication.
		for (size_t i=0;i<cities.size();++i)
		{
			CvPlot::setDeferredPlotGroupRecalculationMode(true);
			for(int j=0;j<dirty;++j) GC.plots[(i*97+j*17)%GC.plots.size()].updatePlotGroup();
			if(dirty) GC.plots[(i*97)%GC.plots.size()].updatePlotGroup();
			CvPlot::setDeferredPlotGroupRecalculationMode(false);
		}
	}
	else
	{
		// Each owner with cities opens 'scopes' windows. Alternate +1/-1
		// so every test starts with the identical save data.
		for(int i=0;i<MAX_PLAYERS;++i)
		{
			for(int k=0;k<scopes;++k)
			{
				for (size_t j=0;j<owners[i].size();++j)
				{
					CvCity& city=cities[owners[i][j]];
					city.startDeferredBonusProcessing();
					if (j==0) city.startDeferredBonusProcessing();
					for(int n=0;n<edits;++n)
						city.changeNumBonuses((k/2*7+37*i+n*13)%GC.bonuses,k%2?-1:1);
					if (j==0) city.endDeferredBonusProcessing();
					city.endDeferredBonusProcessing();
				}
			}
		}
	}
	double ms=std::chrono::duration<double,std::milli>(Clock::now()-start).count();
	work+=int(digest & 255);
	return ms;
}

int main(int argc,char** argv)
{
	assert(argc==2);
	std::ifstream input(argv[1]);
	int plots,count,live,deals;
	input>>plots>>count>>GC.bonuses>>live>>deals;
	assert(input && plots==13824 && count==382 && GC.bonuses==902 && live==42 && deals==1200);
	GC.plots.resize(plots);
	for(int i=0;i<plots;++i) GC.plots[i].index=i;
	for(int n=0;n<live;++n) { int id; input>>id; players[id].live=true; }
	for(int n=0;n<deals;++n) { int a,b; input>>a>>b; assert(a>=0 && b>=0); }
	cities.resize(count);
	for(int n=0;n<count;++n)
	{
		int owner; input>>owner;
		assert(players[owner].live);
		owners[owner].push_back(n);
		for(int b=0;b<GC.bonuses;++b) input>>cities[n].m_paiNumBonuses[b];
		assert(input);
	}
	const std::vector<CvCity> original=cities;
	// Opposite changes cancel. A repeated write must preserve the first
	// old value, even when the journal switches to a dense snapshot.
	for(int n=0;n<=25;++n)
	{
		uint64_t expected=0;
		for(int m=0;m<2;++m)
		{
			phased=m!=0;
			digest=0;
			CvCity test=original[0];
			test.startDeferredBonusProcessing();
			test.changeNumBonuses(900,2);
			test.startDeferredBonusProcessing();
			for(int j=n;j>0;--j) test.changeNumBonuses(j,4);
			test.changeNumBonuses(900,-2);
			test.endDeferredBonusProcessing();
			assert(digest==0);
			for(int j=1;j<=n;++j) test.changeNumBonuses(j,-2);
			test.endDeferredBonusProcessing();
			if(!m) expected=digest;
			else assert(digest==expected);
		}
	}
	const int cases[][4]={{0,0,0,0},{0,3,0,0},{1,0,2,1},{1,0,20,4},{1,0,2,902}};
	for(int s=0;s<5;++s)
	{
		const int* c=cases[s];
		std::vector<double> values[2];
		for(int rep=-6;rep<120;++rep)
		{
			uint64_t expected=0;
			for(int order=0;order<2;++order)
			{
				int mode=order^((rep+6)%2);
				double ms=run(mode!=0,c[0],c[1],c[2],c[3]);
				if(order) assert(expected==digest);
				else expected=digest;
				if(rep>=0) values[mode].push_back(ms);
			}
		}
		for(int i=0;i<count;++i) assert(std::equal(original[i].m_paiNumBonuses, original[i].m_paiNumBonuses+GC.bonuses, cities[i].m_paiNumBonuses));
		std::cout<<"case "<<s<<" median_ms p95_ms";
		for(int j=0;j<2;++j)
		{
			std::sort(values[j].begin(),values[j].end());
			std::cout<<" "<<(values[j][59]+values[j][60])*0.5<<" "<<values[j][113];
		}
		std::cout<<std::endl;
	}
	std::cout<<"checksum "<<work<<std::endl;
}
