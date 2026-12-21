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

def refreshViewportSigns():
	import EventSigns
	EventSigns.refreshViewportSigns()

def AddSign(argsList):
	import EventSigns
	EventSigns.addSign(argsList[0], argsList[1], argsList[2])

def RemoveSign(argsList):
	import EventSigns
	EventSigns.removeMapSign(argsList[0], argsList[1])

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

def onSave():
	import cPickle
	import CvEventInterface
	# if the tutorial is active, it will save out the Shown Messages list
	return cPickle.dumps(CvEventInterface.onEvent(('OnSave', 0, 0, 0, 0, 0)))

def onLoad(argsList):
	if argsList[0]:
		import CvEventInterface
		import cPickle
		CvEventInterface.onEvent(('OnLoad', cPickle.loads(argsList[0]), 0, 0, 0, 0, 0))

# Toffer - This one is called right before the map is seen when starting an new game or loading a save from the main menu.
#	Not called when loading a save from within an active game.
#	Called later than the OnLoad event, but earlier than the GameStart event.
def preGameStart():
	#import CvEventInterface
	#CvEventInterface.getEventManager().fireEvent("PreGameStart")
	print "PreGameStart"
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

def translateViewportCamera(argsList):
	oldX, oldY, newX, newY, periodX, periodY = argsList
	camera = CyCamera()
	look = NiPoint3()
	camera.GetLookAt(look)
	delta = NiPoint3()
	delta.x, delta.y, delta.z = newX - oldX, newY - oldY, 0.0
	# Remove the old camera's ring alias, preserving its fractional pan.
	if periodX: delta.x -= round((look.x - oldX) / periodX) * periodX
	if periodY: delta.y -= round((look.y - oldY) / periodY) * periodY
	camera.Translate(delta)

def centerViewportCamera(argsList):
	x, y, z = argsList
	camera = CyCamera()
	camera.ReleaseLockedCamera()
	look = NiPoint3()
	camera.GetLookAt(look)
	delta = NiPoint3()
	delta.x, delta.y, delta.z = x - look.x, y - look.y, z - look.z
	camera.Translate(delta)

g_worldEdgeCamera = None

def _viewportAxis(raw, first, period, size, edge, guard, previous):
	step = float(period) / size
	distance = ((raw - first + step * .5) % period - step * .5) / step
	if not edge and guard < 0:
		return 0.0, distance
	# Follow the same copy across the seam, even after the first slot rolls.
	if previous is not None:
		lastFirst, lastDistance = previous
		shift = ((first - lastFirst + period * .5) % period - period * .5) / step
		distance += round((lastDistance - shift - distance) / size) * size
	low, high = 0, size - 1
	if edge >= 0 and guard > 0: low += guard
	if edge <= 0 and guard > 0: high -= guard
	target = max(low, min(high, distance))
	return (target - distance) * step, target

def clampViewportWorldCamera(argsList):
	global g_worldEdgeCamera
	firstX, firstY, periodX, periodY, width, height, edgeX, edgeY, reset = argsList[:9]
	guardX, guardY = -1, -1
	if len(argsList) > 9: guardX, guardY = argsList[9:]
	if not edgeX and not edgeY and guardX < 0 and guardY < 0:
		g_worldEdgeCamera = None
		return 0
	prevX, prevY = None, None
	if not reset and g_worldEdgeCamera:
		prevX, prevY = g_worldEdgeCamera
	camera = CyCamera()
	look = NiPoint3()
	camera.GetLookAt(look)
	dx, x = _viewportAxis(look.x, firstX, periodX, width, edgeX, guardX, prevX)
	dy, y = _viewportAxis(look.y, firstY, periodY, height, edgeY, guardY, prevY)
	if dx or dy:
		delta = NiPoint3()
		delta.x, delta.y, delta.z = dx, dy, 0.0
		camera.Translate(delta)
	g_worldEdgeCamera = ((firstX, x), (firstY, y))
	return int(x + .5) + 256 * int(y + .5)

g_viewportCamera = None

def cacheViewportCamera():
	global g_viewportCamera
	camera = CyCamera()
	look = NiPoint3()
	camera.GetLookAt(look)
	g_viewportCamera = (look, camera.GetCurrentPosition(), camera.GetZoom(), camera.GetBasePitch(), camera.GetBaseTurn())

def restoreViewportCamera():
	global g_viewportCamera
	if g_viewportCamera is None: return
	look, position, zoom, pitch, turn = g_viewportCamera
	g_viewportCamera = None
	camera = CyCamera()
	camera.SetBasePitch(pitch)
	camera.SetBaseTurn(turn)
	camera.SetZoom(zoom)
	centerViewportCamera((look.x, look.y, look.z))
	camera.SetCurrentPosition(position)

def resetCameraZoom():
	if g_cameraZoom is not None:
		CyCamera().SetZoom(g_cameraZoom)

# Referenced by the BtS exe.
def getConsoleMacro(argsList): return ""
