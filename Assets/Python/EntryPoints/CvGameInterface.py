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

def doPillageGold(argsList):
	return GameUtils.doPillageGold(argsList)

def doCityCaptureGold(argsList):
	return GameUtils.doCityCaptureGold(argsList)

# Called by exe
def getWidgetHelp(argsList):
	return GameUtils.getWidgetHelp(argsList)

def performancePlayerMask():
	import BugOptions
	import PerformanceOptions
	import BugUtil
	try:
		return PerformanceOptions.playerMask(BugOptions.getOptions())
	except BugUtil.ConfigError:
		# Fall back to the individual BUG getters during initialization.
		return -1

def turnRuleMask():
	"""Opt in only for unmodified BUG defaults. Bits match TurnRules.h."""
	import BugEventManager
	import BugUtil
	mask = 0
	for name, bit in (("canBuild", 1), ("cannotMaintain", 2), ("calculateScore", 4)):
		callback = GameUtils._callbacks.get(name)
		if (callback and callback is getattr(GameUtils, name, None)
			and callback.baseHandler == getattr(GameUtils._baseUtils, name, None)
			and not callback.handlers and not callback.listeners
			and callback.default is None and not callback.log):
			mask |= bit
	manager = BugEventManager.g_eventManager
	if manager and not manager.bNetworkMP and not BugUtil.deferredCallQueue:
		stock = (manager.onGameUpdate, manager.onGenericUpdate, BugUtil.doDeferredCalls)
		# CvGame checks the deal count before coalescing two updates.
		import sys
		deals = sys.modules.get("DealUtil")
		if deals and hasattr(deals, "onGameUpdate") and hasattr(globals().get("Win32"), "invalidateSmartPython"):
			stock += (deals.onGameUpdate,)
		for handler in manager.EventHandlerMap.get("gameUpdate", ()):
			if handler not in stock:
				break
		else:
			mask |= 8
	return mask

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
				mask |= 16 | ((i + 1) << 6)
				break
	return mask
