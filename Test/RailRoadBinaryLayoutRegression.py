import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import json,sys
class Sym(C.Structure):
 _fields_=[('SizeOfStruct',W.ULONG),('TypeIndex',W.ULONG),('Reserved',C.c_ulonglong*2),('Index',W.ULONG),('Size',W.ULONG),('ModBase',C.c_ulonglong),('Flags',W.ULONG),('Value',C.c_ulonglong),('Address',C.c_ulonglong),('Register',W.ULONG),('Scope',W.ULONG),('Tag',W.ULONG),('NameLen',W.ULONG),('MaxNameLen',W.ULONG),('Name',C.c_char*1)]
dbg=C.WinDLL('dbghelp',use_last_error=True);kernel=C.WinDLL('kernel32',use_last_error=True)
def bind(lib,name,ret,args):
 f=getattr(lib,name);f.restype=ret;f.argtypes=args;return f
hp=bind(kernel,'GetCurrentProcess',W.HANDLE,[])()
init=bind(dbg,'SymInitializeW',W.BOOL,[W.HANDLE,W.LPCWSTR,W.BOOL])
load=bind(dbg,'SymLoadModuleExW',C.c_ulonglong,[W.HANDLE,W.HANDLE,W.LPCWSTR,W.LPCWSTR,C.c_ulonglong,W.DWORD,C.c_void_p,W.DWORD])
find=bind(dbg,'SymGetTypeFromName',W.BOOL,[W.HANDLE,C.c_ulonglong,C.c_char_p,C.POINTER(Sym)])
info=bind(dbg,'SymGetTypeInfo',W.BOOL,[W.HANDLE,C.c_ulonglong,W.ULONG,C.c_int,C.c_void_p])
free=bind(kernel,'LocalFree',W.HANDLE,[W.HANDLE])
bind(dbg,'SymSetOptions',W.DWORD,[W.DWORD])(0x10|0x2|0x200|0x80000000)
assert init(hp,None,False)
def layout(directory,base):
 dll=Path(directory).resolve()/'CvGameCoreDLL.dll';assert load(hp,None,str(dll),str(base),base,0,None,0),(str(dll),C.get_last_error())
 result={}
 for name in ['CvInitCore','CvPlot','CvRouteInfo','CvUnitInfo']:
  buf=C.create_string_buffer(C.sizeof(Sym)+1024);sym=C.cast(buf,C.POINTER(Sym));sym.contents.SizeOfStruct=C.sizeof(Sym);sym.contents.MaxNameLen=1024
  assert find(hp,base,name.encode(),sym),(name,C.get_last_error())
  ident=sym.contents.TypeIndex;count=W.ULONG();length=C.c_ulonglong()
  assert info(hp,base,ident,13,C.byref(count));assert info(hp,base,ident,2,C.byref(length))
  children=(W.ULONG*(2+count.value))();children[0]=count.value
  assert info(hp,base,ident,7,children)
  fields={}
  for child in children[2:]:
   offset=W.ULONG();n=C.c_void_p()
   if not info(hp,base,child,10,C.byref(offset)):continue
   if not info(hp,base,child,1,C.byref(n)):continue
   fields[C.wstring_at(n.value)]=offset.value;free(n)
  result[name]={'size':length.value,'fields':fields}
 return result
before=layout(sys.argv[1],0x10000000);after=layout(sys.argv[2],0x20000000)
changes={}
for name in before:
 changes[name]={'beforeSize':before[name]['size'],'afterSize':after[name]['size'],'changedOldFields':{f:[off,after[name]['fields'].get(f)] for f,off in before[name]['fields'].items() if after[name]['fields'].get(f)!=off},'newFields':{f:off for f,off in after[name]['fields'].items() if f not in before[name]['fields']}}
result={'before':before,'after':after,'changes':changes}
Path(sys.argv[3]).write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(changes,indent=2))
if '--require-compatible' in sys.argv:assert all(not v['changedOldFields'] for v in changes.values()),'Engine-visible offsets changed'
