/* Windows x86 bridge for the standard BtS 3.19 Load Game screen. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <Python.h>

typedef int (__thiscall *NativeLoad)(void *, const char *, int);
static NativeLoad original_load;
static BYTE *load_entry;
static const BYTE load_prologue[] = {0x6a,0xff,0x68,0xbb,0x07,0xa5,0x00};

static void report_python_error(void)
{
    PyObject *type, *value, *traceback, *message;
    PyErr_Fetch(&type, &value, &traceback);
    message = value ? PyObject_Str(value) : NULL;
    MessageBoxA(GetActiveWindow(), message ? PyString_AsString(message) : "Continuous save could not be opened.",
                "Continuous Save", MB_OK | MB_ICONERROR);
    Py_XDECREF(message);
    Py_XDECREF(type);
    Py_XDECREF(value);
    Py_XDECREF(traceback);
}

static int is_continuous(const char *path)
{
    static const BYTE footer_magic[16] = "C2C-CONTINUOUS\x05";
    BYTE footer[24];
    DWORD bytes;
    HANDLE file;
    if (!path) return 0;
    file = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                       NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (file == INVALID_HANDLE_VALUE) return 0;
    if (SetFilePointer(file, -24, NULL, FILE_END) == INVALID_SET_FILE_POINTER ||
        !ReadFile(file, footer, sizeof(footer), &bytes, NULL) || bytes != sizeof(footer)) {
        CloseHandle(file);
        return 0;
    }
    CloseHandle(file);
    return memcmp(footer, footer_magic, sizeof(footer_magic)) == 0;
}

static int __fastcall continuous_load(void *manager, void *unused, const char *path, int mode)
{
    PyGILState_STATE gil;
    PyObject *module, *result;
    int success = 0;
    (void)unused;
    if (!is_continuous(path)) return original_load(manager, path, mode);
    gil = PyGILState_Ensure();
    module = PyImport_ImportModule("ContinuousSaves");
    result = module ? PyObject_CallMethod(module, "prepareLoad", "s", path) : NULL;
    if (result && PyString_Check(result)) {
        /* The native loader receives a complete shell backed by the verified
           shared-memory body. Ordinary saves take the original entry above. */
        success = original_load(manager, PyString_AsString(result), mode);
    } else if (!result) {
        report_python_error();
    }
    Py_XDECREF(result);
    Py_XDECREF(module);
    PyGILState_Release(gil);
    return success;
}

static PyObject *install(PyObject *module, PyObject *unused)
{
    BYTE patch[sizeof(load_prologue)];
    BYTE *trampoline;
    DWORD protection, ignored;
    intptr_t displacement;
    unsigned i;
    (void)module;
    (void)unused;
    if (original_load) return PyBool_FromLong(1);
    load_entry = (BYTE *)GetModuleHandleA(NULL) + 0x000abe10;
    if (memcmp(load_entry, load_prologue, sizeof(load_prologue)))
        return PyErr_Format(PyExc_RuntimeError, "Unsupported Civ IV executable for continuous loading");
    if (!GetProcAddress(GetModuleHandleA("zlib1.dll"), "capture_begin"))
        return PyErr_Format(PyExc_RuntimeError, "The continuous save codec is missing beside Civ4BeyondSword.exe");
    trampoline = VirtualAlloc(NULL, 12, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
    if (!trampoline) return PyErr_SetFromWindowsErr(0);
    memcpy(trampoline, load_prologue, sizeof(load_prologue));
    trampoline[7] = 0xe9;
    *(int32_t *)(trampoline+8) = (int32_t)(load_entry+7-(trampoline+12));
    original_load = (NativeLoad)trampoline;
    patch[0] = 0xe9;
    displacement = (BYTE *)continuous_load - (load_entry+5);
    for (i=1; i<5; ++i) { patch[i] = (BYTE)displacement; displacement >>= 8; }
    patch[5] = patch[6] = 0x90;
    if (!VirtualProtect(load_entry, sizeof(patch), PAGE_EXECUTE_READWRITE, &protection)) {
        original_load = NULL;
        VirtualFree(trampoline, 0, MEM_RELEASE);
        return PyErr_SetFromWindowsErr(0);
    }
    memcpy(load_entry, patch, sizeof(patch));
    FlushInstructionCache(GetCurrentProcess(), load_entry, sizeof(patch));
    VirtualProtect(load_entry, sizeof(patch), protection, &ignored);
    return PyBool_FromLong(1);
}

static PyObject *capture_begin(PyObject *module, PyObject *args)
{
    typedef int (__cdecl *Begin)(const char *, unsigned);
    const char *tag;
    unsigned turn;
    Begin begin = (Begin)GetProcAddress(GetModuleHandleA("zlib1.dll"), "capture_begin");
    int result;
    (void)module;
    if (!PyArg_ParseTuple(args, "sI", &tag, &turn)) return NULL;
    if (!begin) return PyErr_Format(PyExc_RuntimeError, "The continuous save capture codec is missing");
    result = begin(tag, turn);
    if (!result && GetLastError() != ERROR_BUSY) return PyErr_SetFromWindowsErr(0);
    return PyBool_FromLong(result);
}

static PyObject *capture_end(PyObject *module, PyObject *unused)
{
    typedef int (__cdecl *End)(void);
    End end = (End)GetProcAddress(GetModuleHandleA("zlib1.dll"), "capture_end");
    (void)module;
    (void)unused;
    return PyBool_FromLong(end && end());
}

static PyObject *process_id(PyObject *module, PyObject *unused)
{
    (void)module;
    (void)unused;
    return PyInt_FromLong(GetCurrentProcessId());
}

static PyObject *module_directory(PyObject *module, PyObject *unused)
{
    WCHAR path[MAX_PATH];
    WCHAR *end;
    DWORD size;
    (void)module;
    (void)unused;
    size = GetModuleFileNameW(GetModuleHandleA("_c2c_continuous.pyd"), path, MAX_PATH);
    if (!size || size >= MAX_PATH) return PyErr_SetFromWindowsErr(0);
    end = wcsrchr(path, L'\\');
    if (!end) return PyErr_Format(PyExc_RuntimeError, "Missing module directory");
    return PyUnicode_FromWideChar(path, end-path);
}

/* A modal selection dialog also works before a world has been loaded. */
typedef struct TurnDialog { PyObject *labels; int selection; } TurnDialog;
static INT_PTR CALLBACK turn_dialog(HWND window, UINT message, WPARAM wparam, LPARAM lparam)
{
    TurnDialog *state = (TurnDialog *)GetWindowLongPtr(window, DWLP_USER);
    if (message == WM_INITDIALOG) {
        HWND list;
        int i;
        state = (TurnDialog *)lparam;
        SetWindowLongPtr(window, DWLP_USER, lparam);
        CreateWindowW(L"STATIC", L"Choose the turn to resume", WS_CHILD | WS_VISIBLE,
                      16, 12, 410, 24, window, NULL, NULL, NULL);
        list = CreateWindowExW(WS_EX_CLIENTEDGE, L"LISTBOX", L"", WS_CHILD | WS_VISIBLE | WS_TABSTOP | WS_VSCROLL | LBS_NOTIFY,
                               16, 40, 410, 108, window, (HMENU)101, NULL, NULL);
        for (i=0; i<PySequence_Size(state->labels); ++i) {
            PyObject *item = PySequence_GetItem(state->labels, i);
            SendMessageW(list, LB_ADDSTRING, 0, (LPARAM)PyUnicode_AsUnicode(item));
            Py_DECREF(item);
        }
        SendMessage(list, LB_SETCURSEL, 0, 0);
        CreateWindowW(L"BUTTON", L"Load", WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_DEFPUSHBUTTON,
                      230, 164, 92, 28, window, (HMENU)IDOK, NULL, NULL);
        CreateWindowW(L"BUTTON", L"Cancel", WS_CHILD | WS_VISIBLE | WS_TABSTOP,
                      334, 164, 92, 28, window, (HMENU)IDCANCEL, NULL, NULL);
        SetFocus(list);
        return FALSE;
    }
    if (message == WM_COMMAND) {
        if (LOWORD(wparam) == IDOK || (LOWORD(wparam) == 101 && HIWORD(wparam) == LBN_DBLCLK)) {
            state->selection = (int)SendDlgItemMessage(window, 101, LB_GETCURSEL, 0, 0);
            EndDialog(window, IDOK);
            return TRUE;
        }
        if (LOWORD(wparam) == IDCANCEL) { EndDialog(window, IDCANCEL); return TRUE; }
    }
    if (message == WM_CLOSE) { EndDialog(window, IDCANCEL); return TRUE; }
    return FALSE;
}

static PyObject *choose_turn(PyObject *module, PyObject *args)
{
    struct { DLGTEMPLATE dialog; WORD menu, window_class; WCHAR title[32]; } template;
    TurnDialog state;
    INT_PTR result;
    int i;
    (void)module;
    if (!PyArg_ParseTuple(args, "O", &state.labels)) return NULL;
    if (!PyList_Check(state.labels) || PyList_Size(state.labels)<1 || PyList_Size(state.labels)>8)
        return PyErr_Format(PyExc_ValueError, "Expected one to eight continuous save turns");
    for (i=0; i<PyList_Size(state.labels); ++i)
        if (!PyUnicode_Check(PyList_GetItem(state.labels, i)))
            return PyErr_Format(PyExc_ValueError, "Expected Unicode turn labels");
    ZeroMemory(&template, sizeof(template));
    template.dialog.style = WS_POPUP | WS_CAPTION | WS_SYSMENU | DS_MODALFRAME | DS_CENTER;
    template.dialog.cx = 290;
    template.dialog.cy = 140;
    lstrcpyW(template.title, L"Continuous Save");
    state.selection = -1;
    result = DialogBoxIndirectParamW(GetModuleHandle(NULL), &template.dialog, GetActiveWindow(), turn_dialog, (LPARAM)&state);
    if (result == -1) return PyErr_SetFromWindowsErr(0);
    return PyInt_FromLong(result == IDOK ? state.selection : -1);
}

static PyMethodDef methods[] = {
    {"install", install, METH_NOARGS, NULL},
    {"capture_begin", capture_begin, METH_VARARGS, NULL},
    {"capture_end", capture_end, METH_NOARGS, NULL},
    {"process_id", process_id, METH_NOARGS, NULL},
    {"module_directory", module_directory, METH_NOARGS, NULL},
    {"choose_turn", choose_turn, METH_VARARGS, NULL},
    {NULL, NULL, 0, NULL}
};

PyMODINIT_FUNC init_c2c_continuous(void)
{
    Py_InitModule("_c2c_continuous", methods);
}
