#include "TenderPathCache.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <vector>

#define PROFILE_FUNC() ((void)0)
#define FErrorMsg(x) assert(false)
#define GET_PLAYER(p) (assert((p)==0), GC)
typedef int UnitTypes;
typedef int PlayerTypes;
enum { NO_UNIT=-1, MOVE_NO_LAND_UNITS_ACROSS_WATER=1 };
struct CvPlot
{
	int id;
	int getX() const { return id; }
	int getY() const { return 0; }
};
struct CvUnit
{
	int type;
	bool finished;
	void finishMoves() { finished=true; }
	CvUnit* getGroup() { return this; }
};
struct Game
{
	int started, released, seed;
	CvUnit unit;
	CvUnit* getTempUnit(int type,int,int)
	{
		assert(started==released);
		++started;
		unit={type,false};
		return &unit;
	}
	void releaseTempUnit() { assert(unit.finished); ++released; }
	Game& getMap() { return *this; }
	Game& getGame() { return *this; }
	Game& getSorenRand() { return *this; }
	unsigned getSeed() { return seed; }
	int plotNum(int x,int) { return x; }
} GC;

struct CvPathGenerator
{
	int calls=0, m_iTurn=0, m_map=0;
	static bool pathEndpoints(int,const CvPlot* a,const CvPlot* b) { return a && b; }
	bool m_bFoundRoute=false;
	struct Path
	{
		int n;
		void Set(void*) { n=-1; }
		int length() const { return n; }
	} m_generatedPath;
	const Path& getLastPath() const { return m_generatedPath; }
	bool generatePath(const CvPlot* a,const CvPlot* b,CvUnit* u,int flags,int limit)
	{
		assert(u->finished && m_iTurn==-1 && flags==MOVE_NO_LAND_UNITS_ACROSS_WATER);
		++calls;
		if (u->type==99) ++GC.seed;
		m_generatedPath.n=a==b ? 0 : std::abs(a->id-b->id)+u->type;
		return m_generatedPath.n<=limit;
	}
	int hypotheticalPathLength(const CvPlot*,const CvPlot*,int,int,int,TenderPathCache*,int,int);
};
#include "TenderActual.inc"

std::vector<int> run(bool on,CvPathGenerator& search)
{
	std::vector<int> result;
	CvPlot plots[24];
	for (int i=0;i<24;++i) plots[i].id=i;
	TenderPathCache cache;
	for (int request=0;request<320;++request)
	{
		int best=0, winner=-1;
		for (int city=0;city<20;++city)
		{
			const int score=(city*17+request*31)%211;
			const int length=search.hypotheticalPathLength(plots+city,plots+(request/10)%24,
				0,city%3,request%5,on ? &cache : NULL,score,best);
			if (length<0) continue;
			const int actual=score/(1+(int)std::sqrt(length));
			if (actual>best) { best=actual; winner=city; }
		}
		if (winner!=-1) cache.clear();
		result.push_back(winner);
		result.push_back(best);
	}
	return result;
}
int main()
{
	CvPathGenerator off,on;
	assert(run(false,off)==run(true,on));
	assert(GC.started==12800 && GC.released==12800 && on.calls<off.calls);
	std::printf("PF5 PASS tender searches %d -> %d, identical winners, scores and temp lifecycles\n",off.calls,on.calls);
	CvPlot a={0}, b={1};
	TenderPathCache cache;
	CvPathGenerator g;
	auto path=[&](int limit,int score,int unit=0) {
		return g.hypotheticalPathLength(&a,&b,0,unit,limit,&cache,score,10);
	};
	assert(path(1,21)==-1 && g.calls==0); // tie after integer division
	assert(path(1,22)==1 && path(1,22)==1 && g.calls==1);
	assert(path(0,22)==-1 && path(0,22)==-1 && g.calls==2);
	assert(path(1,22,1)==-1 && g.calls==3);
	cache.clear();
	assert(path(1,22)==1 && g.calls==4);
	assert(path(1,22,99)==-1 && path(1,22,99)==-1 && GC.seed==2);
	assert(GC.started==GC.released);
}
