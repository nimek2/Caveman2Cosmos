"""Execute production auto-save routing and safe Fluid completion dispatch."""
from NativeRegression import ROOT, function, compile_and_run
source=(ROOT/'Sources/WorldTurnEngineBridge.inl').read_text()
helper=function(source,'static void automaticSave(')
request=function(source,'void requestAutoSave(')
fixture=r'''
#include <cstdio>
#include <cstring>
#define CHECK(x) do{if(!(x)){printf("FAIL %d %s\n",__LINE__,#x);return 1;}}while(0)
struct Call{bool afterWorldPublication;Call():afterWorldPublication(false){}virtual ~Call(){}virtual void execute()=0;};
struct CvDLLEngineIFaceBase {int saves;bool initial;CvDLLEngineIFaceBase():saves(0),initial(false){}void AutoSave(bool b){++saves;initial=b;}};
struct CyArgsList {bool value;void add(bool b){value=b;}void* makeFunctionArgs(){return &value;}};
struct CvDLLPythonIFaceBase {bool initialized,available;int handled,calls;bool initial;
 CvDLLPythonIFaceBase():initialized(true),available(true),handled(1),calls(0),initial(false){}
 bool isInitialized(){return initialized;}
 bool callFunction(const char* module,const char* fn,void* args,long* result){if(strcmp(module,"CvAppInterface")||strcmp(fn,"backgroundAutoSave"))return false;++calls;initial=*(bool*)args;*result=handled;return available;}};
struct Utility {CvDLLPythonIFaceBase python;CvDLLEngineIFaceBase engine;CvDLLPythonIFaceBase* getPythonIFace(){return &python;}CvDLLEngineIFaceBase* getEngineIFace(){return &engine;}};
Utility utility;Utility* originalDll(){return &utility;}bool worker=false,fluid=false;Call* deferred=0;int dispatches=0;
bool onWorker(){return worker;}bool continuous(){return fluid;}void dispatch(Call& c,const char*){++dispatches;c.execute();}
bool deferCompletion(Call* c,const char*){deferred=c;return true;}
@@HELPER@@
@@REQUEST@@
int main(){
 requestAutoSave(true);CHECK(utility.python.calls==1&&utility.python.initial&&utility.engine.saves==0&&dispatches==1);
 utility.python.handled=0;requestAutoSave(false);CHECK(utility.engine.saves==1&&!utility.engine.initial);
 utility.python.handled=1;utility.python.available=false;requestAutoSave(true);CHECK(utility.engine.saves==2&&utility.engine.initial);
 utility.python.available=true;utility.python.initialized=false;requestAutoSave(false);CHECK(utility.engine.saves==3);
 utility.python.initialized=true;worker=fluid=true;int old=utility.python.calls;requestAutoSave(false);
 CHECK(deferred&&deferred->afterWorldPublication&&utility.python.calls==old&&utility.engine.saves==3);worker=false;deferred->execute();delete deferred;deferred=0;
 CHECK(utility.python.calls==old+1&&utility.engine.saves==3);
 puts("PASS production initial/periodic autosave routing: before facade, main-thread dispatch, Fluid deferred publication, disabled/not-due handled and native error/multiplayer fallback");return 0;
}
'''.replace('@@HELPER@@',helper).replace('@@REQUEST@@',request)
compile_and_run(fixture,'BackgroundAutoSave')
