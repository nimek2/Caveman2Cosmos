#pragma once

// One short-lived index per team discovery. Build it only if a live city
// actually has a deferred production review. Never cache build legality.
namespace AdaptiveCities
{
	class TechUnlocks
	{
		TechTypes tech;
		bool indexed;
		std::vector<UnitTypes> units;
		std::vector<BuildingTypes> buildings;
		std::vector<ProjectTypes> projects;
		std::vector<ProcessTypes> processes;

		void index()
		{
			indexed = true;
			for (int i = 0; i < GC.getNumUnitInfos(); ++i)
				if (isTechRequiredForUnit(tech, (UnitTypes)i)) units.push_back((UnitTypes)i);
			for (int i = 0; i < GC.getNumBuildingInfos(); ++i)
				if (isTechRequiredForBuilding(tech, (BuildingTypes)i)) buildings.push_back((BuildingTypes)i);
			for (int i = 0; i < GC.getNumProjectInfos(); ++i)
				if (isTechRequiredForProject(tech, (ProjectTypes)i)) projects.push_back((ProjectTypes)i);
			for (int i = 0; i < GC.getNumProcessInfos(); ++i)
				if (GC.getProcessInfo((ProcessTypes)i).getTechPrereq() == tech) processes.push_back((ProcessTypes)i);
		}

	public:
		explicit TechUnlocks(TechTypes id) : tech(id), indexed(false) {}

		bool available(const CvCity& city)
		{
			if (!indexed) index();
			for (size_t i = 0; i < processes.size(); ++i)
				if (city.canMaintain(processes[i])) return true;
			for (size_t i = 0; i < projects.size(); ++i)
				if (city.canCreate(projects[i])) return true;
			for (size_t i = 0; i < buildings.size(); ++i)
				if (city.canConstruct(buildings[i])) return true;
			for (size_t i = 0; i < units.size(); ++i)
				if (city.canTrain(units[i])) return true;
			return false;
		}
	};
}
