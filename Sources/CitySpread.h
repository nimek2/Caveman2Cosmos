#pragma once

class CvCity;

namespace CitySpread
{
	void reset();
	const std::vector<ReligionTypes>& religionEffects();
	const std::vector<CorporationTypes>& corporationEffects();
	void techChanged(int team);
	void mintChanged();
	int techCount(TeamTypes team);
	TechTypes prerequisite(CorporationTypes corp);
	const std::vector<CorporationTypes>& rivals(CorporationTypes corp);

	// Derived inputs only. Competition, population and HQ ownership stay live.
	struct Resources
	{
		unsigned int version;
		int team, base;
		std::vector<int> values;
		Resources() : version(0), team(-1), base(0) {}
		int& entry(int ownerTeam, CorporationTypes corp);
	};

	struct Link
	{
		const CvCity* city;
		int distance;
		Link(const CvCity* source, int d) : city(source), distance(d) {}
	};
	typedef std::vector<Link> Links;

	// One target, one phase. Build only owners actually requested by the rules.
	class Network
	{
		const CvCity* target;
		struct Row
		{
			bool ready;
			Links sources;
			Row() : ready(false) {}
		};
		std::vector<Row> rows;
	public:
		explicit Network(const CvCity* dest) : target(dest) {}
		const Links& connected(PlayerTypes owner);
		int corporationMax(PlayerTypes owner, CorporationTypes corp, int spread, int divisor, bool trade, int best);
	};
}
