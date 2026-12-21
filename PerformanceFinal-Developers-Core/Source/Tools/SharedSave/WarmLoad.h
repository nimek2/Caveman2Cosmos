/* Private BtS 3.19 x86 benchmark. RunSharedSave.ps1 checks the EXE hash. */
typedef void *(__thiscall *PathOperation)(void *, const char *);

static char warmPath[MAX_PATH];
static char warmProof[MAX_PATH];
static DWORD warmThread;
static PathOperation assignPath;
static PathOperation appendPath;
static BYTE *warmCall;
static const BYTE nativeQuickLoadCall[] = {0xe8, 0xb3, 0x4d, 0xf6, 0xff};

static BOOL writeQuickLoadCall(const BYTE *instructions)
{
    DWORD protection, ignored;
    unsigned index;
    if (!VirtualProtect(warmCall, sizeof(nativeQuickLoadCall), PAGE_EXECUTE_READWRITE, &protection))
        return FALSE;
    for (index = 0; index < sizeof(nativeQuickLoadCall); ++index)
        warmCall[index] = instructions[index];
    FlushInstructionCache(GetCurrentProcess(), warmCall, sizeof(nativeQuickLoadCall));
    return VirtualProtect(warmCall, sizeof(nativeQuickLoadCall), protection, &ignored);
}

static void *__fastcall redirectQuickLoad(void *path, void *unused, const char *extension)
{
    (void)unused;
    if (GetCurrentThreadId() == warmThread && writeQuickLoadCall(nativeQuickLoadCall)) {
        HANDLE proof = CreateFileA(warmProof, GENERIC_WRITE, FILE_SHARE_READ, NULL, CREATE_NEW,
                                   FILE_ATTRIBUTE_NORMAL, NULL);
        if (proof != INVALID_HANDLE_VALUE) {
            CloseHandle(proof);
            return assignPath(path, warmPath);
        }
    }
    return appendPath(path, extension);
}

static PyObject *arm_warm_load(PyObject *module, PyObject *args)
{
    /* Replace the final path append in the native in-game QuickLoad before
       the same path goes through the existence check and restore. */
    BYTE *engine = (BYTE *)GetModuleHandleA(NULL);
    const char *path, *proof;
    DWORD attributes;
    unsigned index;
    BYTE replacement[5];
    ULONG_PTR displacement;

    (void)module;
    if (!PyArg_ParseTuple(args, "ss", &path, &proof)) return NULL;
    if (lstrlenA(path) >= MAX_PATH || lstrlenA(proof) >= MAX_PATH || warmThread != 0)
        return PyErr_Format(PyExc_RuntimeError, "Warm-load override requires a short path and one request");
    attributes = GetFileAttributesA(path);
    if (attributes == INVALID_FILE_ATTRIBUTES || (attributes & FILE_ATTRIBUTE_DIRECTORY))
        return PyErr_Format(PyExc_RuntimeError, "Warm-load target is unavailable");
    warmCall = engine + 0x000abc38;
    for (index = 0; index < sizeof(nativeQuickLoadCall); ++index)
        if (warmCall[index] != nativeQuickLoadCall[index])
            return PyErr_Format(PyExc_RuntimeError, "Unexpected QuickLoad call site");
    assignPath = (PathOperation)(engine + 0x00011dc0);
    appendPath = (PathOperation)(engine + 0x000109f0);
    lstrcpyA(warmPath, path);
    lstrcpyA(warmProof, proof);
    displacement = (ULONG_PTR)redirectQuickLoad - (ULONG_PTR)(warmCall + sizeof(replacement));
    replacement[0] = nativeQuickLoadCall[0];
    for (index = 1; index < sizeof(replacement); ++index) {
        replacement[index] = (BYTE)displacement;
        displacement >>= 8;
    }
    if (!writeQuickLoadCall(replacement))
        return PyErr_SetFromWindowsErr(0);
    warmThread = GetCurrentThreadId();
    return PyBool_FromLong(1);
}
