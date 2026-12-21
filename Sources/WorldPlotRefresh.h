#pragma once

// One worker burst. No engine handles or pointers to live plots cross a barrier.
// The main thread drains before a preview, an observing call or publication.
namespace WorldPlotRefresh
{
	enum Layer { MINIMAP, FOG, TERRAIN, ROUTE, RIVER, FEATURE, SYMBOLS, FLAG };
	struct Write
	{
		Layer layer;
		int x, y, mode, value;
		float alpha;
	};
	struct Queue
	{
		enum { LIMIT = 64 };
		Write items[LIMIT];
		int count;
		bool enabled;
		Queue() : count(0), enabled(false) {}

		// Retain ordering across different layers (a terrain rebuild can
		// reset fog). Repeated writes to one layer keep its final value.
		bool add(const Write& w)
		{
			if (!enabled) return false;
			for (int i = count - 1; i >= 0 && items[i].layer == w.layer; --i)
			{
				Write& old = items[i];
				if (old.x != w.x || old.y != w.y || old.mode != w.mode) continue;
				if (w.layer == TERRAIN || w.layer == RIVER || w.layer == ROUTE)
					old.value |= w.value;
				else old = w;
				return true;
			}
			if (count == LIMIT) return false;
			items[count++] = w;
			return true;
		}
	};

	// An RPC may copy a symbol pointer into its arguments before dispatch.
	// Flush pending replacements before the caller reads that pointer.
	void beforeSymbolRead();
	bool symbol(Layer layer, int x, int y, bool adjacent = false);
}
