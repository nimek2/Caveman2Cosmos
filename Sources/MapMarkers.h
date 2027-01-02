#pragma once

class CvPlot;

// C2CMapMarkers1. Strings belong to the caller for the duration of the call.
// No STL or game objects cross the two DLLs.
namespace MapMarkers
{
	enum Command { Reset, Begin, City, Signs, Sign, Frame, Pick, Prepare, Indicators };
	void indicators(bool resources);
	enum Flags { Capital = 1, Production = 2, Landmark = 4 };
	struct Bar { float fraction[3]; unsigned color[3]; };
	struct Item
	{
		int x, y;
		float height;
		unsigned flags, dot, ink;
		const wchar_t *title, *size, *production, *icons;
		const char* button;
		Bar food, work;
	};
	typedef int (__cdecl *Bridge)(Command, const Item*, int, int);
	// C2CMapYields1 copies the three amounts. With no amounts a positive
	// scale updates an existing stack, zero removes it.
	typedef bool (__cdecl *YieldBridge)(int, int, const int*, float, float);
	bool yields(const CvPlot& plot, const int* amounts, float scale, float alpha);
	void dirty(int x, int y);
	bool enabled();
	bool click(int x, int y, bool open);
}
