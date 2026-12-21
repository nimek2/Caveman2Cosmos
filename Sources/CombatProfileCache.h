#pragma once
#include <vector>

namespace CombatProfileCache
{
	enum { MaxProfiles = 4096, Slots = 4 };
	typedef unsigned long long Version;

	// Share the ordered class list and bitmap across identical opponents.
	// A hash only picks a slot. Replacing a different list changes its version
	// so both membership queries and previously computed totals miss safely.
	struct Classes
	{
		std::vector<int> types;
		std::vector<unsigned> bits;
		Version version;
		unsigned slot;

		Classes() : version(0), slot(0) {}
		bool has(int type) const
		{
			return type >= 0 && unsigned(type / 32) < bits.size()
				&& (bits[type / 32] & (1U << (type % 32))) != 0;
		}
	};

	inline const Classes* intern(Classes& key)
	{
		static Classes profiles[MaxProfiles];
		static Version serial = 0;
		unsigned hash = 2166136261U;
		for (size_t i = 0; i < key.types.size(); ++i)
			hash = (hash ^ unsigned(key.types[i])) * 16777619U;
		Classes& entry = profiles[hash % MaxProfiles];
		if (entry.version && entry.types == key.types) return &entry;
		if (!key.types.empty())
		{
			key.bits.assign(key.types.back() / 32 + 1, 0U);
			for (size_t i = 0; i < key.types.size(); ++i)
			{
				const int type = key.types[i];
				key.bits[type / 32] |= 1U << (type % 32);
			}
		}
		entry.types.swap(key.types);
		entry.bits.swap(key.bits);
		entry.slot = (hash / MaxProfiles) % Slots;
		entry.version = ++serial;
		return &entry;
	}

	struct Entry
	{
		Version version;
		int total, extra;
		Entry() : version(0), total(0), extra(0) {}
	};

	struct Unit
	{
		const Classes* classes;
		Version version;
		Entry rows[Slots];

		Unit() : classes(NULL), version(0) {}
		bool ready() const { return classes && classes->version == version; }
		void invalidateModifiers()
		{
			for (int i = 0; i < Slots; ++i) rows[i].version = 0;
		}
	};
}
