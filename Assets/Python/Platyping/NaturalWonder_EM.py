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
g_TechIDCache = {}

def hasTeamTech(iTeam, sTechType):
    if sTechType not in g_TechIDCache:
        g_TechIDCache[sTechType] = GC.getInfoTypeForString(sTechType)
    iTech = g_TechIDCache[sTechType]
    return iTech > -1 and GC.getTeam(iTeam).isHasTech(iTech)

def isNaturalWonderPlot(pPlot):
    iFeature = pPlot.getFeatureType()
    if iFeature < 0:
        return False
    ## FEATURE_PLATY_ is the prefix used for natural wonders.
    return GC.getFeatureInfo(iFeature).getType().find("FEATURE_PLATY_") == 0

def isForeignBorderPlot(pPlot, iTeam):
    if not pPlot.isOwned():
        return False

    iOwner = pPlot.getOwner()
    iOwnerTeam = GC.getPlayer(iOwner).getTeam()
    if iOwnerTeam == iTeam:
        return False

    for pAdjacentPlot in pPlot.adjacent():
        if not pAdjacentPlot.isOwned():
            return True
        iAdjacentOwnerTeam = GC.getPlayer(pAdjacentPlot.getOwner()).getTeam()
        if iAdjacentOwnerTeam != iOwnerTeam:
            return True
    return False

def shouldForgetPlot(pPlot, iTeam):
    ## Cartography stops forgetting newly discovered plots. Previously forgotten
    ## plots are intentionally not restored.
    if hasTeamTech(iTeam, "TECH_CARTOGRAPHY"):
        return False

    aUnlockTechs = []
    if pPlot.isCity() or isNaturalWonderPlot(pPlot):
        aUnlockTechs.append("TECH_PETROGLYPHS")

    iFeature = pPlot.getFeatureType()
    sFeatureType = ""
    if iFeature > -1:
        sFeatureType = GC.getFeatureInfo(iFeature).getType()
    if pPlot.getPlotType() == PlotTypes.PLOT_PEAK or sFeatureType.find("FEATURE_VOLCANO_") == 0:
        aUnlockTechs.append("TECH_PICTOGRAPHS")
    if pPlot.isRiver():
        aUnlockTechs.append("TECH_IDEOGRAMS")
    if isForeignBorderPlot(pPlot, iTeam):
        aUnlockTechs.append("TECH_WRITING")
    if pPlot.isWater():
        aUnlockTechs.append("TECH_COMPASS")

    iBonus = pPlot.getBonusType(-1)
    if iBonus > -1:
        iStrategicClass = GC.getInfoTypeForString("BONUSCLASS_STRATEGIC")
        if GC.getBonusInfo(iBonus).getBonusClassType() == iStrategicClass:
            aUnlockTechs.append("TECH_SURVEYING")

    for sTechType in aUnlockTechs:
        if hasTeamTech(iTeam, sTechType):
            return False
    return True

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

        ## Queue plots that this team's discoveries do not yet let it remember.
        if (GC.getGame().isOption(GameOptionTypes.GAMEOPTION_MAP_PRIMITIVE_MAPS)
        and pPlot and iTeam >= 0 and iTeam < GC.getMAX_TEAMS()):
            if shouldForgetPlot(pPlot, iTeam):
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
    remaining = []
    kData = getPlotsToForget()
    for iX, iY, iPlotTeam in kData["plotsToForget"]:
        if iPlotTeam != iTeam:
            remaining.append((iX, iY, iPlotTeam))
            continue
        pPlot = GC.getMap().plot(iX, iY)
        if not pPlot or not shouldForgetPlot(pPlot, iTeam):
            continue

        if pPlot.isVisible(iTeam, False):
            remaining.append((iX, iY, iPlotTeam))
        elif pPlot.isRevealed(iTeam, False):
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
