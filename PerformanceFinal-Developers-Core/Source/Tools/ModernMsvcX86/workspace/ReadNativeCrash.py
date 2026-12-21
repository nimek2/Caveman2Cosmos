from pathlib import Path
import struct,ctypes as C,sys
from ctypes import wintypes as W
from DbgHelpSymbols import Line, Sym, U64
P=Path(__file__).resolve().parent
source=next((P/'runs'/sys.argv[1]).glob('MiniDump-*.dmp'))
b=source.read_bytes()
u32=lambda p:struct.unpack_from('<I',b,p)[0]
u64=lambda p:struct.unpack_from('<Q',b,p)[0]
count,table=struct.unpack_from('<II',b,8)
streams={u32(table+i*12):(u32(table+i*12+8),u32(table+i*12+4)) for i in range(count)}
modules=[]
at=streams[4][0]
for i in range(u32(at)):
 p=at+4+108*i;n=u32(p+20);name=b[n+4:n+4+u32(n)].decode('utf-16-le')
 modules.append((u64(p),u32(p+8),name))
ex=streams[6][0];ctx=u32(ex+164);regs={name:u32(ctx+off) for name,off in [('ebp',180),('eip',184),('esp',196),('eax',176),('ecx',172),('edx',168),('esi',160),('edi',156)]}
print('EXCEPTION',hex(u32(ex+8)),hex(u64(ex+24)),regs)
d=C.WinDLL('dbghelp',use_last_error=True);k=C.WinDLL('kernel32')
def bind(lib,name,ret,args):f=getattr(lib,name);f.restype=ret;f.argtypes=args;return f
hp=bind(k,'GetCurrentProcess',W.HANDLE,[])()
bind(d,'SymSetOptions',W.DWORD,[W.DWORD])(0x10|0x200|0x2|0x2000)
symdir=P/'variants'/sys.argv[2]
assert bind(d,'SymInitializeW',W.BOOL,[W.HANDLE,W.LPCWSTR,W.BOOL])(hp,str(symdir),False)
load=bind(d,'SymLoadModuleExW',U64,[W.HANDLE,W.HANDLE,W.LPCWSTR,W.LPCWSTR,U64,W.DWORD,C.c_void_p,W.DWORD])
for base,size,name in modules:
 if 'CvGameCoreDLL.dll' in name:
  p=symdir/'CvGameCoreDLL.dll';print('LOAD DLL',hex(base),hex(load(hp,None,str(p),None,base,size,None,0)),C.get_last_error())
fromaddr=bind(d,'SymFromAddr',W.BOOL,[W.HANDLE,U64,C.POINTER(U64),C.POINTER(Sym)])
getline=bind(d,'SymGetLineFromAddr64',W.BOOL,[W.HANDLE,U64,C.POINTER(W.DWORD),C.POINTER(Line)])
def symbol(a):
 buf=C.create_string_buffer(C.sizeof(Sym)+2048);s=C.cast(buf,C.POINTER(Sym));s.contents.SizeOfStruct=C.sizeof(Sym);s.contents.MaxNameLen=2048
 disp=U64();label=hex(a)
 if fromaddr(hp,a,C.byref(disp),s):label+=' '+C.string_at(C.addressof(buf)+Sym.Name.offset,s.contents.NameLen).decode(errors='replace')+'+'+hex(disp.value)
 line=Line();line.SizeOfStruct=C.sizeof(Line);delta=W.DWORD()
 if getline(hp,a,C.byref(delta),C.byref(line)):label+=' '+line.FileName.decode(errors='replace')+':'+str(line.LineNumber)
 return label
print('FAULT',symbol(regs['eip']))
at=streams[3][0];memory=[]
for i in range(u32(at)):
 p=at+4+i*48;memory.append((u64(p+24),u32(p+32),u32(p+36)))
def read(addr,size):
 for base,length,rva in memory:
  if base<=addr and addr+size<=base+length:return b[rva+addr-base:rva+addr-base+size]
 return None
bp=regs['ebp']
for i in range(40):
 data=read(bp,8)
 if not data:break
 prev,ret=struct.unpack('<II',data);print('FRAME',i,hex(bp),symbol(ret))
 if prev<=bp:break
 bp=prev
sp=regs['esp'];seen=set()
for i in range(0,2048,4):
 data=read(sp+i,4)
 if not data:break
 a=struct.unpack('<I',data)[0]
 if any(base<=a<base+size and 'CvGameCoreDLL.dll' in name for base,size,name in modules) and a not in seen:
  seen.add(a);print('STACK',hex(sp+i),symbol(a))
