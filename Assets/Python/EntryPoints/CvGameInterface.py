## Sid Meier's Civilization 4
## Copyright Firaxis Games 2005
##
## #####   WARNING - MODIFYING THE FUNCTION NAMES OF THIS FILE IS PROHIBITED  #####
##
## The app specifically calls the functions as they are named.
## Use this file to pass args to another file that contains your modifications.

from CvPythonExtensions import *

import BugGameUtils

GameUtils = BugGameUtils.getDispatcher()

def canBuild(argsList):
	return GameUtils.canBuild(argsList)

def cannotMaintain(argsList):
	return GameUtils.cannotMaintain(argsList)

def calculateScore(argsList):
	return GameUtils.calculateScore(argsList)

_defaultScore = calculateScore

def useNativeRanking():
	"""Leave replaced rules, handlers and listeners on the Python path."""
	callback = GameUtils._callbacks.get("calculateScore")
	return int(bool(calculateScore is _defaultScore and callback
		and callback is getattr(GameUtils, "calculateScore", None)
		and callback.baseHandler == getattr(GameUtils._baseUtils, "calculateScore", None)
		and not callback.handlers and not callback.listeners
		and callback.default is None and not callback.log))

def doPillageGold(argsList):
	return GameUtils.doPillageGold(argsList)

def doCityCaptureGold(argsList):
	return GameUtils.doCityCaptureGold(argsList)

# Called by exe
def getWidgetHelp(argsList):
	return GameUtils.getWidgetHelp(argsList)

def smartPythonMask():
	"""Keep custom events live. The upper bits carry the current message font."""
	import sys
	import BugEventManager
	import DebugUtils
	manager = BugEventManager.g_eventManager
	if not manager or manager.bNetworkMP or DebugUtils.bDebugMode:
		return 0
	handlers = manager.EventHandlerMap
	mask = 0
	for key, bit in (("unitBuildImprovement", 1), ("combatLogCollateral", 2), ("combatLogFlanking", 4)):
		if not handlers.get(key):
			mask |= bit
	if handlers.get("cityDoTurn") == [manager.onCityDoTurn]:
		mask |= 8
	import BugUtil
	if not BugUtil.deferredCallQueue:
		stock = (manager.onGameUpdate, manager.onGenericUpdate, BugUtil.doDeferredCalls)
		deals = sys.modules.get("DealUtil")
		if deals and hasattr(deals, "onGameUpdate"):
			stock += (deals.onGameUpdate,)
		for handler in handlers.get("gameUpdate", ()):
			if handler not in stock:
				break
		else:
			mask |= 64
	import CvRandomEventInterface as events
	if getattr(events, "_stockTriggerTests", None):
		for key, original in events._stockTriggerTests.items():
			if getattr(events, key, None) is not original:
				break
		else:
			mask |= 32
	screens = sys.modules.get("CvScreensInterface")
	util = sys.modules.get("CvUtil")
	if (screens and util and getattr(screens, "_stockSend", None) is screens.sendMessage
		and getattr(util, "_stockSend", None) is util.sendMessage):
		for i in range(4):
			if util.SR.aFontList[5] == "<font=%d>" % i:
				mask |= 16 | ((i + 1) << 7)
				break
	return mask
