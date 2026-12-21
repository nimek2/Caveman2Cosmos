#include <windows.h>
#include <stdio.h>
#include <string.h>

typedef void (__cdecl *LayoutFunction)(unsigned*);

int main(int argc, char** argv)
{
    if (argc != 2)
        return 1;
    HMODULE module = LoadLibraryA(argv[1]);
    if (!module)
    {
        printf("LoadLibrary error %lu\n", GetLastError());
        return 2;
    }

    // This decorated name is an actual import in Civ4BeyondSword.exe.
    const char* symbol = "?getScene@CvMainMenuInfo@@QBE?AV?$basic_string@DU?$char_traits@D@std@@V?$allocator@D@2@@std@@XZ";
    FARPROC scene = GetProcAddress(module, symbol);
    LayoutFunction getLayout = reinterpret_cast<LayoutFunction>(GetProcAddress(module, "getLayout"));
    if (!scene || !getLayout)
        return 3;

    unsigned layout[5];
    getLayout(layout);
    printf("sizeof(string)=%u sizeof(wstring)=%u sizeof(vector<int>)=%u sizeof(list<int>)=%u SSO_offset=%u\n",
           layout[0], layout[1], layout[2], layout[3], layout[4]);

    // The x86 method uses ECX for this and one hidden stack argument for
    // the return slot. A short string avoids a heap allocation in either DLL.
    // Inspect the bytes without calling an old destructor on a modern object.
    __declspec(align(16)) unsigned char bytes[64];
    unsigned unusedThis = 0;
    memset(bytes, 0xCC, sizeof(bytes));
    __asm
    {
        lea ecx, unusedThis
        lea eax, bytes
        push eax
        call scene
    }
    printf("Returned bytes:");
    for (unsigned i = 0; i < 32; ++i)
        printf(" %02X", bytes[i]);
    puts("");

    unsigned legacyLength, legacyCapacity;
    memcpy(&legacyLength, bytes + 20, sizeof(legacyLength));
    memcpy(&legacyCapacity, bytes + 24, sizeof(legacyCapacity));
    const bool matches = memcmp(bytes + 4, "SNFR", 5) == 0 && legacyLength == 4 && legacyCapacity == 15;
    printf("As VC 7.1: first char 0x%02X, length %u, capacity %u, compatible %s\n",
           bytes[4], legacyLength, legacyCapacity, matches ? "yes" : "no");
    FreeLibrary(module);
    return matches ? 0 : 4;
}
