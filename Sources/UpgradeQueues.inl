// Included once by CvPlayerAI.cpp.
namespace UnitProgress
{
	class Queues
	{
		const CvPlayerAI& player;
		IDs ready, passes[3];
		int cursor;
		std::set<int> failed;

		void nominate(const CvUnit& u)
		{
			if (u.isDead() || !u.isReadyForUpgrade()) return;
			const UnitAITypes role = u.AI_getUnitAIType();
			if (role == UNITAI_SUBDUED_ANIMAL || role == UNITAI_WORKER) return;

			// Every pass also checks whether to disband a garrison. Spending
			// on an earlier unit can bring gold below the target mid-pass.
			const CvCity* city = u.plot()->getPlotCity();
			const bool disband = city && city->getOwner() == player.getID();
			if (!disband && choices(u, role).empty()) return;
			if (disband || u.plot()->isCity()) passes[0].push_back(u.getID());
			if (disband || role == UNITAI_ESCORT_SEA || (u.cargoSpace() > 0 && u.getSpecialCargo() == NO_SPECIALUNIT)
				|| player.AI_unitImpassableCount(u.getUnitType()) > 0) passes[1].push_back(u.getID());
			passes[2].push_back(u.getID());
		}
	public:
		const bool active;
		explicit Queues(const CvPlayerAI& p) : player(p), cursor(-1),
			active(SmartUnits::enabled && !p.isHumanPlayer(true) && !p.isNPC()) {}

		void prepare()
		{
			// Preserve native order. Collect IDs before invoking callbacks.
			foreach_(const CvUnit* u, player.units())
			{
				if (u->isPromotionReady()) ready.push_back(u->getID());
				if (ready.empty()) nominate(*u);
			}
			if (ready.empty()) return;
			for (size_t i = 0; i < ready.size(); ++i)
			{
				CvUnit* u = player.getUnit(ready[i]);
				if (u && !u->isDead() && u->isPromotionReady()) u->AI_promote();
			}
			// Promotions can change movement and cargo, or replace units.
			for (int i = 0; i < 3; ++i) passes[i].clear();
			foreach_(const CvUnit* u, player.units()) nominate(*u);
		}

		// Reuse failed probes only within this synchronous set of passes.
		// A conversion or disband can release caps, alter cargo or run events.
		void changed() { failed.clear(); }
		void attempt(CvUnit& unit, int pass)
		{
			if (!active) { unit.AI_upgrade(); return; }
			const int id = unit.getID();
			if (failed.count(id)) return;
			const int spent = player.getUpgradeRoundCount();
			// A successful upgrade may delete the original unit.
			if (unit.AI_upgrade() || spent != player.getUpgradeRoundCount()) changed();
			else if (pass < 2) failed.insert(id);
		}

		void start() { cursor = -1; }
		CvUnit* next(int pass)
		{
			if (!active) return cursor < 0 ? player.firstUnit(&cursor) : player.nextUnit(&cursor);
			const IDs& ids = passes[pass];
			while (++cursor < (int)ids.size())
			{
				CvUnit* u = player.getUnit(ids[cursor]);
				if (u && u->getID() == ids[cursor]) return u;
			}
			return NULL;
		}
	};

	// Only used inside one budget estimate. Loaded transports bypass it.
	struct PriceKey
	{
		int type, role, area, location, discount, size;
		bool operator<(const PriceKey& b) const
		{
			if (type != b.type) return type < b.type;
			if (role != b.role) return role < b.role;
			if (area != b.area) return area < b.area;
			if (location != b.location) return location < b.location;
			if (discount != b.discount) return discount < b.discount;
			return size < b.size;
		}
	};
	typedef std::map<PriceKey,int> Prices;
}
