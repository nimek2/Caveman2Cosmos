// One classification pass in free-list order. A callback may recycle a
// later slot, or change a group's domain while an earlier pass is running.
namespace TurnRoster
{
	typedef std::map<int,int> Slots;
	struct Schedule
	{
		Slots missions, changed;
		bool ready, walking;
		Schedule() : ready(false), walking(false) {}
	};
	static Schedule turns[MAX_PLAYERS];

	void groupChanged(int owner,int id)
	{
		if (!valid(owner) || id<0) return;
		Schedule& s=turns[owner];
		if (s.ready) s.missions[id&FLTA_INDEX_MASK]=id;
		if (s.walking) s.changed[id&FLTA_INDEX_MASK]=id;
	}
	static int phase(const CvSelectionGroup& g)
	{
		if (!g.plot()) return -1;
		switch (g.getDomainType())
		{
		case DOMAIN_IMMOBILE: return 0;
		case DOMAIN_AIR: return 1;
		case DOMAIN_SEA: return 2;
		case NO_DOMAIN: return -1;
		default: return 3;
		}
	}
	static bool pending(const CvSelectionGroup& g)
	{
		if (!g.getNumUnits() || g.getLengthMissionQueue()) return true;
		foreach_(const CvUnit* u,g.units())
			if (u->isDelayedDeath()) return true;
		return false;
	}
	static void remember(Schedule& s,const CvSelectionGroup& g)
	{
		if (pending(g)) s.missions[g.getID()&FLTA_INDEX_MASK]=g.getID();
	}
	static void restore(CvPlayer& p)
	{
		Ledger& l=healing[p.getID()];
		if (!l.initialized)
		{
			foreach_(CvSelectionGroup* g,p.groups()) g->resetHealing();
			l.initialized=true;
		}
		else
			for (std::set<int>::const_iterator it=l.spent.begin(); it!=l.spent.end(); ++it)
			{
				CvUnit* u=p.getUnit(*it);
				if (u && u->getID()==*it) u->setHealSupportUsed(0);
			}
		l.spent.clear();
	}
	bool domains(CvPlayer& p)
	{
		if (!SmartUnits::enabled || p.isHumanPlayer(true)) return false;
		Schedule& s=turns[p.getID()];
		if (s.walking) return false;
		if (!SmartUnits::timers(p,true))
			foreach_(CvSelectionGroup* g,p.groups()) g->doDelayedDeath();
		restore(p);
		IDs lists[4];
		s.missions.clear();
		foreach_(const CvSelectionGroup* g,p.groups())
		{
			const int pass=phase(*g);
			if (pass>=0) lists[pass].push_back(g->getID());
			remember(s,*g);
		}
		s.ready=s.walking=true;
		for (int pass=0; pass<4; ++pass)
		{
			size_t pos=0;
			int slot=-1;
			for (;;)
			{
				Slots::const_iterator change=s.changed.upper_bound(slot);
				const bool more=pos<lists[pass].size();
				if (!more && change==s.changed.end()) break;
				const bool revised=change!=s.changed.end() && (!more || change->first<=(lists[pass][pos]&FLTA_INDEX_MASK));
				const int id=revised ? change->second : lists[pass][pos];
				slot=id&FLTA_INDEX_MASK;
				if (more && (lists[pass][pos]&FLTA_INDEX_MASK)==slot) ++pos;
				CvSelectionGroup* g=SmartUnits::lookup(p,id);
				if (g && (!revised || phase(*g)==pass)) g->doTurn();
			}
		}
		s.changed.clear();
		s.walking=false;
		return true;
	}
	bool missions(CvPlayer& p)
	{
		if (!SmartUnits::enabled || p.isHumanPlayer(true)) return false;
		Schedule& s=turns[p.getID()];
		if (s.walking) return false;
		if (!s.ready)
		{
			foreach_(const CvSelectionGroup* g,p.groups()) remember(s,*g);
			s.ready=true;
		}
		int slot=-1;
		for (;;)
		{
			Slots::iterator it=s.missions.upper_bound(slot);
			if (it==s.missions.end()) break;
			slot=it->first;
			const int id=it->second;
			s.missions.erase(it);
			CvSelectionGroup* g=SmartUnits::lookup(p,id);
			if (g && pending(*g))
			{
				g->autoMission();
				g=SmartUnits::lookup(p,id);
				if (g) remember(s,*g);
			}
		}
		return true;
	}

	void forget(int owner)
	{
		if (!valid(owner)) return;
		membership(owner);
		healing[owner]=Ledger();
		turns[owner]=Schedule();
		medics.clear();
		finished.clear();
	}
	void beginRound()
	{
		medics.clear();
		for (int i=0; i<MAX_PLAYERS; ++i)
		{
			membership(i);
			turns[i]=Schedule();
			if (!SmartUnits::enabled) healing[i]=Ledger();
		}
		if (!SmartUnits::enabled) finished.clear();
	}
	void reset()
	{
		for (int i=0; i<MAX_PLAYERS; ++i) forget(i);
		built=false; march.clear(); self.clear(); removal.clear(); blocked.clear();
	}
}
