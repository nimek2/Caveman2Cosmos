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
		for handler in manager.EventHandlerMap.get("gameUpdate", ()):
			if handler not in stock:
				break
		else:
			mask |= 8
	return mask
