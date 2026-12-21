// Use the real Python popup callback with counted stand-ins for CPython objects.
namespace WorldTurn
{
struct PyObject { int refs = 1; };
static PyObject method, argsTuple, kwDict, success, *popupOriginal = &method, *PyExc_TypeError;
static bool PyArg_ParseTuple(PyObject*, const char*, PyObject** args, PyObject** kwargs)
{
	*args = &argsTuple;
	*kwargs = &kwDict;
	return true;
}
static void Py_INCREF(PyObject* p) { ++p->refs; }
static void Py_DECREF(PyObject* p) { assert(p->refs > 0); --p->refs; }
static bool PyTuple_Check(PyObject* p) { return p == &argsTuple; }
static bool PyDict_Check(PyObject* p) { return p == &kwDict; }
static void PyErr_Print() { assert(false); }
static void PyErr_SetString(PyObject*, const char*) { assert(false); }
static PyObject* PyBool_FromLong(long value) { assert(value); return &success; }
static PyObject* PyErr_NoMemory() { return NULL; }
static PyObject* PyObject_Call(PyObject* m, PyObject* args, PyObject* kwargs)
{
	assert(m == &method && args == &argsTuple && kwargs == &kwDict);
	assert(GetCurrentThreadId() == 1 && !active->released);
	Py_INCREF(&success);
	return &success;
}
#include "capture.inc"

static void testPopupOwnership()
{
	State& s = *active;
	assert(s.popups.empty());
	s.serialRunning = true;
	s.collectMethodStats = true;
	failStats = true;
	PyObject* result = capturePopupPython(NULL, NULL);
	failStats = false;
	// A failed profiling allocation cannot leave a freed Python call queued.
	assert(result == &success && s.popups.size() == 1 && method.refs == 2);
	assert(argsTuple.refs == 2 && kwDict.refs == 2);
	s.serialRunning = false;
	publishPopups();
	assert(s.popups.empty() && method.refs == 1 && argsTuple.refs == 1 && kwDict.refs == 1);
	poll();

	s.serialRunning = true;
	failPopup = true;
	assert(!capturePopupPython(NULL, NULL));
	assert(s.popups.empty() && method.refs == 1 && argsTuple.refs == 1 && kwDict.refs == 1);
	failPopup = false;
	assert(capturePopupPython(NULL, NULL));
	discardPopups();
	assert(method.refs == 1 && argsTuple.refs == 1 && kwDict.refs == 1);
	s.serialRunning = false;
	s.collectMethodStats = false;
	puts("PASS Python popup ownership on dispatch, cancellation and allocation failures");
}
}
