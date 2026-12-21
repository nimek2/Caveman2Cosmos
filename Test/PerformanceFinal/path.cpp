#include "PathQueryMemo.h"
#include <cassert>
#include <cstdio>
#include <vector>
using namespace PathQueryMemo;

struct Plot { int value, padding[3]; };
struct Group
{
	mutable int calls;
	int defensiveModifierAtPlot(const Plot* p) const { ++calls; return p->value*7; }
	int AI_compareStacks(const Plot* p, unsigned flags) const { ++calls; return p->value ^ flags; }
};

std::vector<int> run(bool on, Group& group)
{
	Plot tiles[64] = {};
	std::vector<int> results;
	for (int n=0; n<16; ++n)
	{
		Scope query(&group,on);
		for (int i=0; i<64; ++i)
		{
			Plot* p=tiles+i;
			p->value=n+i;
			for (int j=0;j<12;++j)
			{
				results.push_back(defense(&group,p));
				results.push_back(stack(&group,p,j%2));
				Kind kind=j%2 ? Validity : DangerValidity;
				int result;
				if (!lookup(kind,&group,p,42,result))
				{
					++group.calls;
					result=(n+i+j)%2;
					remember(kind,&group,p,42,result);
				}
				results.push_back(result);
			}
		}
	}
	return results;
}
int main()
{
	Group off={},on={};
	assert(run(false,off)==run(true,on));
	assert(on.calls<off.calls);
	std::printf("PF3 PASS path cost/validity evaluations %d -> %d, same results\n",off.calls,on.calls);
	Scope outer(&on,true);
	int v;
	Plot p={};
	remember(Validity,&on,&p,42,123);
	assert(!lookup(Validity,&off,&p,42,v) && !lookup(Validity,&on,&p,42+Slots,v));
	assert(!lookup(DangerValidity,&on,&p,42,v));
	{
		Scope inner(&on,true);
		assert(!lookup(Validity,&on,&p,42,v));
		remember(Validity,&on,&p,42,88);
		Scope deep(&on,true);
		assert(!lookup(Validity,&on,&p,42,v));
	}
	assert(lookup(Validity,&on,&p,42,v) && v==123);
	outer.bank->epoch=~0u;
	outer.bank->begin();
	assert(!lookup(Validity,&on,&p,42,v));
}
