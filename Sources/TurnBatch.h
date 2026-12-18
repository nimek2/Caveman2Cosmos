#pragma once
// Single-threaded simulation helpers. No engine types, pointers into a map,
// or assumptions about the number of player slots.
#include <algorithm>
#include <vector>
#include <utility>

namespace TurnBatch
{
	// Only the first write to a bonus matters. Keep original index order
	// because applying a bonus can synchronously affect other bonuses.
	class BonusJournal
	{
	public:
		typedef std::pair<int, int> Entry;
		typedef std::vector<Entry> Changes;

		void record(int id, int oldValue)
		{
			if (changed.empty() || id > changed.back().first)
			{
				changed.push_back(Entry(id, oldValue));
				return;
			}
			Changes::iterator it = std::lower_bound(changed.begin(), changed.end(), Entry(id, 0), ById());
			if (it->first != id) changed.insert(it, Entry(id, oldValue));
		}

		// Once updates become dense, reconstruct the original snapshot once
		// instead of doing hundreds of sorted insertions. Call before writing.
		void remember(int id, const int* current, int count, int*& original)
		{
			record(id, current[id]);
			if (changed.size() < 16) return;
			original = new int[count];
			std::copy(current, current + count, original);
			for (std::size_t i = 0; i < changed.size(); ++i)
				original[changed[i].first] = changed[i].second;
			changed.clear();
		}

		void clear() { changed.clear(); }
		void take(Changes& out) { changed.swap(out); }
		void recycle(Changes& out)
		{
			if (changed.empty() && changed.capacity() < out.capacity())
			{
				out.clear();
				changed.swap(out);
			}
		}

	private:
		struct ById
		{
			bool operator()(const Entry& a, const Entry& b) const { return a.first < b.first; }
		};
		Changes changed;
	};

	// Keep the same order as a full map scan. Detach before invoking callbacks.
	class PlotQueue
	{
	public:
		void add(int index) { indices.push_back(index); }
		void take(std::vector<int>& out)
		{
			indices.swap(out);
			std::sort(out.begin(), out.end());
			out.erase(std::unique(out.begin(), out.end()), out.end());
		}
		void clear() { indices.clear(); }
	private:
		std::vector<int> indices;
	};

	// Opt-in at process start, restricted to conventional sequential SP.
	bool enabled();
}

namespace TurnBatch
{
	enum Phase { IDLE, ECONOMY, POLICY, DIPLOMACY, FINALIZE };

	// A turn starts with a single batch, then the engine activates each
	// player for its actual movement. Persist outstanding activations only.
	template<int Slots>
	struct Round
	{
		int ready[Slots];
		Phase phase;
		bool armed;

		Round() { reset(); }

		void reset()
		{
			std::fill(ready, ready + Slots, 0);
			phase = IDLE;
			armed = false;
		}

		bool consume(int id)
		{
			if (ready[id] != 1) return false;
			ready[id] = 0;
			return true;
		}

		template<class World>
		void run(World& world)
		{
			if (!armed || phase != IDLE) return;
			armed = false;
			for (int i = 0; i < Slots; ++i) ready[i] = world.eligible(i) ? 1 : 0;
			for (int step = ECONOMY; step <= FINALIZE; ++step)
			{
				phase = static_cast<Phase>(step);
				for (int i = 0; i < Slots; ++i)
				{
					if (!ready[i]) continue;
					if (!world.alive(i)) { ready[i] = 0; continue; }
					world.apply(phase, i);
				}
				world.finish(phase);
			}
			phase = IDLE;
		}
	};

	inline bool due(int turn, int player, int period)
	{
		return (turn % period) == (player % period);
	}

	Phase phase();
	bool pending();
	void activate(int id);
	bool consume(int id);
	void forget(int id);
	void startClock(int turn);
	void stopClock(int turn);
	void noteDealScan();
	void noteTradeRebuild();
	bool queueNetworkRoutes(int id);
	void refreshRoutesNow(int id);
	void reconcileRoutes();
	void settleDeals();
}
