"""Execute actual save wrapper: normal saves unchanged; diagnostic whitelist only."""
from NativeRegression import ROOT,function,compile_and_run
actual=function((ROOT/'Sources/CyGame.cpp').read_text(),'void CyGame::saveGame(')
prefix=r'''
#include <string>
#include <algorithm>
#include <cstdlib>
#include <cstdio>
#include <cstdarg>
#include <cassert>
#include <io.h>
#define C2C_PERFORMANCE_PORT_TEST
struct CvString:std::string{
 CvString(const char*s):std::string(s){}
 static CvString format(const char*fmt,...){char b[2048];va_list a;va_start(a,fmt);_vsnprintf(b,sizeof(b),fmt,a);va_end(a);return CvString(b);}
};
bool diagnostic=false;
namespace PerformancePortTest {bool active(){return diagnostic;}}
enum{SAVEGAME_NORMAL=0};
struct Game{int turn;bool network;Game():turn(788),network(false){}int getGameTurn()const{return turn;}bool isNetworkMultiPlayer()const{return network;}};
struct Engine{int saved,autos;std::string name;Engine():saved(0),autos(0){}void AutoSave(bool){++autos;}void SaveGame(CvString&s,int kind){assert(kind==SAVEGAME_NORMAL);++saved;name=s;}};
struct DLL{Engine engine;Engine*getEngineIFace(){return &engine;}}dll,*gDLL=&dll;
struct CyGame{Game m_pGame;void saveGame(std::string fileName)const;};
'''
body=r'''
int main(){CyGame game;_putenv("C2C_AI_BENCH_OUTPUT=.");
 game.saveGame("");assert(dll.engine.autos==1);
 game.saveGame("player-save.CivBeyondSwordSave");assert(dll.engine.saved==1);
 diagnostic=true;game.saveGame("");game.saveGame("player-save.CivBeyondSwordSave");
 assert(dll.engine.saved==1&&dll.engine.autos==1);
 const char* checkpoint="./BenchmarkCheckpoint_T788.CivBeyondSwordSave";
 assert(::_access(checkpoint,0)!=0);
 game.saveGame(checkpoint);assert(dll.engine.saved==2&&dll.engine.name==checkpoint);
 game.saveGame(".\\BenchmarkCheckpoint_T788.CivBeyondSwordSave");assert(dll.engine.saved==3);
 game.saveGame("../BenchmarkCheckpoint_T788.CivBeyondSwordSave");
 game.saveGame("./BenchmarkCheckpoint_T787.CivBeyondSwordSave");assert(dll.engine.saved==3);
 game.m_pGame.network=true;game.saveGame(checkpoint);assert(dll.engine.saved==3);game.m_pGame.network=false;
 FILE*f=fopen(checkpoint,"wb");assert(f);fputs("keep",f);fclose(f);
 game.saveGame(checkpoint);assert(dll.engine.saved==3);
 f=fopen(checkpoint,"rb");assert(f);char data[5]={0};assert(fread(data,1,4,f)==4);fclose(f);assert(std::string(data)=="keep");
 assert(remove(checkpoint)==0);
 puts("PASS actual save wrapper: ordinary save/autosave preserved; diagnostic saves blocked except a new exact current-turn checkpoint in the owned output directory; traversal, wrong turn, multiplayer and existing-file overwrite rejected");
}
'''
compile_and_run(prefix+actual+body,'benchmark_checkpoint_guard')
