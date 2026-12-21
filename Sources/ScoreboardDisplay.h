#pragma once
#include <string>

namespace ScoreboardDisplay
{
	// A single last plain tooltip, owned by the UI. Never serialized or read by AI.
	struct Contact
	{
		int player, viewer, slice;
		std::wstring text;

		Contact() { clear(); }
		void clear() { player = viewer = slice = -1; text.clear(); }
		bool matches(int p, int v, int s) const
		{
			return player == p && viewer == v && slice == s;
		}
		void save(int p, int v, int s, const wchar_t* value)
		{
			player = p;
			viewer = v;
			slice = s;
			text = value;
		}
	};

	inline Contact& contact()
	{
		static Contact last;
		return last;
	}
}
