// Exercise the actual generated bridge and player queue, as in PerformanceFinal's
// WorldTurnRegression. The EXE stub reads C varargs only on the original engine.
#include "WorldTurnText.h"
#include "WorldTurnPopup.h"
#define SAFE_DELETE(x) delete (x)
#include "player.inc"
#undef SAFE_DELETE
struct CvDLLButtonPopup { static bool launchAlarmPopup(CvPopup*, CvPopupInfo&); };
#include "alarm.inc"

CvWString CvDLLUtilityIFaceBase::getTextRaw(CvWString tag, ...)
{
	assert(this == &engine && GetCurrentThreadId() == 1 && !WorldTurn::active->released);
	if (tag == L"TXT_KEY_POPUP_ALARM_TITLE") return L"Alarm";
	if (tag == L"plain") return L"plain";
	if (tag == L"error") throw std::runtime_error("text failure");
	va_list args;
	va_start(args, tag);
	CvWString result = L"ok";
	if (tag == L"count")
	{
		int count = va_arg(args,int);
		for (int i = 0; i < count; ++i) assert(va_arg(args,int) == i);
	}
	else if (tag == L"TXT_KEY_FIXED_BORDER_TITLE")
		result = va_arg(args,const wchar_t*);
	else
	{
		assert(tag == L"typed" && va_arg(args,int) == 31);
		assert(strcmp(va_arg(args,const char*), "text") == 0);
		assert(va_arg(args,double) == 2.5 && va_arg(args,int) == 1);
		result = L"typed";
	}
	va_end(args);
	return result;
}

namespace WorldTurn
{
#include "defer.inc"
struct TextProxy : CvDLLUtilityIFaceBase
{
	CvDLLUtilityIFaceBase* backend = &engine;
#include "text.inc"
};
struct DialogProxy
{
	CvDLLInterfaceIFaceBase* backend = &ui;
#include "dialogs.inc"
};

static void textCalls(CvDLLUtilityIFaceBase* text)
{
	// The proxy's raw variadic slot throws. Calling through a base pointer
	// must reach the typed wrappers instead, even on the main thread.
	assert(text->getText(L"plain") == L"plain");
	assert(text->getText(L"typed", 31, "text", 2.5f, true) == L"typed");
	assert(text->getText(L"TXT_KEY_FIXED_BORDER_TITLE", CvWString(L"Tibet").c_str()) == L"Tibet");
#include "arities.inc"
	bool caught = false;
	try { text->getText(L"error"); }
	catch (const std::exception& e) { caught = strcmp(e.what(), "text failure") == 0; }
	assert(caught && text->getText(L"plain") == L"plain");
}

static void queueDialogs(void* context)
{
	assert(onWorker() && holdPopups());
	TextProxy text;
	textCalls(&text);
	const int before = engine.reads;
	for (int i = 0; i < 9; ++i) assert(text.getObjectText(L"alpha", 0, true) == L"alpha0");
	text.getObjectText(L"alpha", 1, true);
	text.getObjectText(L"alpha", 0, false);
	text.getObjectText(L"alpha", 0, false);
	assert(engine.reads == before + 4);
	text.setCurrentLanguage(1);
	assert(text.getObjectText(L"alpha", 0, true) == L"alpha1");
	text.addText("key", L"value", L"", L"");
	assert(text.getObjectText(L"alpha", 0, true) == L"alpha2");

	DialogProxy dialogs;
	CvPopup* popup = static_cast<CvPopup*>(context);
	dialogs.popupSetHeaderString(popup, text.getText(L"TXT_KEY_FIXED_BORDER_TITLE", L"Tibet").c_str(), 0);
	players[0].addPopup(new CvPopupInfo(text.getText(L"plain")), true);
	dialogs.addPopup(new CvPopupInfo(text.getText(L"typed", 31, "text", 2.5f, true)), 0, true, false);
	dialogs.popupLaunch(popup, true, 3, 9);
	assert(players[0].getPopups().empty() && ui.shown.empty() && active->popups.size() == 3);
}

static void testPopupText()
{
	TextProxy text;
	textCalls(&text);
	CvPopup popup;
	assert(begin(queueDialogs, &popup) && pump());
	assert(players[0].getPopups().size() == 1 && players[0].getPopups().front()->body == L"plain");
	poll();
	assert(ui.shown.empty() && popupLive == 2);
	// The engine builds a player dialog while gDLL still points at the facade.
	CvPopup alarm;
	gDLL = &text;
	assert(CvDLLButtonPopup::launchAlarmPopup(&alarm, *players[0].m_listPopups.front()));
	gDLL = &engine;
	assert(alarm.header == L"Alarm" && alarm.body == L"plain");
	delete players[0].m_listPopups.front();
	players[0].m_listPopups.clear();
	poll();
	assert(ui.shown == std::vector<CvWString>({L"Alarm"}));
	ui.visible = false;
	poll();
	poll();
	assert(ui.shown == std::vector<CvWString>({L"Alarm", L"typed"}) && !popupLive);
	ui.visible = false;
	poll();
	assert(ui.shown == std::vector<CvWString>({L"Alarm", L"typed", L"Tibet"}));
	ui.visible = false;
	poll();
	assert(!active->popupAwaiting && active->popups.empty());
	// Native callers transfer ownership even if growing the queue fails.
	active->serialRunning = failPopup = true;
	for (int i = 0; i < 2; ++i)
	{
		try
		{
			if (i) DialogProxy().addPopup(new CvPopupInfo(L"engine"), 0, true, false);
			else players[0].addPopup(new CvPopupInfo(L"player"), false);
			assert(false);
		}
		catch (const std::bad_alloc&) { assert(popupLive == 0 && active->popups.empty()); }
	}
	active->serialRunning = failPopup = false;
	puts("PASS getText 0..16, C varargs, main/worker, language changes, alarm, player/EXE popup FIFO");
}
}
