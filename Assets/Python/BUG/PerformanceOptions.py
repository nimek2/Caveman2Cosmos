# Ten controls, one source of truth. Keep the original INI keys and bit
# positions so custom profiles can still isolate each of the 14 mechanisms.
import BugUtil

KEYS = (
	"LimitSceneRedraw", "SmartTurnProcessing", "PersistentAIPlans",
	"AdaptiveCityManagement", "AdaptiveEmpireManagement", "SmartUnitProcessing",
	"SmartMapProcessing", "SmartWorkerManagement", "SmartPathfinding",
	"SmartGarrisonManagement", "SmartTransportManagement", "SmartPlotProcessing",
	"SmartPythonProcessing", "FluidEndTurn",
)

# Ordered as displayed. Numbers are the original one-based switch IDs.
GROUPS = (
	("LimitSceneRedraw", (1,)),
	("SmartTurnProcessing", (2,)),
	("PersistentAIPlans", (3,)),
	("AdaptiveAIManagement", (4, 5)),
	("SmartUnitProcessing", (6,)),
	("SmartMapProcessing", (7, 12)),
	("SmartTaskManagement", (8, 10, 11)),
	("SmartPathfinding", (9,)),
	("SmartPythonProcessing", (13,)),
	("FluidEndTurn", (14,)),
)

def _option(options, number):
	return options.getOption("MainInterface__" + KEYS[number - 1])

def playerMask(options):
	# Redraw, phased turns, Python and Fluid have separate sampling points.
	mask = 0
	for number in range(3, 13):
		if _option(options, number).getValue():
			mask |= 1 << (number - 1)
	return mask

def _control(group):
	return "Performance_" + group + "Check"

def _display(options, group, numbers):
	parts = [_option(options, i) for i in numbers]
	if len(parts) == 1:
		option = parts[0]
		return option.getTitle(), option.getTooltip(), option.getRealValue()
	key = "TXT_KEY_BUG_PERFORMANCE_" + group.upper()
	title = BugUtil.getPlainText(key + "_TEXT", group)
	helpText = BugUtil.getPlainText(key + "_HOVER", title)
	active = [option.getTitle() for option in parts if option.getRealValue()]
	if active and len(active) < len(parts):
		# Never normalize a custom profile just by opening the screen.
		partial = BugUtil.getPlainText("TXT_KEY_BUG_PERFORMANCE_PARTIAL", "Partially enabled")
		helpText = partial + u" (" + u", ".join(active) + u"). " + helpText
	return title, helpText, len(active) == len(parts)

def draw(tab, screen, panel):
	tab.addButton(screen, panel, "EnableAllPerformance", "handleEnableAllPerformance",
		"Enable All Performance Optimizations")
	for group, numbers in GROUPS:
		title, helpText, checked = _display(tab.options, group, numbers)
		control = _control(group)
		screen.attachCheckBox(panel, control, title, tab.callbackIFace,
			"handlePerformanceCheckbox", group, checked)
		screen.setToolTip(control, helpText)

_updating = False

def apply(options, screen, selected=None, value=True):
	"""Apply one group or enable all, with one disk write per user action."""
	global _updating
	if _updating:
		return
	_updating = True
	try:
		changed = []
		for group, numbers in GROUPS:
			if selected is None or selected == group:
				for number in numbers:
					_option(options, number).setValue(bool(value))
				changed.append((group, numbers))
		if changed:
			options.write()
		if screen is not None:
			for group, numbers in changed:
				title, helpText, checked = _display(options, group, numbers)
				control = _control(group)
				if selected is None:
					screen.setValue(control, checked)
				screen.setToolTip(control, helpText)
	finally:
		_updating = False
