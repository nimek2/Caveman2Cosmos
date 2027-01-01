# Sid Meier's Civilization 4
# Copyright Firaxis Games 2005
#
# CvAppInterface.py
#
# These functions are App Entry Points from C++
# WARNING: These function names should not be changed
# WARNING: These functions can not be placed into a class
#
# No other modules should import this
#
# DONT ADD ANY MORE IMPORTS HERE - Moose
from CvPythonExtensions import *

def AddSign(argsList):
	import EventSigns
	EventSigns.addSign(argsList[0], argsList[1], argsList[2])

def updateCameraSigns(argsList):
	import EventSigns
	EventSigns.updateCameraSigns(*argsList)

def getTerrainSigns():
	# Match the area used by AMR for event signs. Manual captions take
	# precedence over a saved event at the same location.
	import EventSigns
	player = CyGame().getActivePlayer()
	team = CyGlobalContext().getPlayer(player).getTeam()
	engine = CyEngine()
	signs = {}
	if EventSigns.g_bShowSigns and EventSigns.gSavedSigns:
		for (x, y), saved in EventSigns.gSavedSigns.plotDict.iteritems():
			if not EventSigns.inCameraArea(EventSigns.gCameraArea, (x, y)):
				continue
			for owner in saved.getPlayers():
				if owner in (-1, player):
					signs[x, y, owner] = saved.getSign(owner)
	for i in xrange(engine.getNumSigns()):
		sign = engine.getSignByIndex(i)
		owner = sign.getPlayerType()
		if owner in (-1, player):
			plot = sign.getPlot()
			signs[plot.getX(), plot.getY(), owner] = sign.getCaption()
	result = []
	world = CyMap()
	for (x, y, owner), caption in sorted(signs.iteritems()):
		if caption and world.plot(x, y).isRevealed(team, False):
			if isinstance(caption, str):
				caption = caption.decode('mbcs', 'replace')
			result.extend((x, y, int(owner == -1), len(caption)))
			result.extend(map(ord, caption))
	return result

def RemoveSign(argsList):
	import EventSigns
	CyEngine().removeSign(argsList[0], argsList[1])
	# Guard gSavedSigns like EventSigns.addSign() does; it is populated at BUG core-init so this is
	# defensive symmetry rather than a currently-reachable case.
	if EventSigns.gSavedSigns is not None:
		EventSigns.gSavedSigns.removeSign(argsList[0], argsList[1])

def initBUG():
	import BugInit
	BugInit.init()

def getAutoSaveUserDirectory():
	import SystemPaths
	return SystemPaths.userDir

# don't make this an event - Moose
def init():
	import sys
	import CvUtil
	sys.stderr = CvUtil.RedirectError()
	sys.excepthook = CvUtil.myExceptHook
	sys.stdout = CvUtil.RedirectDebug()
	import ContinuousSaves
	ContinuousSaves.install()

def onSave():
	import cPickle
	import CvEventInterface
	# if the tutorial is active, it will save out the Shown Messages list
	# Tuple convention is (eventType, <event args>, bDbg, bMultiPlayer, bAlt, bCtrl, bShift, bAllowCheats):
	# BugEventManager.handleEvent peels the trailing 6 as context flags (argsList[-6:]) and dispatches
	# argsList[1:-6]. With no event args that is eventType + 6 flags = 7 elements; one short and the
	# event name itself leaks into self.bDbg.
	return cPickle.dumps(CvEventInterface.onEvent(('OnSave', 0, 0, 0, 0, 0, 0)))

def onLoad(argsList):
	import CvEventInterface
	# The OnLoad event drives load-time reinitialization - onLoadGame (WorldBuilder setLoadedGame,
	# dawn-of-man popups, freePromotions, gameStart) plus ~10 other modules - so it must fire on every
	# load. The pickle in argsList[0] is only the optional custom save payload: decode it when present,
	# but a missing or corrupt blob must drop just the payload, never skip the OnLoad lifecycle.
	data = ""
	if argsList[0]:
		import cPickle
		try:
			data = cPickle.loads(argsList[0])
		except:
			# Corrupt, truncated or foreign-mod-version blob: log and fall back to an empty payload
			# instead of letting UnpicklingError/EOFError escape this DLL entry point.
			import BugUtil
			BugUtil.error("CvAppInterface.onLoad - could not unpickle OnLoad save data; ignoring it")
			data = ""
	# (eventType, dataArg, bDbg, bMultiPlayer, bAlt, bCtrl, bShift, bAllowCheats) = 8 elements;
	# handleEvent dispatches argsList[1:-6], so dataArg needs all 6 trailing flags after it.
	CvEventInterface.onEvent(('OnLoad', data, 0, 0, 0, 0, 0, 0))

# Toffer - This one is called right before the map is seen when starting an new game or loading a save from the main menu.
#	Not called when loading a save from within an active game.
#	Called later than the OnLoad event, but earlier than the GameStart event.
def preGameStart():
	# The "PreGameStart" BUG event is intentionally not fired: the fireEvent call is disabled and no
	# handler is registered for it anywhere in the tree, so firing it would be a no-op. This app entry
	# point just shows the main interface.
	import CvScreensInterface
	CvScreensInterface.showMainInterface()

def recalculateModifiers():
	import CvRandomEventInterface
	CvRandomEventInterface.recalculateModifiers()
	import NativePromotions
	NativePromotions.recalculateModifiers()

def enableNativePromotionsFromLegacySave():
	import NativePromotions
	NativePromotions.enableFromLegacySave()

def onPbemSend(argsList):
	import smtplib, MimeWriter, base64, StringIO

	szToAddr = argsList[0]
	szFromAddr = argsList[1]
	szSubject = argsList[2]
	szPath = argsList[3]
	szFilename = argsList[4]
	szHost = argsList[5]
	szUser = argsList[6]
	szPassword = argsList[7]

	print 'sending e-mail'
	print 'To:', szToAddr
	print 'From:', szFromAddr
	print 'Subject:', szSubject
	print 'Path:', szPath
	print 'File:', szFilename
	print 'Server:', szHost
	print 'User:', szUser

	if not szFromAddr or not szHost:
		print 'host or address empty'
		return 1

	message = StringIO.StringIO()
	writer = MimeWriter.MimeWriter(message)

	writer.addheader('To', szToAddr)
	writer.addheader('From', szFromAddr)
	writer.addheader('Subject', szSubject)
	writer.addheader('MIME-Version', '1.0')
	writer.startmultipartbody('mixed')

	part = writer.nextpart()
	body = part.startbody('text/plain')
	body.write('CIV4 PBEM save attached')

	part = writer.nextpart()
	part.addheader('Content-Transfer-Encoding', 'base64')
	szStartBody = "application/CivBeyondSwordSave; name=%s" % szFilename
	body = part.startbody(szStartBody)
	base64.encode(open(szPath+szFilename, 'rb'), body)

	# finish off
	writer.lastpart()

	# send the mail
	try:
		smtp = smtplib.SMTP(szHost)
		if len(szUser) > 0:
			smtp.login(szUser, szPassword)
		smtp.sendmail(szFromAddr, szToAddr, message.getvalue())
		smtp.quit()
	except smtplib.SMTPAuthenticationError, e:
		CyInterface().addImmediateMessage("Authentication Error: The server didn't accept the username/password combination provided.", "")
		CyInterface().addImmediateMessage("Error %d: %s" % (e.smtp_code, e.smtp_error), "")
		return 1
	except smtplib.SMTPHeloError, e:
		CyInterface().addImmediateMessage("The server refused our HELO reply.", "")
		CyInterface().addImmediateMessage("Error %d: %s" % (e.smtp_code, e.smtp_error), "")
		return 1
	except smtplib.SMTPConnectError, e:
		CyInterface().addImmediateMessage("Error establishing connection.", "")
		CyInterface().addImmediateMessage("Error %d: %s" % (e.smtp_code, e.smtp_error), "")
		return 1
	except smtplib.SMTPDataError, e:
		CyInterface().addImmediateMessage("The SMTP server didn't accept the data.", "")
		CyInterface().addImmediateMessage("Error %d: %s" % (e.smtp_code, e.smtp_error), "")
		return 1
	except smtplib.SMTPRecipientsRefused, e:
		CyInterface().addImmediateMessage("All recipient addresses refused.", "")
		return 1
	except smtplib.SMTPSenderRefused, e:
		CyInterface().addImmediateMessage("Sender address refused.", "")
		CyInterface().addImmediateMessage("Error %d: %s" % (e.smtp_code, e.smtp_error), "")
		return 1
	except smtplib.SMTPResponseException, e:
		CyInterface().addImmediateMessage("Error %d: %s" % (e.smtp_code, e.smtp_error), "")
		return 1
	except smtplib.SMTPServerDisconnected:
		CyInterface().addImmediateMessage("Not connected to any SMTP server", "")
		return 1
	except:
		return 1
	return 0


g_options = None
def getOption(id):
	global g_options
	if g_options is None:
		import BugOptions
		g_options = BugOptions.g_options
	return g_options.getOption(id)

def getOptionBOOL(argsList):
	id, default = argsList
	try:
		option = getOption(id)
		return bool(option.getValue())
	except:
		return default

def getOptionINT(argsList):
	id, default = argsList
	try:
		option = getOption(id)
		return int(option.getValue())
	except:
		return default

def gameExitSave():
	import AutoSave
	AutoSave.autoSave("[Exit]")

g_cameraZoom = None
def cacheCameraZoom():
	global g_cameraZoom
	g_cameraZoom = CyCamera().GetZoom()

def getGlobeCameraZoom():
	return int(CyCamera().GetZoom() * 1000)

def translateViewportCamera(args):
	oldX, oldY, newX, newY, periodX, periodY = args
	camera = CyCamera()
	lookAt = NiPoint3()
	camera.GetLookAt(lookAt)
	# Full scene rebase only: retain the sub-tile offset from the old plot.
	# The camera may be a whole ring period away from that plot's local point.
	offsetX, offsetY = lookAt.x - oldX, lookAt.y - oldY
	if periodX > 0.0:
		offsetX = (offsetX + periodX * 0.5) % periodX - periodX * 0.5
	if periodY > 0.0:
		offsetY = (offsetY + periodY * 0.5) % periodY - periodY * 0.5
	camera.Translate(NiPoint3(newX + offsetX - lookAt.x, newY + offsetY - lookAt.y, 0.0))

def centerViewportCamera(args):
	x, y, z = args
	camera = CyCamera()
	camera.ReleaseLockedCamera()
	lookAt = NiPoint3()
	camera.GetLookAt(lookAt)
	# Translate the camera and its target together, preserving zoom and pitch.
	# GetLookAt may be outside the local ring after wrapping or zooming.
	camera.Translate(NiPoint3(x - lookAt.x, y - lookAt.y, z - lookAt.z))

g_worldEdgeCamera = None
def clampViewportWorldCamera(args):
	firstX, firstY, periodX, periodY, tilesX, tilesY, edgeX, edgeY, reset = args[:9]
	# Older callers request physical-world clipping only. The rolling renderer
	# also supplies resident margins so a slow strip update cannot expose a copy
	# of the same cities/units through the native scene's periodic coordinates.
	guardX, guardY = -1, -1
	if len(args) > 9:
		guardX, guardY = args[9:11]
	global g_worldEdgeCamera
	if not edgeX and not edgeY and guardX < 0 and guardY < 0:
		g_worldEdgeCamera = None
		return 0
	camera = CyCamera()
	look = NiPoint3()
	camera.GetLookAt(look)
	key = (firstX, firstY, periodX, periodY, tilesX, tilesY, edgeX, edgeY, guardX, guardY)
	previous = None
	if not reset and g_worldEdgeCamera is not None and g_worldEdgeCamera[0] == key:
		previous = g_worldEdgeCamera[1]
	distances = [0.0, 0.0]
	deltas = [0.0, 0.0]
	for axis, raw, first, period, tiles, edge, guard in (
		(0, look.x, firstX, periodX, tilesX, edgeX, guardX),
		(1, look.y, firstY, periodY, tilesY, edgeY, guardY)):
		if (not edge and guard < 0) or period <= 0.0:
			continue
		cell = period / tiles
		if previous is None:
			distance = (raw - first + cell * .5) % period - cell * .5
		else:
			distance = previous[axis] + (raw - first - previous[axis] + period * .5) % period - period * .5
		low, high = -1.0e30, 1.0e30
		if edge < 0:
			low = 0.0
		elif guard >= 0:
			low = guard * cell
		if edge > 0:
			high = period - cell
		elif guard >= 0:
			high = (tiles - 1 - guard) * cell
		limited = max(low, min(high, distance))
		distances[axis] = limited
		deltas[axis] = limited - distance
	if deltas[0] or deltas[1]:
		# Translate eye and pan target together; never initialize the scene.
		camera.Translate(NiPoint3(deltas[0], deltas[1], 0.0))
	g_worldEdgeCamera = (key, distances)
	# Integer result uses the existing native Python-return ABI.
	x = int(max(0.0, min(tilesX - 1.0, distances[0] * tilesX / periodX)))
	y = int(max(0.0, min(tilesY - 1.0, distances[1] * tilesY / periodY)))
	return x + 256 * y

g_viewportCamera = None
def cacheViewportCamera():
	global g_viewportCamera
	camera = CyCamera()
	lookAt = NiPoint3()
	camera.GetLookAt(lookAt)
	position = camera.GetCurrentPosition()
	g_viewportCamera = (lookAt.x, lookAt.y, lookAt.z, position.x, position.y, position.z,
		camera.GetZoom(), camera.GetBasePitch(), camera.GetBaseTurn())

def restoreViewportCamera():
	global g_viewportCamera
	if g_viewportCamera is None:
		return
	x, y, z, px, py, pz, zoom, pitch, turn = g_viewportCamera
	g_viewportCamera = None
	camera = CyCamera()
	camera.SetBasePitch(pitch)
	camera.SetBaseTurn(turn)
	camera.SetZoom(zoom)
	lookAt = NiPoint3()
	camera.GetLookAt(lookAt)
	camera.Translate(NiPoint3(x - lookAt.x, y - lookAt.y, z - lookAt.z))
	# SetZoom is applied by the next native camera update. Restore the eye now
	# as well, so InitGraphics' default distance cannot flash for this frame.
	camera.SetCurrentPosition(NiPoint3(px, py, pz))

def resetCameraZoom():
	if g_cameraZoom is not None:
		CyCamera().SetZoom(g_cameraZoom)

# Referenced by the BtS exe.
def getConsoleMacro(argsList): return ""


def backgroundAutoSave(argsList):
	import ContinuousSaves
	return int(ContinuousSaves.autoSave(bool(argsList[0])))
