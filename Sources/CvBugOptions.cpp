/**********************************************************************

File:		CvBugOptions.cpp
Author:		EmperorFool
Created:	2009-01-21

		Copyright (c) 2009 The BUG Mod. All rights reserved.

**********************************************************************/

#include "CvGameCoreDLL.h"
#include "SmartPython.h"
#include "CvBugOptions.h"
#include "CvGlobals.h"
#include "CvPython.h"

bool g_bIsBug = false;

namespace SmartPython
{
	// Only simple, global BUG settings. No aliases, per-player values or dynamic keys.
	struct Setting { const char* id; bool boolean; int fallback; int value; bool valid; };
	static Setting settings[] = {
		{ "MainInterface__CycleDelayMove", false, 2, 0, false },
		{ "MainInterface__CycleDelayMin", false, 0, 0, false },
		{ "CityScreen__ProductionOverflowLimit", false, 2, 0, false },
		{ "Actions__SentryHealing", true, 1, 0, false },
		{ "Actions__SentryHealingOnlyNeutral", true, 1, 0, false },
		{ "Actions__PreChopForests", true, 1, 0, false },
		{ "Actions__PreChopImprovements", true, 1, 0, false },
		{ "MiscHover__UpdateUnitNameOnUpgrade", true, 1, 0, false },
		{ "MainInterface__MinimizeAITurnSlices", true, 0, 0, false }
	};
	void clearOptions()
	{
		for (size_t i=0; i<sizeof(settings)/sizeof(settings[0]); ++i) settings[i].valid = false;
	}
	int option(const char* id, int fallback, bool boolean)
	{
		Setting* entry = NULL;
		for (size_t i=0; i<sizeof(settings)/sizeof(settings[0]); ++i)
		{
			Setting& s = settings[i];
			if (s.boolean == boolean && s.fallback == fallback && !strcmp(s.id, id))
			{
				if (s.valid) return s.value;
				entry = &s;
				break;
			}
		}
		bool ok = false;
		const int value = boolean
			? int(Cy::call<bool>(PYBugOptionsModule, "getOptionBOOL", Cy::Args(id, fallback != 0), &ok))
			: Cy::call<int>(PYBugOptionsModule, "getOptionINT", Cy::Args(id, fallback), &ok);
		if (entry && ok) { entry->value = value; entry->valid = true; }
		return ok ? value : fallback;
	}
}

void setIsBug()
{
	logging::logMsg("bull.log", "isBug: true");
	g_bIsBug = true;
}


bool getBugOptionBOOL(const char* id, bool bDefault, const char* xmlKey)
{
	PROFILE_FUNC();

	if (g_bIsBug)
	{
		if (SmartPython::enabled) return SmartPython::option(id, bDefault, true) != 0;
		return Cy::call<bool>(PYBugOptionsModule, "getOptionBOOL", Cy::Args(id, bDefault));
	}
	if (!xmlKey)
	{
		CvString tmp;
		tmp.append(OPTION_XML_PREFIX);
		tmp.append(id);
		xmlKey = tmp.c_str();
	}
	//logMsg("debug - getBugOptionBOOL %s", xmlKey);
	return GC.getDefineBOOL(xmlKey, bDefault);
}

int getBugOptionINT(const char* id, int iDefault, const char* xmlKey)
{
	PROFILE_FUNC();

	if (g_bIsBug)
	{
		if (SmartPython::enabled) return SmartPython::option(id, iDefault, false);
		return Cy::call<int>(PYBugOptionsModule, "getOptionINT", Cy::Args(id, iDefault));
	}
	if (!xmlKey)
	{
		CvString tmp;
		tmp.append(OPTION_XML_PREFIX);
		tmp.append(id);
		xmlKey = tmp.c_str();
	}
	//logMsg("debug - getBugOptionINT %s", xmlKey);
	return GC.getDefineINT(xmlKey, iDefault);
}
