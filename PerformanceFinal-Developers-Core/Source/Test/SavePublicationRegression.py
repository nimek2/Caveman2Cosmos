"""Execute actual early/late completion functions and check the production boundary."""
from NativeRegression import ROOT,function,compile_and_run
s=(ROOT/'Sources/WorldTurnRuntime.inl').read_text()
early=s.index('executeCompletions(false);',s.index('else if(status==DONE)'))
messages=s.index('publishMessages();',early)
released=s.index('s.view.end(!s.cancel);',messages)
late=s.index('executeCompletions(true);',released)
complete=s.index('record();',late)
assert early<messages<released<late<complete
fixture=r'''
#include <vector>
#include <cstdio>
#include <stdexcept>
#define CHECK(x) do{if(!(x)){printf("FAIL %d %s\n",__LINE__,#x);return 1;}}while(0)
struct Call{bool afterWorldPublication;Call():afterWorldPublication(false){}virtual ~Call(){}virtual void execute()=0;};
struct State{std::vector<Call*> completion;};State state;State* active=&state;
int world=0,saved=-1,destroyed=0;
struct EngineCall:Call{~EngineCall(){++destroyed;}void execute(){world=1;}};
struct SaveCall:Call{SaveCall(){afterWorldPublication=true;}~SaveCall(){++destroyed;}void execute(){saved=world;}};
struct BadCall:Call{BadCall(){afterWorldPublication=true;}~BadCall(){++destroyed;}void execute(){throw std::runtime_error("injected");}};
@@EXEC@@
@@DISCARD@@
int main(){
 state.completion.push_back(new EngineCall);state.completion.push_back(new SaveCall);
 executeCompletions(false);CHECK(world==1&&saved==-1&&destroyed==1);
 world=2; // Main publication applies buffered orders to the completed world.
 executeCompletions(true);CHECK(saved==2&&destroyed==2);discardCompletions();CHECK(state.completion.empty());
 state.completion.push_back(new SaveCall);discardCompletions();CHECK(saved==2&&destroyed==3);
 state.completion.push_back(new BadCall);state.completion.push_back(new SaveCall);
 try{executeCompletions(true);CHECK(false);}catch(const std::runtime_error&){}
 discardCompletions();CHECK(state.completion.empty()&&destroyed==5);
 puts("PASS actual publication boundary: engine -> merged orders -> released view -> save -> COMPLETE; cancel/error cleanup");return 0;
}
'''.replace('@@EXEC@@',function(s,'void executeCompletions(')).replace('@@DISCARD@@',function(s,'void discardCompletions('))
compile_and_run(fixture,'SavePublication')
