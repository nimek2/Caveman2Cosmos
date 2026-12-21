#pragma once

#include <map>
#include <utility>

// Scratch state owned by the read-only contract dispatch phase.
class ContractPropertyValues
{
	typedef std::pair<std::pair<int, int>, int> Key;
	std::map<Key, int> m_values;
public:
	struct CityBase
	{
		int source;
		int decay;
	};

	void clear() { m_values.clear(); m_cityBases.clear(); }

	template<class Unit, class Property>
	int value(const Unit& unit, Property property)
	{
		const Key key(std::make_pair(unit.getOwner(), unit.getID()), property);
		std::map<Key, int>::const_iterator found = m_values.find(key);
		if (found != m_values.end()) return found->second;
		const int result = unit.AI_beneficialPropertyValueToCity(NULL, property, this);
		if (m_values.size() < 8192) m_values.insert(std::make_pair(key, result));
		return result;
	}

	template<class City, class Property>
	static CityBase computeCityBase(const City& city, Property property)
	{
		const CityBase result = { city.getTotalBuildingSourcedProperty(property)
			+ city.getTotalUnitSourcedProperty(property) + city.getPropertyNonBuildingSource(property),
			city.getPropertyDecay(property) };
		return result;
	}

	template<class City, class Property>
	CityBase cityBase(const City& city, Property property)
	{
		const Key key(std::make_pair(city.getOwner(), city.getID()), property);
		std::map<Key, CityBase>::const_iterator found = m_cityBases.find(key);
		if (found != m_cityBases.end()) return found->second;
		const CityBase result = computeCityBase(city, property);
		if (m_cityBases.size() < 1024) m_cityBases.insert(std::make_pair(key, result));
		return result;
	}

private:
	std::map<Key, CityBase> m_cityBases;
};
