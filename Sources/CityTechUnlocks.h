#pragma once
#include "RuleIndex.h"

namespace AdaptiveCities
{
	// Share immutable prerequisite IDs across teams. Check actual legality
	// per city, including resources, population and production restrictions.
	class TechUnlocks
	{
		TechTypes tech;
		const RuleIndex::IDs *units, *buildings, *projects, *processes;
	public:
		explicit TechUnlocks(TechTypes id) : tech(id), units(NULL), buildings(NULL), projects(NULL), processes(NULL) {}

		bool available(const CvCity& city)
		{
			if (!units)
			{
				units = &RuleIndex::related(RuleIndex::TECH_UNITS, tech);
				buildings = &RuleIndex::related(RuleIndex::TECH_BUILDINGS, tech);
				projects = &RuleIndex::related(RuleIndex::TECH_PROJECTS, tech);
				processes = &RuleIndex::related(RuleIndex::TECH_PROCESSES, tech);
			}
			for (size_t i = 0; i < processes->size(); ++i)
				if (city.canMaintain((ProcessTypes)(*processes)[i])) return true;
			for (size_t i = 0; i < projects->size(); ++i)
				if (city.canCreate((ProjectTypes)(*projects)[i])) return true;
			for (size_t i = 0; i < buildings->size(); ++i)
				if (city.canConstruct((BuildingTypes)(*buildings)[i])) return true;
			for (size_t i = 0; i < units->size(); ++i)
				if (city.canTrain((UnitTypes)(*units)[i])) return true;
			return false;
		}
	};
}
