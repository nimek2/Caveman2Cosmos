#pragma once
#include <vector>

class CvGameObject;
namespace UnitValuation
{
	bool literalProperties(int type);
	bool negativeProperty(int type, const CvGameObject* object);
	int modifierTotal(int type);
	const std::vector<int>& promotionClasses(int promotion);

	// Transient per player. Seed from the sparse roster on first demand.
	struct Army
	{
		bool ready;
		int bombard, siege, targets;
		int landBombard, airBombard;
		std::vector<int> immune;
		Army() : ready(false), bombard(0), siege(0), targets(0), landBombard(0), airBombard(0) {}
		void change(int type, int before, int after);
	};
}
