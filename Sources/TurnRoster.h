#pragma once
#include <vector>
class CvPlayer;
class CvUnit;
class CvPlot;
class CvSelectionGroup;
class CvEventTriggerInfo;
namespace TurnRoster
{
	void beginRound();
	void reset();
	void forget(int owner);
	void membership(int owner);
	void position(int owner);
	void moved(const CvUnit& unit, const CvPlot& plot);
	void medicsChanged(const CvPlot& plot);
	void used(const CvUnit& unit);
	CvUnit* medic(const CvPlot& plot, TeamTypes team, UnitCombatTypes type, int& amount);
	bool selfHeal(const CvUnit& unit);
	bool marching(const CvUnit& unit);
	PromotionTypes removeStatus(int index);
	bool statusAllowed(const CvUnit& unit, int index);
	bool complete(const CvUnit& unit, int line);
	void completed(const CvUnit& unit, int line);
	void forgetBuild(const CvUnit& unit);

	bool optionalEvent(const CvEventTriggerInfo& event);
	enum Filter { AIR, ROLE, TYPE, FAITH, CORP, EVENT, LEADER };
	class Candidates
	{
		const CvPlayer& owner;
		std::vector<int> ids;
		bool indexed;
		int cursor;
	public:
		Candidates(const CvPlayer& player, Filter filter, int key, const CvPlot* goal = NULL,
			const std::vector<UnitAITypes>* roles = NULL);
		CvUnit* next();
	};
	bool target(const CvPlot& plot, TeamTypes team, DomainTypes domain);
	void groupChanged(int owner, int id);
	bool domains(CvPlayer& player);
	bool missions(CvPlayer& player);
}
