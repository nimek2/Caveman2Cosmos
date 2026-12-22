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
