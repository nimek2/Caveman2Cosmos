"""Execute the actual InitCore writer setup for V4/V5 and live BUG toggles."""
import re
from NativeRegression import ROOT, function, compile_and_run

source=(ROOT/'Sources/CvInitCore.cpp').read_text()
policy=function(source,'static bool useV5SaveFormat()')
setup=source[source.index('void CvInitCore::write(FDataStreamBase* pStream)'):]
setup=setup[:setup.index('// record the asset checksum')]
setup+='}\n'
constants='\n'.join(line for line in source.splitlines() if line.startswith(('#define GAME_SAVE_UI_FLAG_VALUE_', '#define\tGAME_SAVE_UI_FLAG_VALUE_', '#define BUG_DLL_SAVE_FORMAT','static const int DENSE_UNIT_COMBAT_SAVE_FORMAT_VERSION')))
version=re.search(r'^#define SAVE_FORMAT_VERSION[^\n]*', (ROOT/'Sources/CvDefines.h').read_text(),re.M).group(0)
fixture=r'''
#include <cstdio>
#include <cstring>
#include <vector>
#define CHECK(x) do{if(!(x)){printf("FAIL %d %s\n",__LINE__,#x);return 1;}}while(0)
typedef unsigned uint;typedef unsigned uint32_t;
@@CONSTANTS@@
@@VERSION@@
bool initialized=false,enabled=false;int queries=0;bool defaultUsed=false;
bool getBugOptionBOOL(const char* id,bool fallback){++queries;defaultUsed=fallback;return !strcmp(id,"AutoSave__UseV5Format")&&(initialized?enabled:fallback);}
@@POLICY@@
struct FDataStreamBase{unsigned flags;void Write(unsigned f){flags=f;}};
enum{VIEWPORT_ACTION_STATE_SAVING};
struct Viewport{void setActionState(int){}};
struct Game{void processGreatWall(bool){}};
struct Globals{Game game;Viewport viewport;void clearSigns(){}Game& getGame(){return game;}Viewport* getCurrentViewport(){return &viewport;}}GC;
struct CvTaggedSaveFormatWrapper{
 bool tagged,packed,tables;int version,arrays;int defaults[10];
 enum{UNIT_COMBAT_MODIFIER_DEFAULT_COUNT=10,SPARSE_DEFAULT_COUNT=10};
 CvTaggedSaveFormatWrapper():tagged(false),packed(false),tables(false),version(0),arrays(0){}
 static CvTaggedSaveFormatWrapper& getSaveFormatWrapper(){static CvTaggedSaveFormatWrapper value;return value;}
 void reset(bool t){tagged=t;packed=tables=false;arrays=0;}
 void AttachToStream(FDataStreamBase*){}
 void setPackedSaveFormat(bool p){packed=p;}void setDefaultPlayerTables(bool t){tables=t;}
 bool usesSparseArrays(){return packed;}int* unitCombatModifierDefaults(){return defaults;}int* sparseDefaults(){return defaults;}
};
struct CvUnit{static void getCombatModifierSaveDefaults(int*){}};
struct CvInitCore{void write(FDataStreamBase*);};
#define WRAPPER_WRITE_OBJECT_START(w) ((void)0)
#define WRAPPER_WRITE_DECORATED(w,c,value,name) (w).version=value
#define WRAPPER_WRITE_ARRAY_DECORATED(w,c,count,values,name) (++(w).arrays)
@@SETUP@@
int main(){
 CvInitCore core;FDataStreamBase stream;CvTaggedSaveFormatWrapper& w=CvTaggedSaveFormatWrapper::getSaveFormatWrapper();
 for(int step=0;step<5;++step){
  initialized=step!=0;enabled=step==1||step==3;
  w.packed=w.tables=true;core.write(&stream);
  bool packed=initialized&&enabled;
  CHECK(defaultUsed==false&&queries==step+1&&w.tagged);
  CHECK(w.packed==packed&&w.tables==packed&&w.version==(packed?5:4));
  CHECK(w.arrays==(packed?2:0));
  CHECK(stream.flags==(BUG_DLL_SAVE_FORMAT|GAME_SAVE_UI_FLAG_VALUE_TAGGED_FORMAT|(packed?GAME_SAVE_UI_FLAG_VALUE_PACKED_FORMAT|GAME_SAVE_UI_FLAG_VALUE_DEFAULT_PLAYER_TABLES:0)));
 }
 puts("PASS actual InitCore writer: opt-in V5, V4 default before BUG initialization, V4/V5/V4 toggling, format flags/default tables and array layout reset per save");
}
'''.replace('@@CONSTANTS@@',constants).replace('@@VERSION@@',version).replace('@@POLICY@@',policy).replace('@@SETUP@@',setup)
compile_and_run(fixture,'SaveFormatOption')
# Reading remains driven by the file, not by the writer preference.
reader=function(source,'void CvInitCore::read(FDataStreamBase* pStream)')
assert 'useV5SaveFormat' not in reader and 'UseV5Format' not in reader
assert 'releasePackedFormat' in reader and 'DENSE_UNIT_COMBAT_SAVE_FORMAT_VERSION' in reader
