#include <cassert>
#include <cstdio>
#include <vector>
enum { TRADE_TECHNOLOGIES, TRADE_RESOURCES, TRADE_GOLD, TRADE_GOLD_PER_TURN, TRADE_MAPS,
	TRADE_OPEN_BORDERS, TRADE_DEFENSIVE_PACT, TRADE_EMBASSY, TRADE_RITE_OF_PASSAGE,
	TRADE_FREE_TRADE_ZONE, TRADE_CITIES };
struct TradeData { int m_eItemType, m_iData; bool m_bOffering, m_bHidden; };
template<class T> struct CLLNode { T m_data; CLLNode* next; };
template<class T> struct CLinkList
{
	CLLNode<T>* h;
	CLLNode<T>* head() const { return h; }
	CLLNode<T>* next(CLLNode<T>* n) const { return n->next; }
	int getLength() const { int len=0; for (auto n=h;n;n=n->next) ++len; return len; }
};
struct Game
{
	unsigned long seed;
	Game& getGame() { return *this; }
	Game& getSorenRand() { return *this; }
	unsigned long getSeed() { return seed; }
} GC;
#include "TradeQuery.h"
using namespace DiplomacyReuse;
struct Deal
{
	int id, a, b;
	int getID() const { return id; }
	int getFirstPlayer() const { return a; }
	int getSecondPlayer() const { return b; }
};

struct Run
{
	std::vector<int> results;
	int visits = 0, calls = 0;
	Run(bool index, bool trade)
	{
		Scope scope(index ? 32 : 0, trade);
		std::vector<Deal> all;
		for (int i=0; i<1024; ++i) all.push_back({i,i%32,(i/32+1)%32});
		for (int p=1; p<32; ++p)
		{
			if (p==16)
			{
				Mutation cancel;
				assert(!current());
				all.erase(all.begin()+31);
				all.push_back({2000,0,31});
			}
			if (index)
			{
				if (!scope.ready) { scope.index(0,all.begin(),all.end()); visits+=all.size(); }
				for (int id : scope.deals[p]) results.push_back(id);
			}
			else for (auto d : all)
			{
				++visits;
				if ((!d.a && d.b==p) || (!d.b && d.a==p)) results.push_back(d.id);
			}
			for (int i=0; i<128; ++i)
			{
				TradeData item = {TRADE_RESOURCES,i%8,false,false};
				Query q;
				int v;
				if (!q.lookup(DENIAL,0,p,0,false,NULL,NULL,&item,v))
				{
					++calls;
					v=q.save(item.m_iData+p);
				}
				results.push_back(v);
			}
		}
	}
};
int main()
{
	Run off(false,false), on(true,true);
	assert(off.results==on.results && off.results==Run(false,true).results && off.results==Run(true,false).results);
	assert(on.visits<off.visits && on.calls<off.calls);
	Scope scope(0,true);
	CLLNode<TradeData> nodes[10] = {};
	for (int i=0;i<9;++i) nodes[i].next=&nodes[i+1];
	CLinkList<TradeData> list={nodes+8};
	auto hit=[&](int from=1, bool random=false) {
		Query q;
		int v;
		if (q.lookup(OFFER,from,2,-1,false,&list,NULL,NULL,v)) { assert(v==42); return true; }
		if (random) ++GC.seed;
		q.save(42);
		return false;
	};
	assert(!hit() && hit() && !hit(2));
	nodes[9].m_data.m_bHidden=true;
	assert(!hit() && hit());
	std::swap(nodes[8].m_data,nodes[9].m_data);
	assert(!hit(1,true) && !hit() && hit());
	{ Mutation change; assert(!hit()); }
	assert(!hit());
	nodes[9].m_data.m_eItemType=TRADE_CITIES;
	assert(!hit() && !hit());
	list.h=nodes;
	assert(!hit() && !hit());
	std::printf("PF2 PASS deal scans %d -> %d, evaluations %d -> %d, same ordered results\n",
		off.visits,on.visits,off.calls,on.calls);
}
