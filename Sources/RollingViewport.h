#pragma once

// Maps distance from the first resident column to a fixed engine slot.
class RollingViewport
{
public:
	enum { Size = 30, Margin = 10, Step = 10, MaxColumnsPerUpdate = 3 };

	RollingViewport() : m_firstSlot(0) {}
	void reset() { m_firstSlot = 0; }
	int slot(int distance) const { return wrap(m_firstSlot + distance, Size); }
	int distance(int slot) const { return wrap(slot - m_firstSlot, Size); }
	void shift(int delta) { m_firstSlot = slot(delta); }

	static int shiftForCamera(int distance)
	{
		if (distance < 0 || distance >= Size)
		{
			return 0;
		}
		if (distance < Margin)
		{
			return -Step;
		}
		return distance >= Size - Margin ? Step : 0;
	}

	static int nextBatch(int remaining, int columnsPerUpdate)
	{
		if (remaining < -columnsPerUpdate) return -columnsPerUpdate;
		return remaining > columnsPerUpdate ? columnsPerUpdate : remaining;
	}

	// Positive values mean the projected screen still fits before that edge.
	static int screenClearance(int shift, int cameraDistance, int screenLow, int screenHigh)
	{
		return shift > 0 ? Size - 1 - cameraDistance - screenHigh : cameraDistance + screenLow;
	}

	static int shiftOnClippedAxis(int camera, int origin, int worldSize)
	{
		const int target = origin + shiftForCamera(camera - origin);
		const int lastOrigin = worldSize - Size;
		if (target < 0) return -origin;
		return target > lastOrigin ? lastOrigin - origin : target - origin;
	}

	static int wrap(int coordinate, int width)
	{
		const int remainder = coordinate % width;
		return remainder < 0 ? remainder + width : remainder;
	}

private:
	int m_firstSlot;
};
