/* Benchmark-only process counters for the original BtS Python 2.4 runtime. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <psapi.h>
#include <Python.h>
#include "WarmLoad.h"

static PyObject *snapshot(PyObject *module, PyObject *unused)
{
    LARGE_INTEGER qpc;
    LARGE_INTEGER frequency;
    PROCESS_MEMORY_COUNTERS_EX counters;
    MEMORYSTATUSEX addressSpace;
    DWORD tick;

    (void)module;
    (void)unused;
    counters.cb = sizeof(counters);
    addressSpace.dwLength = sizeof(addressSpace);

    if (!QueryPerformanceCounter(&qpc) || !QueryPerformanceFrequency(&frequency) ||
        !GetProcessMemoryInfo(GetCurrentProcess(), (PROCESS_MEMORY_COUNTERS *)&counters, sizeof(counters)) ||
        !GlobalMemoryStatusEx(&addressSpace))
    {
        return PyErr_SetFromWindowsErr(0);
    }
    tick = GetTickCount();

    return Py_BuildValue("(NNNNNN)",
        PyLong_FromUnsignedLongLong((unsigned PY_LONG_LONG)qpc.QuadPart),
        PyLong_FromUnsignedLongLong((unsigned PY_LONG_LONG)frequency.QuadPart),
        PyLong_FromUnsignedLong(tick),
        PyLong_FromUnsignedLongLong((unsigned PY_LONG_LONG)counters.PrivateUsage),
        PyLong_FromUnsignedLongLong((unsigned PY_LONG_LONG)counters.WorkingSetSize),
        PyLong_FromUnsignedLongLong((unsigned PY_LONG_LONG)addressSpace.ullAvailVirtual));
}

static PyObject *capture_begin(PyObject *module, PyObject *args)
{
    char *tag;
    unsigned turn;
    typedef int (__cdecl *Begin)(const char *, unsigned);
    Begin begin = (Begin)GetProcAddress(GetModuleHandleA("zlib1.dll"), "capture_begin");
    if (!PyArg_ParseTuple(args, "sI", &tag, &turn)) return NULL;
    return PyInt_FromLong(begin && begin(tag, turn));
}
static PyObject *capture_end(PyObject *module, PyObject *unused)
{
    typedef int (__cdecl *End)(void);
    End end = (End)GetProcAddress(GetModuleHandleA("zlib1.dll"), "capture_end");
    return PyInt_FromLong(end && end());
}

static PyMethodDef methods[] = {
    {"arm_warm_load", arm_warm_load, METH_VARARGS, NULL},
    {"capture_begin", capture_begin, METH_VARARGS, NULL},
    {"capture_end", capture_end, METH_NOARGS, NULL},
    {"snapshot", snapshot, METH_NOARGS, "Return QPC, frequency, tick, private, working set, and available VA."},
    {NULL, NULL, 0, NULL}
};

PyMODINIT_FUNC init_c2c_memory_phase(void)
{
    Py_InitModule("_c2c_memory_phase", methods);
}
