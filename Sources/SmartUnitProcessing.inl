// Include once after the game types. A group may destroy itself or other
// groups from a timer, combat, delayed death or AI callback.
namespace SmartUnits
{
	typedef std::map<int, int> Pending;
	typedef std::vector<std::pair<int, int> > Order;
	struct Work
	{
		Pending pending;
		Order order;
		// Slot state 0 = unvisited, 1 = checked, 2 = queued. Store full IDs.
		std::vector<unsigned char> state;
		std::vector<int> wakeups;
		size_t checked;
		size_t next;
		unsigned int revision;
		bool indexed, walking, moving;
		bool cycleDirty, waitsPossible;
		Work() : checked(0), next(0), revision(0), indexed(false), walking(false), moving(false), cycleDirty(true), waitsPossible(true) {}
		void discardOrder()
		{
			++revision;
			next = 0;
			order.clear();
			state.clear(); wakeups.clear(); checked = 0;
		}
		void clear()
		{
			discardOrder();
			pending.clear();
			cycleDirty = waitsPossible = true;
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

	void reset() { beginRound(false); }
	void forget(int owner) { if (enabled && valid(owner)) work[owner].clear(); }
	void restartMoves(int owner) { if (enabled && valid(owner)) work[owner].discardOrder(); }

	// A negative scan remains valid until the next event. Consume the
	// dirty bit BEFORE callbacks, so a new event during a scan survives.
	void cycleChanged(int owner) { if (enabled && valid(owner)) work[owner].cycleDirty = true; }
	void contractWait(int owner) { if (enabled && valid(owner)) work[owner].waitsPossible = true; }
	bool checkCycle(int owner)
	{
		if (!enabled || !valid(owner)) return true;
		const bool scan = work[owner].cycleDirty;
		work[owner].cycleDirty = false;
		return scan;
	}
	bool checkWaits(int owner)
	{
		if (!enabled || !valid(owner)) return true;
		const bool scan = work[owner].waitsPossible;
		work[owner].waitsPossible = false;
		return scan;
	}

	void wake(int owner, int group)
	{
		if (!enabled || !valid(owner) || group == FFreeList::INVALID_INDEX) return;
		Work& w = work[owner];
		const size_t slot = group & FLTA_INDEX_MASK;
		if (slot < w.state.size() && w.state[slot] == 1)
		{
			w.state[slot] = 2;
			w.wakeups.push_back(group);
		}
	}

	void changed(int owner, int group, bool composition)
	{
		if (!enabled || !valid(owner) || group == FFreeList::INVALID_INDEX) return;
		Work& w = work[owner];
		TurnRoster::groupChanged(owner,group);
		if (composition)
		{
			w.cycleDirty = w.waitsPossible = true;
			w.discardOrder();
		}
		else wake(owner, group);
		// A free-list index orders visits. Resolve the complete versioned ID.
		if (w.indexed) w.pending[group & FLTA_INDEX_MASK] = group;
	}

	void removed(int owner, int group)
	{
		if (!enabled || !valid(owner)) return;
		Work& w = work[owner];
		w.discardOrder();
		w.cycleDirty = true;
		w.pending.erase(group & FLTA_INDEX_MASK);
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

	bool busy(const CvPlayer& player, bool& result)
	{
		Work* w = indexFor(player);
		if (!w) return false;
		result = false;
		// Combat may end when the opponent is removed. Check live status
		// instead of trusting a counter that would require paired callbacks.
		for (Pending::const_iterator i = w->pending.begin(); i != w->pending.end(); ++i)
		{
			CvSelectionGroup* g = lookup(player, i->second);
			if (g && g->isBusy()) { result = true; break; }
		}
		return true;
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

	// A previous update stopped on a busy group. Recheck the completed
	// prefix for new moves, cargo, attacks, forced updates and wakeups.
	// If anything is actionable, rebuild in the usual priority order.
	static bool revisit(CvSelectionGroup& g)
	{
		return g.isForceUpdate() || g.AI_isGroupAttack() || g.AI_isForceSeparate()
			|| g.getActivityType() == ACTIVITY_SLEEP || g.isCargoBusy() || g.canAnyMove(false);
	}

	bool resume(CvPlayerAI& player)
	{
		if (!enabled || !valid(player.getID()) || player.isHumanPlayer(true)) return false;
		Work& w = work[player.getID()];
		if (w.moving) { w.discardOrder(); return false; }
		if (!w.order.empty())
		{
			// Inspect each newly completed group once. Later resumes only
			// inspect woken groups and transports whose cargo may be busy.
			for (; w.checked < w.next; ++w.checked)
			{
				const int id = w.order[w.checked].second;
				const size_t slot = id & FLTA_INDEX_MASK;
				if (slot >= w.state.size()) w.state.resize(slot+1, 0);
				w.state[slot] = 1;
				wake(player.getID(), id);
			}
			size_t keep = 0;
			for (size_t n = 0; n < w.wakeups.size(); ++n)
			{
				const int id = w.wakeups[n];
				CvSelectionGroup* g = lookup(player, id);
				if (!g || revisit(*g)) { w.discardOrder(); break; }
				if (g->hasCargo()) w.wakeups[keep++] = id;
				else w.state[id & FLTA_INDEX_MASK] = 1;
			}
			if (!w.order.empty()) w.wakeups.resize(keep);
		}
		if (w.order.empty())
		{
			for (CLLNode<int>* node = player.headGroupCycleNode(); node; node = player.nextGroupCycleNode(node))
			{
				CvSelectionGroup* g = lookup(player, node->m_data);
				if (g) w.order.push_back(std::make_pair(player.AI_movementPriority(g), node->m_data));
			}
			std::sort(w.order.begin(), w.order.end());
		}
		w.moving = true;
		const unsigned int revision = w.revision;
		// Keep this pass local. A split invalidates reuse on the next
		// call, but must not cut off the remaining groups in this pass.
		Order pass;
		pass.swap(w.order);
		size_t cursor = w.next;
		for (; cursor < pass.size(); ++cursor)
		{
			CvSelectionGroup* g = lookup(player, pass[cursor].second);
			if (g && g->AI_update()) break;
		}
		w.moving = false;
		if (w.revision == revision && cursor < pass.size())
		{
			w.next = cursor; // Retry the interrupted group, never skip it.
			w.order.swap(pass);
		}
		else w.discardOrder();
		return true;
	}
}
