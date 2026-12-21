#pragma once
#include <vector>
#include <algorithm>

// Lifetime is one AI_doDiplo on the simulation owner. Never keep CvDeal pointers.
namespace DiplomacyReuse
{
	struct Scope;
	inline Scope*& current() { static Scope* active = NULL; return active; }

	struct Key
	{
		int data[24], size;
		unsigned hash;
		Key() : size(0), hash(2166136261u) {}
		void add(int value)
		{
			data[size++] = value;
			hash = (hash ^ (unsigned)value) * 16777619u;
		}
		bool operator==(const Key& rhs) const
		{
			return size == rhs.size && std::equal(data, data + size, rhs.data);
		}
	};

	struct Entry
	{
		Key key;
		unsigned epoch;
		int result;
		Entry() : epoch(0) {}
	};

	struct Scope
	{
		Scope* previous;
		std::vector<std::vector<int> > deals;
		bool ready;
		Entry* entries;
		unsigned epoch;

		Scope(int players, bool trade) : previous(current()), deals(players), ready(false),
			entries(trade ? new Entry[256] : NULL), epoch(1)
		{
			current() = this;
		}
		void reset()
		{
			ready = false;
			++epoch;
		}
		~Scope()
		{
			delete[] entries;
			current() = previous;
			if (previous) previous->reset();
		}

		template<class Iterator>
		void index(int owner, Iterator first, Iterator last)
		{
			for (size_t i = 0; i < deals.size(); ++i) deals[i].clear();
			for (; first != last; ++first)
			{
				const int a = first->getFirstPlayer(), b = first->getSecondPlayer();
				const int partner = a == owner ? b : b == owner ? a : -1;
				if ((unsigned)partner < deals.size()) deals[partner].push_back(first->getID());
			}
			ready = true;
		}
	private:
		Scope(const Scope&);
		Scope& operator=(const Scope&);
	};

	// Do not reuse partial results inside a deal, tech change or DLL callback.
	struct Mutation
	{
		Scope* saved;
		Mutation() : saved(current())
		{
			if (saved) { saved->reset(); current() = NULL; }
		}
		~Mutation() { current() = saved; }
	};
}
