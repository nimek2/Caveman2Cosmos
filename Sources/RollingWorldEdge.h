#pragma once

namespace RollingWorldEdge
{
	inline int side(bool wraps, int origin, int resident, int world)
	{
		if (wraps || world <= resident) return 0;
		return origin == 0 ? -1 : origin + resident == world ? 1 : 0;
	}

	// The nearest periodic copy of this slot lies outside the physical world.
	inline bool isVoid(int distance, int camera, int resident, int edge)
	{
		return edge < 0 ? distance > camera + resident / 2
			: edge > 0 && distance < camera - resident / 2;
	}
}
