// Included after WorldTurnRuntime. Python2.4, same interpreter and owned refs.
// Intercept the engine's class method, including aliases imported by events.
namespace WorldTurn
{
// Civ4 may finalize Python BEFORE destroying CvGame. Join the world worker and
// release its thread state/owned popup references while the interpreter and GIL
// still exist. Python 2.4 calls sys.exitfunc before clearing interpreter state.
// Keep the registration in sys, not a native PyObject* surviving Py_Finalize.
// There is no dependency on an optional stdlib atexit module, and an existing
// exit callback still runs once, after our resources have been released.
static PyObject *exitPython(PyObject *previous, PyObject *)
{
	try
	{
		if (active)
			shutdown();
	}
	catch (const std::exception &e)
	{
		PyErr_SetString(PyExc_RuntimeError, e.what());
		return NULL;
	}
	catch (...)
	{
		PyErr_SetString(PyExc_RuntimeError, "World worker shutdown failed");
		return NULL;
	}
	if (previous != Py_None)
		return PyObject_CallObject(previous, NULL);
	Py_INCREF(Py_None);
	return Py_None;
}
static PyMethodDef exitDefinition = {"_world_turn_shutdown", exitPython, METH_NOARGS, NULL};
void installExitPython()
{
	PyObject *registered = PySys_GetObject("_c2c_world_exit_hook");
	if (registered && PyCFunction_Check(registered) && PyCFunction_GET_FUNCTION(registered) == exitPython)
		return;
	PyObject *previous = PySys_GetObject("exitfunc");
	PyObject *hook = PyCFunction_New(&exitDefinition, previous ? previous : Py_None);
	if (!hook)
		throw std::runtime_error("Cannot create world worker shutdown hook");
	const int installed = PySys_SetObject("exitfunc", hook);
	if (installed < 0 || PySys_SetObject("_c2c_world_exit_hook", hook) < 0)
	{
		if (installed == 0)
			PySys_SetObject("exitfunc", previous);
		Py_DECREF(hook);
		throw std::runtime_error("Cannot register world worker shutdown hook");
	}
	Py_DECREF(hook);
}
static PyObject *popupClass = NULL;
static PyObject *popupOriginal = NULL;
static PyObject *popupWrapper = NULL;
static PyObject *popupModule = NULL;
struct PythonPopupCall : Call
{
	PyObject *method;
	PyObject *args;
	PyObject *kwargs;
	PythonPopupCall(PyObject *m, PyObject *a, PyObject *k) : method(m), args(a), kwargs(k)
	{
		Py_INCREF(method);
		Py_INCREF(args);
		Py_INCREF(kwargs);
	}
	~PythonPopupCall()
	{
		Py_DECREF(method);
		Py_DECREF(args);
		Py_DECREF(kwargs);
	}
	void execute()
	{
		PyObject *result = PyObject_Call(method, args, kwargs);
		if (!result)
		{
			PyErr_Print();
			throw std::runtime_error("Deferred Python popup launch failed");
		}
		Py_DECREF(result);
	}
};
static PyObject *capturePopupPython(PyObject *, PyObject *parameters)
{
	PyObject *args = NULL;
	PyObject *kwargs = NULL;
	if (!PyArg_ParseTuple(parameters, "OO", &args, &kwargs))
		return NULL;
	if (!holdPopups())
		return PyBool_FromLong(0);
	if (!PyTuple_Check(args) || !PyDict_Check(kwargs))
	{
		PyErr_SetString(PyExc_TypeError, "Invalid deferred popup arguments");
		return NULL;
	}
	PythonPopupCall *call = NULL;
	try
	{
		call = new PythonPopupCall(popupOriginal, args, kwargs);
		queuePopup(call, "Python::CyPopup.launch");
	}
	catch (...)
	{
		delete call;
		return PyErr_NoMemory();
	}
	return PyBool_FromLong(1);
}
static PyMethodDef popupCaptureDefinition = {"_capture", capturePopupPython, METH_VARARGS, NULL};
void removePopupPython()
{
	if (popupClass && popupOriginal && popupWrapper)
	{
		PyObject *current = PyObject_GetAttrString(popupClass, "launch");
		if (current == popupWrapper ||
		    (current && PyMethod_Check(current) && PyMethod_GET_FUNCTION(current) == popupWrapper))
		{
			if (PyObject_SetAttrString(popupClass, "launch", popupOriginal) < 0)
				PyErr_Clear();
		}
		Py_XDECREF(current);
	}
	if (popupModule)
		PyDict_Clear(PyModule_GetDict(popupModule));
	Py_XDECREF(popupWrapper);
	Py_XDECREF(popupOriginal);
	Py_XDECREF(popupClass);
	Py_XDECREF(popupModule);
	popupWrapper = popupOriginal = popupClass = popupModule = NULL;
}
void installPopupPython()
{
	if (!continuous() || popupClass)
		return;
	PyObject *engine = PyImport_ImportModule("CvPythonExtensions");
	if (engine)
	{
		popupClass = PyObject_GetAttrString(engine, "CyPopup");
		Py_DECREF(engine);
	}
	if (popupClass)
		popupOriginal = PyObject_GetAttrString(popupClass, "launch");
	if (popupOriginal)
	{
		popupModule = PyImport_AddModule("_c2c_world_popup_queue");
		Py_XINCREF(popupModule);
	}
	if (popupModule)
	{
		PyObject *dict = PyModule_GetDict(popupModule);
		PyDict_SetItemString(dict, "__builtins__", PyEval_GetBuiltins());
		PyObject *capture = PyCFunction_New(&popupCaptureDefinition, NULL);
		if (capture)
		{
			PyDict_SetItemString(dict, "_capture", capture);
			Py_DECREF(capture);
			PyDict_SetItemString(dict, "_original", popupOriginal);
			const char *code = "def launch(self,*args,**kwargs):\n if _capture((self,)+args,kwargs):\n  return None\n "
			                   "return _original(self,*args,**kwargs)\n";
			PyObject *result = PyRun_String(code, Py_file_input, dict, dict);
			if (result)
			{
				Py_DECREF(result);
				popupWrapper = PyDict_GetItemString(dict, "launch");
				Py_XINCREF(popupWrapper);
				if (popupWrapper && PyObject_SetAttrString(popupClass, "launch", popupWrapper) == 0)
					return;
			}
		}
	}
	PyErr_Print();
	removePopupPython();
	throw std::runtime_error("Cannot install deferred CyPopup.launch bridge");
}
} // namespace WorldTurn
