// Included once in CvPlayer.cpp. All IDs below include the free-list generation.
#include "TurnRoster.h"
#include <algorithm>
#include <map>
#include <set>
namespace TurnRoster
{
	typedef std::vector<int> IDs;
	typedef std::map<int,IDs> Buckets;
	static bool valid(int owner) { return owner >= 0 && owner < MAX_PLAYERS; }
	struct Ledger
	{
		std::set<int> spent;
		bool initialized;
		Ledger() : initialized(false) {}
	};
	static Ledger healing[MAX_PLAYERS];
	typedef std::pair<int,int> Key;
	typedef std::vector<Key> Providers;
	static std::map<Key,Providers> medics;
	static std::map<Key,int> finished;
	static IDs self, march;
	static std::vector<PromotionTypes> removal;
	static std::vector<int> blocked;
	static bool built = false;
	static void catalog()
	{
		if (built) return;
		const char* lines[] = {"PROMOTIONLINE_SELF_HEAL", "PROMOTIONLINE_SELF_REPAIR"};
		for (int i=0; i<2; ++i)
		{
			const int line=GC.getInfoTypeForString(lines[i],true);
			if (line<0) continue;
			const CvPromotionLineInfo& info=GC.getPromotionLineInfo((PromotionLineTypes)line);
			for (int j=0; j<info.getNumPromotions(); ++j) self.push_back(info.getPromotion(j));
		}
		const char* names[] = {"PROMOTION_QUICK_MARCH_STATUS_HS_SM","PROMOTION_QUICK_MARCH_STATUS","PROMOTION_QUICK_MARCH_STATUS_HS"};
		for (int i=0; i<3; ++i)
		{
			const int id=GC.getInfoTypeForString(names[i],true);
			if (id>=0) march.push_back(id);
		}
		built=true;
	}
	static void buildStatuses()
	{
		if (!removal.empty()) return;
		for (int i=0; i<GC.getNumStatusPromotions(); ++i)
		{
			const CvPromotionInfo& info=GC.getPromotionInfo(GC.getStatusPromotion(i));
			PromotionTypes first=NO_PROMOTION;
			for (int j=0; j<GC.getNumStatusPromotions(); ++j)
			{
				const PromotionTypes id=GC.getStatusPromotion(j);
				const CvPromotionInfo& other=GC.getPromotionInfo(id);
				if (info.getPromotionLine()==other.getPromotionLine() && other.getLinePriority()==1)
				{
					first=id;
					break;
				}
			}
			removal.push_back(first);
			int mask=0;
			for (int d=0; d<NUM_DOMAIN_TYPES; ++d)
			{
				const PromotionLineTypes line=info.getPromotionLine();
				if (info.isNotOnDomainType(d) || (line!=NO_PROMOTIONLINE && GC.getPromotionLineInfo(line).isNotOnDomainType(d)))
					mask|=1<<d;
			}
			blocked.push_back(mask);
		}
	}
	static bool holds(const CvUnit& u,const IDs& list)
	{
		for (size_t i=0; i<list.size(); ++i)
			if (u.isHasPromotion((PromotionTypes)list[i])) return true;
		return false;
	}
	bool selfHeal(const CvUnit& u) { catalog(); return holds(u,self); }
	bool marching(const CvUnit& u) { catalog(); return holds(u,march); }
	PromotionTypes removeStatus(int index) { buildStatuses(); return removal[index]; }
	bool statusAllowed(const CvUnit& unit,int index)
	{
		buildStatuses();
		const int domain=unit.getDomainType();
		return domain<0 || domain>=NUM_DOMAIN_TYPES || !(blocked[index] & (1<<domain))
			|| unit.isHasPromotion(GC.getStatusPromotion(index));
	}

	static Key identity(const CvUnit& u) { return Key(u.getOwner(),u.getID()); }
	bool complete(const CvUnit& u,int line)
	{
		std::map<Key,int>::const_iterator it=finished.find(identity(u));
		return it!=finished.end() && it->second==line;
	}
	void completed(const CvUnit& u,int line) { finished[identity(u)]=line; }
	void forgetBuild(const CvUnit& u) { finished.erase(identity(u)); }

	void used(const CvUnit& u)
	{
		if (valid(u.getOwner())) healing[u.getOwner()].spent.insert(u.getID());
	}
	void medicsChanged(const CvPlot& p) { medics.erase(Key(p.getX(),p.getY())); }
	static void inspect(const CvPlot& p,TeamTypes team,UnitCombatTypes type,bool same,int& amount,CvUnit*& best)
	{
		const Key key(p.getX(),p.getY());
		if (!medics.count(key))
		{
			Providers& list=medics[key];
			foreach_(const CvUnit* u,p.units())
				if (u->getNumHealSupportTotal()>0) list.push_back(identity(*u));
		}
		const Providers& list=medics[key];
		for (size_t i=0; i<list.size(); ++i)
		{
			CvUnit* u=GET_PLAYER((PlayerTypes)list[i].first).getUnit(list[i].second);
			if (!u || u->getID()!=list[i].second || u->plot()!=&p || u->getTeam()!=team || !u->hasHealSupportRemaining()) continue;
			int rate=same ? u->getSameTileHeal() : u->getAdjacentTileHeal();
			if (type!=NO_UNITCOMBAT)
				rate+=same ? u->getHealUnitCombatTypeTotal(type) : u->getHealUnitCombatTypeAdjacentTotal(type);
			if (rate>amount) { amount=rate; best=u; }
		}
	}
	CvUnit* medic(const CvPlot& p,TeamTypes team,UnitCombatTypes type,int& amount)
	{
		CvUnit* best=NULL;
		inspect(p,team,type,true,amount,best);
		foreach_(const CvPlot* nearPlot,p.adjacent())
			if (nearPlot->area()==p.area()) inspect(*nearPlot,team,type,false,amount,best);
		return best;
	}

	// Only skip work whose result is discarded. Keep Python and plot
	// callbacks (including callbacks supplied by modules) in the old order.
	bool optionalEvent(const CvEventTriggerInfo& e)
	{
		return e.getProbability()>=0 && (!e.isProbabilityUnitMultiply() || !e.getNumUnits()
			|| (!e.isUnitsOnPlot() && !*e.getPythonCanDoUnit()));
	}

	struct Army
	{
		Buckets types, roles;
		bool ready;
		Army() : ready(false) {}
		void build(const CvPlayer& p)
		{
			if (ready) return;
			foreach_(const CvUnit* u,p.units())
			{
				types[u->getUnitType()].push_back(u->getID());
				roles[u->AI_getUnitAIType()].push_back(u->getID());
			}
			ready=true;
		}
	};
	static Army armies[MAX_PLAYERS];
	struct Airspace
	{
		Dispatch::Index nearby, ranged;
		std::set<int> moved;
		int reach, bonus;
		bool ready;
		Airspace() : reach(0), bonus(0), ready(false) {}
		void add(const CvUnit& u)
		{
			const int extra=u.personalAirRangeChange();
			const int distance=u.getUnitInfo().getAirRange()+extra;
			// Any member of a stack can receive interception from support.
			// A commander or commodore can also lend its personal range.
			bonus=std::max(bonus,extra);
			const bool local=distance<=0 && u.getDomainType()!=DOMAIN_AIR;
			(local ? nearby : ranged).add(u.getID(),u.getX(),u.getY());
			if (!local) reach=std::max(reach,distance);
		}
		void build(const CvPlayer& p)
		{
			if (!ready)
			{
				foreach_(const CvUnit* u,p.units()) add(*u);
				ready=true;
			}
			for (std::set<int>::const_iterator it=moved.begin(); it!=moved.end(); ++it)
			{
				const CvUnit* u=p.getUnit(*it);
				if (u && u->getID()==*it && !p.isTempUnit(u)) add(*u);
			}
			moved.clear();
		}
	};
	static Airspace skies[MAX_PLAYERS];
	void moved(const CvUnit& u,const CvPlot& p)
	{
		if (!valid(u.getOwner())) return;
		Airspace& air=skies[u.getOwner()];
		if (!air.ready) return;
		air.nearby.erase(u.getID(),p.getX(),p.getY());
		air.ranged.erase(u.getID(),p.getX(),p.getY());
		air.moved.insert(u.getID());
	}
	void position(int owner)
	{
		if (valid(owner) && skies[owner].ready) skies[owner]=Airspace();
	}
	void membership(int owner)
	{
		position(owner);
		if (valid(owner) && armies[owner].ready) armies[owner]=Army();
	}

	static void append(IDs& ids,const IDs& part) { ids.insert(ids.end(),part.begin(),part.end()); }
	static void within(IDs& ids,const Dispatch::Index& index,const CvPlot& goal,int range)
	{
		if (index.empty()) return;
		Dispatch::Search search;
		search.start(index,goal.getX(),goal.getY(),NULL,range);
		for (int id=search.next(); id>=0; id=search.next()) ids.push_back(id);
	}
	static bool slotOrder(int a,int b) { return (a&FLTA_INDEX_MASK)<(b&FLTA_INDEX_MASK); }
	Candidates::Candidates(const CvPlayer& p,Filter filter,int key,const CvPlot* goal,const std::vector<UnitAITypes>* roles)
		: owner(p), indexed(false), cursor(-1)
	{
		const int id=p.getID();
		if (!valid(id)) return;
		if (filter==AIR)
		{
			if (!SmartUnits::enabled || !TurnIndexes::mapEnabled || !goal) return;
			Airspace& air=skies[id];
			air.build(p);
			const int national=std::max(p.getNationalFlightOperationRangeChange(),p.getNationalMissileRangeChange());
			const int plus=std::max(0,GET_TEAM(p.getTeam()).getExtraMoves(DOMAIN_AIR)+national);
			// AIR key is the radius of the candidate target region. A direct
			// combat query still uses zero and the original target-only bounds.
			within(ids,air.nearby,*goal,air.bonus+key);
			within(ids,air.ranged,*goal,air.reach+air.bonus+plus+key);
		}
		else
		{
			if (!SmartUnits::enabled || p.isHumanPlayer(true) || p.isNPC()) return;
			if (filter==EVENT)
			{
				const CvEventTriggerInfo& event=GC.getEventTriggerInfo((EventTriggerTypes)key);
				if (!SmartPython::enabled || !event.getNumUnitsRequired() || event.isUnitsOnPlot() || *event.getPythonCanDoUnit()) return;
			}
			else if (filter==TYPE || filter==LEADER)
			{
				if (!Support::enabled) return;
				if (roles && std::find(roles->begin(),roles->end(),NO_UNITAI)!=roles->end()) return;
				if (filter==LEADER && !roles && GC.getGame().isOption(GAMEOPTION_COMBAT_SIZE_MATTERS)) return;
			}
			else if (!EmpireAI::enabled) return;

			Army& army=armies[id];
			army.build(p);
			if (filter==ROLE) append(ids,army.roles[key]);
			else if (filter==TYPE) append(ids,army.types[key]);
			else if (filter==EVENT)
			{
				const CvEventTriggerInfo& event=GC.getEventTriggerInfo((EventTriggerTypes)key);
				for (int i=0; i<event.getNumUnitsRequired(); ++i)
					append(ids,army.types[event.getUnitRequired(i)]);
			}
			else
			{
				if (roles)
					for (size_t i=0; i<roles->size(); ++i) append(ids,army.roles[(*roles)[i]]);
				for (Buckets::const_iterator it=army.types.begin(); it!=army.types.end(); ++it)
				{
					if (it->second.empty()) continue;
					const CvUnitInfo& info=GC.getUnitInfo((UnitTypes)it->first);
					if (filter==FAITH ? info.getReligionSpreads(key)>0 :
						filter==CORP ? info.getCorporationSpreads(key)>0 :
						(info.getMaxGlobalInstances()>0 && info.getMaxGlobalInstances()<7))
						append(ids,it->second);
				}
			}
		}
		// Native slot order resolves equal scores and integer rounding in air combat.
		std::sort(ids.begin(),ids.end(),slotOrder);
		ids.erase(std::unique(ids.begin(),ids.end()),ids.end());
		cursor=0;
		indexed=true;
	}
	CvUnit* Candidates::next()
	{
		if (!indexed) return cursor<0 ? owner.firstUnit(&cursor) : owner.nextUnit(&cursor);
		while ((size_t)cursor<ids.size())
		{
			const int id=ids[cursor++];
			CvUnit* u=owner.getUnit(id);
			if (u && u->getID()==id && !owner.isTempUnit(u)) return u;
		}
		return NULL;
	}
	bool target(const CvPlot& p,TeamTypes team,DomainTypes domain)
	{
		foreach_(const CvUnit* u,p.units())
			if (u->getDomainType()==domain && atWar(u->getTeam(),team) && !GET_PLAYER(u->getOwner()).isTempUnit(u)) return true;
		return false;
	}
}
