## Sid Meier's Civilization 4
## Copyright Firaxis Games 2006
##
## CvEventManager
## This class is passed an argsList from CvAppInterface.onEvent
## The argsList can contain anything from mouse location to key info
## The EVENTLIST that are being notified can be found

from CvPythonExtensions import *
import NaturalWonders
import BugData

GC = CyGlobalContext()
g_NaturalWonders = NaturalWonders.NaturalWonders()

def getPlotsToForget():
    kData = BugData.getTable("PrimitiveMaps")
    if "plotsToForget" not in kData:
        kData["plotsToForget"] = []
    return kData

def onPlotRevealed(argsList):
    pPlot = argsList[0]
    iTeam = argsList[1]
    ## Wrap in try/except so any bug inside checkReveal ends up in PythonErr.log
    ## with a real traceback instead of the generic "Error in plotRevealed event
    ## handler" message that tells us nothing. Also prevents error spam on-screen.
    try:
        g_NaturalWonders.checkReveal(pPlot, iTeam)

        ## Before Sedentary Lifestyle, remember newly revealed plots until
        ## they leave the team's current visibility. The turn handler then
        ## removes their map memory while they are under fog.
        if (GC.getGame().isOption(GameOptionTypes.GAMEOPTION_MAP_PRIMITIVE_MAPS)
        and pPlot and iTeam >= 0 and iTeam < GC.getMAX_TEAMS()):
            iSedentaryLifestyle = GC.getInfoTypeForString("TECH_SEDENTARY_LIFESTYLE")
            if iSedentaryLifestyle > -1 and not GC.getTeam(iTeam).isHasTech(iSedentaryLifestyle):
                bKeepRevealed = pPlot.isCity()
                iFeature = pPlot.getFeatureType()
                if not bKeepRevealed and iFeature > -1:
                    FeatureInfo = GC.getFeatureInfo(iFeature)
                    ## FEATURE_PLATY_ is the prefix used for natural wonders.
                    bKeepRevealed = FeatureInfo.getType().find("FEATURE_PLATY_") > -1

                if not bKeepRevealed:
                    kPlot = (pPlot.getX(), pPlot.getY(), iTeam)
                    kData = getPlotsToForget()
                    aPlotsToForget = kData["plotsToForget"]
                    if kPlot not in aPlotsToForget:
                        aPlotsToForget.append(kPlot)
                        kData["plotsToForget"] = aPlotsToForget
    except Exception, e:
        import traceback
        print "NaturalWonders.checkReveal failed:", str(e)
        traceback.print_exc()

def onBeginPlayerTurn(argsList):
    iGameTurn, iPlayer = argsList
    if not GC.getGame().isOption(GameOptionTypes.GAMEOPTION_MAP_PRIMITIVE_MAPS):
        kData = getPlotsToForget()
        kData["plotsToForget"] = []
        return

    iTeam = GC.getPlayer(iPlayer).getTeam()
    iSedentaryLifestyle = GC.getInfoTypeForString("TECH_SEDENTARY_LIFESTYLE")
    if iSedentaryLifestyle < 0:
        return

    CyTeam = GC.getTeam(iTeam)
    remaining = []
    kData = getPlotsToForget()
    for iX, iY, iPlotTeam in kData["plotsToForget"]:
        if iPlotTeam != iTeam:
            remaining.append((iX, iY, iPlotTeam))
            continue
        if CyTeam.isHasTech(iSedentaryLifestyle):
            continue

        pPlot = GC.getMap().plot(iX, iY)
        if pPlot and pPlot.isVisible(iTeam, False):
            remaining.append((iX, iY, iPlotTeam))
        elif pPlot and pPlot.isRevealed(iTeam, False):
            pPlot.setRevealed(iTeam, False, False, -1)

    kData["plotsToForget"] = remaining

'''
def onCityBuilt(argsList):
    city = argsList[0]

    NaturalWonders.NaturalWonders().placeWonderBuilding(city)

def onCityRazed(argsList):
    city, iPlayer = argsList
    iOwner = city.findHighestCulture()

    NaturalWonders.NaturalWonders().findNewCity(city)
'''
