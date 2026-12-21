"""Read only a WOW64 compiler's current-directory descriptor to resolve outputs."""
import ctypes as C,json,struct,sys
from ctypes import wintypes as W
k=C.WinDLL('kernel32',use_last_error=True);n=C.WinDLL('ntdll')
def bind(lib,name,result,args):
 f=getattr(lib,name);f.restype=result;f.argtypes=args;return f
op=bind(k,'OpenProcess',W.HANDLE,[W.DWORD,W.BOOL,W.DWORD]);close=bind(k,'CloseHandle',W.BOOL,[W.HANDLE])
read=bind(k,'ReadProcessMemory',W.BOOL,[W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t)])
query=bind(n,'NtQueryInformationProcess',C.c_long,[W.HANDLE,W.ULONG,C.c_void_p,W.ULONG,C.POINTER(W.ULONG)])
h=op(0x410,False,int(sys.argv[1]));assert h
try:
 peb=C.c_size_t();length=W.ULONG();assert query(h,26,C.byref(peb),C.sizeof(peb),C.byref(length))==0 and peb.value
 def get(address,size):
  b=C.create_string_buffer(size);done=C.c_size_t();assert read(h,address,b,size,C.byref(done))and done.value==size;return b.raw
 params=struct.unpack('<I',get(peb.value+0x10,4))[0]
 size,maximum,address=struct.unpack('<HHI',get(params+0x24,8));assert 0<size<=maximum<=65534 and size%2==0
 print(json.dumps({'pid':int(sys.argv[1]),'cwd':get(address,size).decode('utf-16-le'),'method':'WOW64 current-directory field only'}))
finally:close(h)
