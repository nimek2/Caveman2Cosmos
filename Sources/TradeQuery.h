#pragma once
#include "DiplomacyReuse.h"

namespace DiplomacyReuse
{
	enum Kind { DENIAL, VALUE, OFFER };
	class Query
	{
		Key key;
		Entry* slot;
		unsigned epoch;
		unsigned long seed;

		bool append(const TradeData& d)
		{
			switch (d.m_eItemType)
			{
			case TRADE_TECHNOLOGIES: case TRADE_RESOURCES: case TRADE_GOLD:
			case TRADE_GOLD_PER_TURN: case TRADE_MAPS: case TRADE_OPEN_BORDERS:
			case TRADE_DEFENSIVE_PACT: case TRADE_EMBASSY: case TRADE_RITE_OF_PASSAGE:
			case TRADE_FREE_TRADE_ZONE: break;
			default: return false;
			}
			key.add(d.m_eItemType);
			key.add(d.m_iData);
			key.add(d.m_bOffering | (d.m_bHidden << 1));
			return true;
		}
		bool append(const CLinkList<TradeData>* list)
		{
			if (!list) { key.add(-1); return true; }
			key.add(list->getLength());
			for (CLLNode<TradeData>* n = list->head(); n; n = list->next(n))
				if (key.size > 20 || !append(n->m_data)) return false;
			return true;
		}
	public:
		Query() : slot(NULL) {}
		bool lookup(Kind kind, int from, int to, int change, bool annual,
			const CLinkList<TradeData>* first, const CLinkList<TradeData>* second,
			const TradeData* item, int& result)
		{
			Scope* scope = current();
			if (!scope || !scope->entries) return false;
			key.add(kind);
			key.add(from);
			key.add(to);
			key.add(change);
			key.add(annual);
			if (item ? !append(*item) : (!append(first) || !append(second))) return false;
			slot = &scope->entries[key.hash & 255];
			epoch = scope->epoch;
			if (slot->epoch == epoch && slot->key == key)
			{
				result = slot->result;
				return true;
			}
			seed = GC.getGame().getSorenRand().getSeed();
			return false;
		}
		template<class T> T save(T value)
		{
			if (slot && current() && current()->epoch == epoch && GC.getGame().getSorenRand().getSeed() == seed)
			{
				slot->epoch = epoch;
				slot->key.size = key.size;
				std::copy(key.data, key.data + key.size, slot->key.data);
				slot->result = value;
			}
			return value;
		}
	};
}
