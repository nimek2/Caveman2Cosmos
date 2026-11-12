#pragma once

namespace GraphicsPagingWindow
{
	inline int mapCoordinate(int coordinate, int length, bool wraps)
	{
		if (wraps)
		{
			const int remainder = coordinate % length;
			return remainder < 0 ? remainder + length : remainder;
		}
		return coordinate >= 0 && coordinate < length ? coordinate : -1;
	}

	inline int axisDistance(int from, int to, int length, bool wraps)
	{
		const int distance = from > to ? from - to : to - from;
		return wraps && distance > length / 2 ? length - distance : distance;
	}

	inline bool withinDistance(int dx, int dy, long long radius)
	{
		return radius > 0 && static_cast<long long>(dx) * dx + static_cast<long long>(dy) * dy < radius * radius;
	}

	struct PlotBounds
	{
		int radiusX, radiusY;
		PlotBounds(int x = 0, int y = 0) : radiusX(x), radiusY(y) {}
		bool isValid() const { return radiusX > 0 && radiusY > 0; }
		int radius() const { return radiusX > radiusY ? radiusX : radiusY; }
		bool contains(int dx, int dy) const
		{
			return dx >= -radiusX && dx <= radiusX && dy >= -radiusY && dy <= radiusY;
		}
	};

	// A single bounded visit at a time, starting with the camera plot. There is
	// no list of map plots to allocate or sort when the camera moves.
	class PlotRing
	{
	public:
		PlotRing() : m_radius(0), m_index(0) {}

		void reset()
		{
			m_radius = 0;
			m_index = 0;
		}

		bool next(int maxRadius, int& dx, int& dy)
		{
			if (m_radius > maxRadius)
			{
				return false;
			}
			if (m_radius == 0)
			{
				dx = dy = 0;
				m_radius = 1;
				return true;
			}
			const int side = m_radius * 2;
			const int offset = m_index % side;
			switch (m_index / side)
			{
			case 0: dx = offset - m_radius; dy = -m_radius; break;
			case 1: dx = m_radius; dy = offset - m_radius; break;
			case 2: dx = m_radius - offset; dy = m_radius; break;
			default: dx = -m_radius; dy = m_radius - offset; break;
			}
			if (++m_index == side * 4)
			{
				++m_radius;
				m_index = 0;
			}
			return true;
		}

	private:
		int m_radius;
		int m_index;
	};

	inline bool underPressure(bool previous, unsigned long long workingSet, unsigned long long workingSetLimit,
		bool addressSpaceKnown, unsigned long long freeAddressSpace, unsigned long long largestFreeRegion)
	{
		const unsigned long long mib = 1024ULL * 1024;
		const unsigned long long workingSetRelief = workingSetLimit / 16 < 128 * mib
			? workingSetLimit / 16 : 128 * mib;
		if (workingSet > workingSetLimit - (previous ? workingSetRelief : 0))
		{
			return true;
		}
		return addressSpaceKnown
			&& (freeAddressSpace < (previous ? 768 : 512) * mib
				|| largestFreeRegion < (previous ? 512 : 384) * mib);
	}
}
