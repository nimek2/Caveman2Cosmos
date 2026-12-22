// Included once in CvPlayer.cpp. Track active groups without retaining
// pointers across combat, movement or destruction callbacks.
namespace GroupTimers
{
	typedef std::map<int, int> Pending;
	struct Work
	{
		Pending pending;
		bool indexed, walking;
		Work() : indexed(false), walking(false) {}
		void clear()
		{
			pending.clear();
			indexed = false;
		}
	};
	static Work work[MAX_PLAYERS];
	bool enabled = false;

	static bool valid(int owner) { return owner >= 0 && owner < MAX_PLAYERS; }

	void beginRound(bool on)
	{
		if (enabled || on)
			for (int i = 0; i < MAX_PLAYERS; ++i) work[i].clear();
		enabled = on;
	}

	void forget(int owner) { if (enabled && valid(owner)) work[owner].clear(); }

	void changed(int owner, int group)
	{
		if (!enabled || !valid(owner) || group == FFreeList::INVALID_INDEX) return;
		Work& w = work[owner];
		if (w.indexed) w.pending[group & FLTA_INDEX_MASK] = group;
	}

	void removed(int owner, int group)
	{
		if (enabled && valid(owner)) work[owner].pending.erase(group & FLTA_INDEX_MASK);
	}

	static bool needed(const CvSelectionGroup& group)
	{
		if (group.getMissionTimer() > 0 || !group.getNumUnits()) return true;
		foreach_(const CvUnit* u, group.units())
			if (u->getCombatTimer() > 0 || u->isDelayedDeath() || u->isCombat()) return true;
		return false;
	}

	static CvSelectionGroup* lookup(const CvPlayer& player, int id)
	{
		CvSelectionGroup* g = player.getSelectionGroup(id);
		if (!g || g->getID() != id || g->getOwner() != player.getID()) return NULL;
		const CvUnit* head = g->getHeadUnit();
		return head && player.isTempUnit(head) ? NULL : g;
	}

	static Work* indexFor(const CvPlayer& player)
	{
		if (!enabled || !valid(player.getID())) return NULL;
		Work& w = work[player.getID()];
		if (w.walking) return NULL; // Reentrant engine callback uses the original walk.
		if (!w.indexed)
		{
			foreach_(CvSelectionGroup* g, player.groups())
				if (needed(*g)) w.pending[g->getID() & FLTA_INDEX_MASK] = g->getID();
			w.indexed = true;
		}
		return &w;
	}

	bool timers(const CvPlayer& player, bool deathsOnly)
	{
		Work* w = indexFor(player);
		if (!w) return false;
		w->walking = true;
		int slot = -1;
		while (w->indexed)
		{
			Pending::iterator i = w->pending.upper_bound(slot);
			if (i == w->pending.end()) break;
			slot = i->first;
			const int id = i->second;
			CvSelectionGroup* g = lookup(player, id);
			if (g)
			{
				if (deathsOnly) g->doDelayedDeath();
				else g->updateTimers();
			}
			// Never use i or g across a callback. A recycled slot waits
			// until the next sweep, just like the original free-list walk.
			i = w->pending.find(slot);
			if (i != w->pending.end() && i->second == id)
			{
				g = lookup(player, id);
				if (!g || !needed(*g)) w->pending.erase(i);
			}
		}
		w->walking = false;
		return true;
	}
}
