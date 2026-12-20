#pragma once
#include <vector>

namespace UnitValuation
{
	// Transient per player. Seed from the sparse roster on first demand.
	struct Army
	{
		bool ready;
		int bombard, siege, targets;
		std::vector<int> immune;
		Army() : ready(false), bombard(0), siege(0), targets(0) {}
		void change(int type, int before, int after);
	};
}
