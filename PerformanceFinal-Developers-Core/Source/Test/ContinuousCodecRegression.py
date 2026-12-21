"""Run the real x86 codec protocol with synthetic bytes; never starts Civ4."""
from pathlib import Path
import argparse,os,subprocess
from NativeRegression import ROOT,compile_and_run,native_sdk
parser=argparse.ArgumentParser();parser.add_argument('--engine',type=Path,required=True);args=parser.parse_args()
if args.engine.is_file():args.engine=args.engine.parent
assert (args.engine/'zlib1.dll').is_file(),args.engine
os.environ['PATH']=str(args.engine.resolve())+os.pathsep+str(native_sdk()/'bin')+os.pathsep+os.environ['PATH']
common=Path(subprocess.check_output(['git','rev-parse','--git-common-dir'],cwd=ROOT,text=True).strip())
if not common.is_absolute():common=ROOT/common
sdk=common.resolve().parent/'Build/deps/Microsoft SDKs/Windows/v6.0'
os.environ['INCLUDE']=str(sdk/'Include')+os.pathsep+os.environ.get('INCLUDE','')
os.environ['LIB']=str(sdk/'Lib')+os.pathsep+os.environ.get('LIB','')
fixture=r'''
#define _WIN32_WINNT 0x0502
#include <windows.h>
#include <cstdio>
#include <cstring>
#pragma comment(lib,"kernel32.lib")
#define CHECK(x) do{if(!(x)){printf("FAIL codec line %d: %s error=%lu\n",__LINE__,#x,GetLastError());fflush(stdout);ExitProcess(1);}}while(0)
struct ZStream{const unsigned char*next_in;unsigned avail_in;unsigned long total_in;unsigned char*next_out;unsigned avail_out;unsigned long total_out;char*msg;void*state,*alloc,*release,*opaque;int data_type;unsigned long adler,reserved;};
struct Shared{unsigned magic;volatile LONG state;unsigned turn,length,calls,consumed;unsigned reserved[10];};
typedef int(__cdecl*Begin)(const char*,unsigned);typedef int(__cdecl*End)();
typedef int(__cdecl*Init)(ZStream*,int,const char*,int);typedef int(__cdecl*InflateInit)(ZStream*,const char*,int);
typedef int(__cdecl*Step)(ZStream*,int);typedef int(__cdecl*Finish)(ZStream*);
int main(){
 CHECK(sizeof(ZStream)==56&&sizeof(Shared)==64);
 CHECK(SetDllDirectoryA("@@ENGINE@@"));HMODULE codec=LoadLibraryA("@@ENGINE@@/zlib1.dll");CHECK(codec);
 Begin begin=(Begin)GetProcAddress(codec,"capture_begin");End end=(End)GetProcAddress(codec,"capture_end");End active=(End)GetProcAddress(codec,"capture_active");
 Init init=(Init)GetProcAddress(codec,"deflateInit_");Step deflate=(Step)GetProcAddress(codec,"deflate");Finish finish=(Finish)GetProcAddress(codec,"deflateEnd");
 InflateInit infInit=(InflateInit)GetProcAddress(codec,"inflateInit_");Step inflate=(Step)GetProcAddress(codec,"inflate");Finish infEnd=(Finish)GetProcAddress(codec,"inflateEnd");CHECK(begin&&end&&active&&init&&deflate&&finish&&infInit&&inflate&&infEnd);
 char tag[100];sprintf(tag,"Local\\C2CInternalCodec-%lu",GetCurrentProcessId());
 HANDLE mapping=CreateFileMappingA(INVALID_HANDLE_VALUE,0,PAGE_READWRITE,0,64+256*1024*1024,tag);CHECK(mapping);
 Shared*s=(Shared*)MapViewOfFile(mapping,FILE_MAP_WRITE,0,0,0);CHECK(s);memset(s,0,64);s->magic=0x31575243;
 const unsigned char raw[]="routeRev: spans=rope,wood,masonry;diagonal=SW;progress=81;economy=preserved";
 unsigned char compressed[1024],restored[1024];ZStream stream;memset(&stream,0,sizeof(stream));
 CHECK(begin(tag,303)&&active());CHECK(!begin(tag,304)&&GetLastError()==ERROR_BUSY);
 CHECK(init(&stream,6,"1.2.3",sizeof(stream))==0);stream.next_in=raw;stream.avail_in=sizeof(raw)/2;stream.next_out=compressed;stream.avail_out=sizeof(compressed);
 CHECK(deflate(&stream,0)==0);stream.avail_in=sizeof(raw)-sizeof(raw)/2;CHECK(deflate(&stream,2)==0);CHECK(finish(&stream)==0);unsigned markerLength=stream.total_out;
 CHECK(end()&&!active()&&s->state==2&&s->turn==303&&s->length==sizeof(raw)&&s->calls==2);CHECK(memcmp((char*)s+64,raw,sizeof(raw))==0);
 CHECK(SetEnvironmentVariableA("BTS_C2C_RAW_LOAD_TAG",tag));ZStream load;memset(&load,0,sizeof(load));CHECK(infInit(&load,"1.2.3",sizeof(load))==0);
 load.next_in=compressed;load.avail_in=markerLength;load.next_out=restored;load.avail_out=7;CHECK(inflate(&load,0)==0);
 load.avail_out=sizeof(restored)-7;CHECK(inflate(&load,0)==1);CHECK(infEnd(&load)==0);CHECK(s->state==3&&s->consumed==sizeof(raw)&&memcmp(restored,raw,sizeof(raw))==0);
 CHECK(SetEnvironmentVariableA("BTS_C2C_RAW_LOAD_TAG",0));
 // Ordinary save/load compression follows the unmodified native backend.
 memset(&stream,0,sizeof(stream));CHECK(init(&stream,6,"1.2.3",sizeof(stream))==0);stream.next_in=raw;stream.avail_in=sizeof(raw);stream.next_out=compressed;stream.avail_out=sizeof(compressed);CHECK(deflate(&stream,4)==1);unsigned nativeLength=stream.total_out;CHECK(finish(&stream)==0);
 memset(&load,0,sizeof(load));CHECK(infInit(&load,"1.2.3",sizeof(load))==0);load.next_in=compressed;load.avail_in=nativeLength;load.next_out=restored;load.avail_out=sizeof(restored);CHECK(inflate(&load,4)==1);CHECK(load.total_out==sizeof(raw)&&memcmp(restored,raw,sizeof(raw))==0);CHECK(infEnd(&load)==0);
 // Cross the old 64 MiB boundary through the actual x86 codec.
 s->state=0;CHECK(begin(tag,305));memset(&stream,0,sizeof(stream));CHECK(init(&stream,6,"1.2.3",sizeof(stream))==0);
 unsigned char*large=(unsigned char*)VirtualAlloc(0,1024*1024,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE);CHECK(large);memset(large,0x5a,1024*1024);
 for(int chunk=0;chunk<80;++chunk){stream.next_in=large;stream.avail_in=1024*1024;stream.next_out=compressed;stream.avail_out=sizeof(compressed);CHECK(deflate(&stream,0)==0);}
 CHECK(finish(&stream)==0&&end()&&s->length==80*1024*1024&&s->state==2);CHECK(*((unsigned char*)s+64+80*1024*1024-1)==0x5a);VirtualFree(large,0,MEM_RELEASE);
 s->state=0;s->magic=0;CHECK(!begin(tag,304));s->magic=0x31575243;CHECK(begin(tag,304));CHECK(!end()&&s->state==4&&!active());
 UnmapViewOfFile(s);CloseHandle(mapping);FreeLibrary(codec);
 puts("PASS actual x86 codec: multi-chunk capture, busy/invalid/incomplete handling, exact shared-memory load consumption and ordinary native compression fallback");return 0;
}
'''.replace('@@ENGINE@@',args.engine.resolve().as_posix())
compile_and_run(fixture,'ContinuousCodec',architecture='x86')
