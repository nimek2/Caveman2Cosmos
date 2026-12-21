#pragma once
#include "CvStructs.h"
#include <map>
#include <utility>
#include <vector>

namespace WorldTurn
{
// UI copies only: no production, making counters, events or simulation writes.
class CityQueuePreview
{
  public:
	typedef std::vector<OrderData> Queue;

  private:
	typedef std::pair<int, int> Key;
	std::map<Key, Queue> cities;

  public:
	const Queue *find(int owner, int city) const
	{
		std::map<Key, Queue>::const_iterator i = cities.find(Key(owner, city));
		return i == cities.end() ? NULL : &i->second;
	}
	void capture(int owner, int city, const Queue &live)
	{
		cities.insert(std::make_pair(Key(owner, city), live));
	}
	void push(int owner, int city, const OrderData &order, bool replace, bool append)
	{
		Queue &queue = cities[Key(owner, city)];
		if (replace && !queue.empty())
			queue.erase(queue.begin());
		// Match CvCity::pushOrder: a process yields to newly queued production.
		if (append && !queue.empty() && queue.front().eOrderType != ORDER_MAINTAIN)
			queue.push_back(order);
		else
			queue.insert(queue.begin(), order);
	}
	void pop(int owner, int city, int index)
	{
		Queue &queue = cities[Key(owner, city)];
		if (index >= 0 && index < (int)queue.size())
			queue.erase(queue.begin() + index);
	}
	void clear()
	{
		cities.clear();
	}
};
} // namespace WorldTurn
