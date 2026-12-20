// Included by Win32.cpp. Use the Python load-time candidate snapshots. Changing
// land or peaks mid-game must not silently change the order or number of rolls.
#include <boost/python/extract.hpp>
#include "CvGameAI.h"
#include "CvGlobals.h"
#include "CvMap.h"
#include "CvPlot.h"
#include "CvRandom.h"
#include "CyPlot.h"
#include "WorldCycles.h"

namespace WorldCycles
{
	using boost::python::object;
	using boost::python::extract;

	static int field(object owner, const char* key) { return extract<int>(owner.attr(key)); }
	static CvPlot& unwrap(object plot) { return *extract<CyPlot&>(plot)().getPlot(); }

	// Compare the actual EXE shuffle and the C++ algorithm once per loaded
	// list, including the final RNG state. A mismatch keeps the original order.
	static void order(object owner, std::vector<int>& ids)
	{
		const int size = (int)ids.size();
		CvRandom& live = GC.getGame().getMapRand();
		const int mode = field(owner, "_nativeOrder");
		if (mode == 1)
		{
			shuffleArray(&ids[0], size, live);
			return;
		}
		CvRandom copy;
		copy.init(live.getSeed());
		SmartPython::Timer timer("World", "referenceShuffle");
		object reference = owner.attr("_shuffle")();
		if (!mode) shuffleArray(&ids[0], size, copy);
		bool match = !mode && copy.getSeed() == live.getSeed();
		for (int i=0; i<size; ++i)
		{
			const int value = extract<int>(reference[i]);
			if (value != ids[i]) match = false;
			ids[i] = value;
		}
		owner.attr("_nativeOrder") = match ? 1 : -1;
	}

	static bool woodland(object owner)
	{
		if (!SmartPython::enabled) return false;
		const int n = field(owner, "iMaxIndex");
		const int era = GC.getGame().getCurrentEra();
		if (n < 1 || n > 65535 || era < 0) return false;
		object plots = owner.attr("plots");
		const int speed = field(owner, "iFactorGS");
		const Woods w = {
			(TerrainTypes)field(owner,"TERRAIN_TAIGA"), (TerrainTypes)field(owner,"TERRAIN_MUDDY"),
			(TerrainTypes)field(owner,"TERRAIN_LUSH"), (FeatureTypes)field(owner,"FEATURE_FOREST_BURNT"),
			(FeatureTypes)field(owner,"FEATURE_FOREST_YOUNG"), (FeatureTypes)field(owner,"FEATURE_FOREST"),
			(FeatureTypes)field(owner,"FEATURE_FOREST_ANCIENT"), (FeatureTypes)field(owner,"FEATURE_JUNGLE"),
			(FeatureTypes)field(owner,"FEATURE_BAMBOO")
		};
		std::vector<int> ids(n);
		order(owner, ids);
		const int count = n / (3*(era+1));
		int cursor = n;
		for (int i=0; i<count; ++i)
		{
			if (GC.getGame().getSorenRandNum(speed, "New") >= 25) continue;
			object tile = plots[ids[--cursor]];
			if (w.visit(unwrap(tile)))
			{
				SmartPython::Timer timer("World", "forestFire");
				owner.attr("_fire")(tile);
			}
		}
		return true;
	}

	static void effect(object owner, object tile, Action action)
	{
		SmartPython::Timer timer("World", "volcanoEffect");
		owner.attr("_effect")(tile, (int)action);
	}

	static bool volcano(object owner, object rules)
	{
		if (!SmartPython::enabled) return false;
		const int n = field(owner, "iMaxIndex");
		if (n < 1 || n > 65535 || n != GC.getMap().numPlots()) return false;
		const Volcanoes v = {
			field(owner,"FEATURE_VOLCANO_ACTIVE"), field(owner,"FEATURE_VOLCANO_DORMANT"),
			int(extract<int>(rules[0])) * field(owner,"iFactorGS") / 100,
			extract<int>(rules[1]), extract<int>(rules[2]), extract<int>(rules[3]),
			extract<int>(rules[4]), extract<int>(rules[5])
		};
		const int divisor = extract<int>(rules[6]);
		const int count = std::max(1, n/divisor);
		object live = owner.attr("volcanoes");
		const int size = PyList_Size(live.ptr());
		boost::python::handle<> copy(PyList_GetSlice(live.ptr(), 0, size));
		object snapshot(copy);
		for (int i=0; i<size; ++i)
		{
			object tile = snapshot[i];
			const Action action = v.action(unwrap(tile).getFeatureType());
			if (action != NONE) effect(owner, tile, action);
		}
		std::vector<int> ids(n);
		order(owner, ids);
		object blocked = owner.attr("blockedFeatures");
		const int obsidian = field(owner,"BONUS_OBSIDIAN"), sulphur = field(owner,"BONUS_SULPHUR");
		for (int i=0; i<count; ++i)
		{
			CvPlot& p = *GC.getMap().plotByIndex(ids[i]);
			if (p.isCity()) continue;
			const int bonus = p.getBonusType(NO_TEAM);
			if (bonus != NO_BONUS && bonus != obsidian && bonus != sulphur) continue;
			if (PySequence_Contains(blocked.ptr(), object((int)p.getFeatureType()).ptr())) continue;
			if (v.roll(v.form)) effect(owner, owner.attr("candidatePlots")[ids[i]], FORM);
		}
		return true;
	}
}
