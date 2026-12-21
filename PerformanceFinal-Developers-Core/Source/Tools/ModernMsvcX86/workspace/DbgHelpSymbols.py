import ctypes as C
from ctypes import wintypes as W

U64 = C.c_ulonglong

class Sym(C.Structure):
 _fields_=[('SizeOfStruct',W.ULONG),('TypeIndex',W.ULONG),('Reserved',U64*2),('Index',W.ULONG),('Size',W.ULONG),('ModBase',U64),('Flags',W.ULONG),('Value',U64),('Address',U64),('Register',W.ULONG),('Scope',W.ULONG),('Tag',W.ULONG),('NameLen',W.ULONG),('MaxNameLen',W.ULONG),('Name',C.c_char*1)]
class Line(C.Structure):
 _fields_=[('SizeOfStruct',W.DWORD),('Key',C.c_void_p),('LineNumber',W.DWORD),('FileName',C.c_char_p),('Address',U64)]
