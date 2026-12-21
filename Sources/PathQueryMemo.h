#pragma once
#include <cstddef>
#include <cstring>
// Simulation-owner read-only search lifetime. No entries survive a query. Retain
// storage and advance epochs to avoid clearing/allocating it on every A* call.
namespace PathQueryMemo
{
enum Kind
{
	Defense,
	StackRatio,
	Validity,
	DangerValidity,
	Kinds
};
enum
{
	Slots = 512
};
struct Entry
{
	const void *plot;
	unsigned flags, epoch;
	int value;
};
struct Bank
{
	Entry rows[Kinds][Slots];
	unsigned epoch;
	Bank() : epoch(0)
	{
		std::memset(rows, 0, sizeof(rows));
	}
	void begin()
	{
		if (++epoch == 0)
		{
			std::memset(rows, 0, sizeof(rows));
			epoch = 1;
		}
	}
};
// Two levels suffice for the common case. Deeper recursion goes uncached.
inline Bank *acquire(unsigned depth)
{
	static Bank banks[2];
	if (depth >= 2)
		return NULL;
	banks[depth].begin();
	return &banks[depth];
}
struct Scope;
inline Scope *&current()
{
	static Scope *s = NULL;
	return s;
}
struct Scope
{
	const void *group;
	Scope *previous;
	Bank *bank;
	unsigned depth;
	Scope(const void *g, bool enabled) : group(g), previous(current()), bank(NULL)
	{
		depth = previous ? previous->depth + 1 : 0;
		if (g && enabled)
			bank = acquire(depth);
		current() = this;
	}
	~Scope()
	{
		current() = previous;
	}

  private:
	Scope(const Scope &);
	Scope &operator=(const Scope &);
};

inline Entry *slot(Kind kind, const void *group, const void *plot, unsigned flags)
{
	Scope *s = current();
	if (!s || !s->bank || s->group != group)
		return NULL;
	const size_t id = reinterpret_cast<size_t>(plot);
	return &s->bank->rows[kind][((id >> 4) ^ (id >> 13) ^ flags * 16777619u) & (Slots - 1)];
}
inline bool lookup(Kind kind, const void *group, const void *plot, unsigned flags, int &value)
{
	Entry *e = slot(kind, group, plot, flags);
	if (!e || e->epoch != current()->bank->epoch || e->plot != plot || e->flags != flags)
		return false;
	value = e->value;
	return true;
}
inline void remember(Kind kind, const void *group, const void *plot, unsigned flags, int value)
{
	Entry *e = slot(kind, group, plot, flags);
	if (!e)
		return;
	e->plot = plot;
	e->flags = flags;
	e->value = value;
	e->epoch = current()->bank->epoch;
}
template <class Group, class Plot> int defense(const Group *group, const Plot *plot)
{
	int value;
	if (lookup(Defense, group, plot, 0, value))
		return value;
	value = group->defensiveModifierAtPlot(plot);
	remember(Defense, group, plot, 0, value);
	return value;
}
template <class Group, class Plot, class Flags> int stack(const Group *group, const Plot *plot, Flags flags)
{
	int value;
	if (lookup(StackRatio, group, plot, (unsigned)flags, value))
		return value;
	value = group->AI_compareStacks(plot, flags);
	remember(StackRatio, group, plot, (unsigned)flags, value);
	return value;
}
} // namespace PathQueryMemo
