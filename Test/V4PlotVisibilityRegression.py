"""Run the actual V4 visibility writer against the old non-null reader contract."""
import subprocess
from NativeRegression import ROOT,function,compile_and_run
source=(ROOT/'Sources/CvPlot.cpp').read_text()
start=source.index('\telse\n\t{\n\t\t// V4 readers access this array unconditionally.')
end=source.index('\n\t}',start)+len('\n\t}')
body=source[start+len('\telse\n'):end]
old=subprocess.check_output(['git','show','4dd5dfba352e0a927f5971559801f6adab45a9d2:Sources/CvPlot.cpp'],cwd=ROOT).decode('latin1')
getter=function(old,'int CvPlot::getVisibilityCount(TeamTypes eTeam) const')
cpp=r'''
#include <cstdio>
#include "PlotSparseCounts.h"
#include <vector>
#include <cstring>
#define CHECK(x) do{if(!(x)){printf("FAIL %d %s\n",__LINE__,#x);return 1;}}while(0)
#define FASSERT_BOUNDS(a,b,c) ((void)0)
enum{MAX_TEAMS=51};typedef int TeamTypes;
struct Wrapper{char count;std::vector<short> values;void array(int n,const short*p,const char*label){if(strcmp(label,"m_aiVisibilityCount"))throw 1;values.assign(p,p+n);}};
#define WRAPPER_WRITE_DECORATED(w,c,value,name) (w).count=value
#define WRAPPER_WRITE_ARRAY_DECORATED(w,c,n,p,name) (w).array(n,p,name)
struct CurrentPlot{PlotSparseCounts<MAX_TEAMS> m_aiVisibilityCount;void writeLegacy(Wrapper& wrapper)@@BODY@@};
struct CvPlot{short* m_aiVisibilityCount;
 int getVisibilityCount(TeamTypes eTeam) const;
};
@@GETTER@@
int main(){
 short zeros[MAX_TEAMS]={0},mixed[MAX_TEAMS]={0};mixed[0]=3;mixed[MAX_TEAMS-1]=12;
 short* inputs[]={0,zeros,mixed};
 for(int mode=0;mode<3;++mode){CurrentPlot plot;if(inputs[mode])plot.m_aiVisibilityCount.assign(inputs[mode]);Wrapper wrapper;plot.writeLegacy(wrapper);
  CHECK(wrapper.count==MAX_TEAMS&&wrapper.values.size()==MAX_TEAMS);
  CvPlot legacy;legacy.m_aiVisibilityCount=new short[wrapper.count];
  for(int t=0;t<MAX_TEAMS;++t)legacy.m_aiVisibilityCount[t]=wrapper.values[t];
  for(int t=0;t<MAX_TEAMS;++t)CHECK(legacy.getVisibilityCount(t)==(inputs[mode]?inputs[mode][t]:0));
  delete[] legacy.m_aiVisibilityCount;
 }
 puts("PASS actual V4 visibility writer and old mandatory-array getter: empty storage, all-zero input, mixed counts, exact legacy tag and all 51 teams");
}
'''.replace('@@BODY@@',body).replace('@@GETTER@@',getter)
compile_and_run(cpp,'V4PlotVisibility')
# V4 must also retain the dense seven unit-combat fields; tagged alone does
# not imply that a file's declared save version supports sparse combat.
unit=function((ROOT/'Sources/CvUnit.cpp').read_text(),'void CvUnit::write(FDataStreamBase* pStream)')
marker='const int modifierCount = CvTaggedSaveFormatWrapper::UNIT_COMBAT_MODIFIER_DEFAULT_COUNT;'
at=unit.index(marker)
assert unit[at-80:at].endswith('if (wrapper.usesPackedSaveRecords())\n\t{\n\t\t')
