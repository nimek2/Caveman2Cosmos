"""Execute actual player table blocks and old/new readers with the native runner."""
from pathlib import Path
import re,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Test'))
from NativeRegression import compile_and_run
def block(s,start):
    p=s.index('{',start)+1;depth=1
    while depth:depth+=(s[p]=='{')-(s[p]=='}');p+=1
    return s[start:p]
def function(s,signature):return block(s,s.index(signature))
src=ROOT/'Sources'
old=subprocess.check_output(['git','show','723527413:Sources/CvPlayer.cpp'],cwd=ROOT).decode('latin1')
new=(src/'CvPlayer.cpp').read_text(encoding='latin1')
specs=[('TerrainYield','m_ppaaiTerrainYieldChange','TERRAINS','getNumTerrainInfos()',3),('BonusCommerce','m_ppiBonusCommerceModifier','BONUSES','getNumBonusInfos()',4),('SpecialistPercent','m_ppiSpecialistYieldPercentChanges','SPECIALISTS','getNumSpecialistInfos()',3),('SpecialistExtraYield','m_ppaaiSpecialistExtraYield','SPECIALISTS','getNumSpecialistInfos()',3),('ImprovementYield','m_ppaaiImprovementYieldChange','IMPROVEMENTS','getNumImprovementInfos()',3),('SpecialistExtraCommerce','m_ppaaiSpecialistExtraCommerce','SPECIALISTS','getNumSpecialistInfos()',4)]
members=[(member,enum,accessor,columns)for flag,member,enum,accessor,columns in specs]
members.insert(3,('m_ppiSpecialistCommercePercentChanges','SPECIALISTS','getNumSpecialistInfos()',4))
def chunks(text,kind,optimized):
    text=function(text,'void CvPlayer::'+kind+'(FDataStreamBase* pStream)')
    result=[]
    if optimized:
        start=text.index('int omittedDefaultTables=0;')
        end=block(text,text.index('if(wrapper.usesDefaultPlayerTables())',start))
        at=text.index(end,start)+len(end);result.append(text[start:at])
    for flag,member,enum,_,_ in specs:
        if optimized:
            start=text.index('if(!(omittedDefaultTables & SaveLoadDefaults::'+flag+'))')
            result.append(block(text,start))
        else:
            candidates=[block(text,m.start())for m in re.finditer(r'for \([^\n]*\)',text)if text[m.end():].lstrip().startswith('{')]
            candidates=[b for b in candidates if member in b]
            assert len(candidates)==1,(kind,member,len(candidates));result.append(candidates[0])
    return '\n'.join(result)
cpp=r'''
#include <cassert>
#include <cstdio>
#include <string>
#include "SaveLoadDefaults.h"
namespace RuntimeProfile{void count(const char*,const char*){}}
enum{REMAPPED_CLASS_TYPE_TERRAINS,REMAPPED_CLASS_TYPE_BONUSES,REMAPPED_CLASS_TYPE_SPECIALISTS,REMAPPED_CLASS_TYPE_IMPROVEMENTS,NUM_YIELD_TYPES=3,NUM_COMMERCE_TYPES=4,SAVE_VALUE_TYPE_INT_ARRAY};
struct Globals{
 int counts[4];Globals(){counts[0]=4;counts[1]=9;counts[2]=5;counts[3]=7;}
 int getNumTerrainInfos()const{return counts[0];}int getNumBonusInfos()const{return counts[1];}int getNumSpecialistInfos()const{return counts[2];}int getNumImprovementInfos()const{return counts[3];}
}GC;
struct Record{std::string name;std::vector<int>values;Record(const char*n,int c,const int*p):name(n),values(p,p+c){}};
std::string nameOf(const char*n){std::string s(n);return s.substr(0,s.find('['));}
struct Wrapper{
 bool modern;size_t cursor;std::vector<Record>records;std::vector<int>maps[4];
 Wrapper(bool m):modern(m),cursor(0){for(int t=0;t<4;++t)for(int i=0;i<GC.counts[t];++i)maps[t].push_back(i);}
 bool usesDefaultPlayerTables()const{return modern;}
 int getNumClassEnumValues(int t)const{return maps[t].size();}
 int getNewClassEnumValue(int t,int i,bool)const{return maps[t].at(i);}
 void writeInt(const char*n,int v){records.push_back(Record(n,1,&v));}
 void readInt(const char*n,int*p){if(cursor>=records.size()||records[cursor].name!=n)throw std::invalid_argument("missing scalar");*p=records[cursor++].values.at(0);}
 void writeArray(const char*n,int c,const int*p){std::string key=nameOf(n);records.push_back(Record(key.c_str(),c,p));}
 void readArray(const char*n,int c,int*p){assert(cursor<records.size());Record&r=records[cursor++];assert(r.name==nameOf(n)&&r.values.size()==c);std::copy(r.values.begin(),r.values.end(),p);}
 void skip(const char*n){assert(cursor<records.size()&&records[cursor].name==nameOf(n));++cursor;}
};
#define WRAPPER_WRITE_DECORATED(w,cl,v,n) (w).writeInt(n,v)
#define WRAPPER_READ_DECORATED(w,cl,v,n) (w).readInt(n,v)
#define WRAPPER_WRITE_ARRAY(w,cl,c,v) (w).writeArray(#v,c,v)
#define WRAPPER_READ_ARRAY(w,cl,c,v) (w).readArray(#v,c,v)
#define WRAPPER_SKIP_ELEMENT(w,cl,v,t) (w).skip(#v)
struct Player{
'''
for member,enum,accessor,cols in members:cpp+='int** '+member+';\n'
cpp+='Player(){\n'
for member,enum,accessor,cols in members:cpp+=f'{member}=new int*[GC.{accessor}];for(int i=0;i<GC.{accessor};++i){member}[i]=new int[{cols}]();\n'
cpp+='}\nstd::vector<int>snapshot(){std::vector<int>v;\n'
for member,enum,accessor,cols in members:cpp+=f'for(int i=0;i<GC.{accessor};++i)for(int j=0;j<{cols};++j)v.push_back({member}[i][j]);\n'
cpp+='return v;}\nvoid seed(int mode){\n'
for idx,(member,enum,accessor,cols)in enumerate(members):cpp+=f'if(mode==2 || (mode==1 && {idx}%2)) {member}[1][0]={idx+1}*(mode==1?-3:5);\n'
cpp+='}\n'
for name,text in [('readOld',chunks(old,'read',False)),('readNew',chunks(new,'read',True)),('writeOld',chunks(old,'write',False)),('writeNew',chunks(new,'write',True))]:cpp+='void '+name+'(Wrapper&wrapper){int iI;\n'+text+'\n}\n'
cpp+='};\nint main(){\n'
cpp+=r'''
 for(int mode=0;mode<3;++mode)for(int changed=0;changed<2;++changed){
  GC=Globals();Player saved;saved.seed(mode);Wrapper legacy(false),modern(true);saved.writeOld(legacy);saved.writeNew(modern);
  if(mode==0){assert(modern.records.size()==1&&modern.records[0].values[0]==63);assert(legacy.records.size()>20);}
  Wrapper copied=legacy;Player oldFormat;oldFormat.readNew(copied);assert(copied.cursor==copied.records.size()&&oldFormat.snapshot()==saved.snapshot());
  Wrapper a=legacy,b=modern;
  if(changed){
   for(int t=0;t<4;++t){int n=GC.counts[t];GC.counts[t]+=1;for(int i=0;i<n;++i){a.maps[t][i]=b.maps[t][i]=(i==2?-1:n-1-i);}}
  }
  Player baseline,candidate;baseline.readOld(a);candidate.readNew(b);assert(a.cursor==a.records.size()&&b.cursor==b.records.size());assert(baseline.snapshot()==candidate.snapshot());
 }
 for(int mask=-1;mask<=128;++mask){bool thrown=false;try{SaveLoadDefaults::validateMask(mask);}catch(const std::invalid_argument&){thrown=true;}assert(thrown==(mask<0||mask>63));}
 GC=Globals();Wrapper missing(true);Player p;bool thrown=false;try{p.readNew(missing);}catch(const std::invalid_argument&){thrown=true;}assert(thrown);
 puts("PASS actual V5 player block omission: zero/negative/mixed deltas, old records, reordered/removed/new XML classes, paired tables and invalid masks");
}
'''
compile_and_run(cpp,'SaveDefaultBlocks')
oldunit=subprocess.check_output(['git','show','723527413:Sources/CvUnit.cpp'],cwd=ROOT).decode('latin1')
newunit=(src/'CvUnit.cpp').read_text(encoding='latin1')
start=oldunit.index('\t// Read compressed data format\n\tfor (int iI = 0; iI < GC.getNumPromotionInfos(); iI++)',oldunit.index('void CvUnit::read('))
end=oldunit.index('\n\tdo\n\t{\n\t\tiI = -1;\n\t\tWRAPPER_READ_DECORATED(wrapper, "CvUnit", &iI, "hasTerrainInfo");',start)
legacy=oldunit[start:end]
start=newunit.index('if(SaveLoadDefaults::options().promotions)',newunit.index('void CvUnit::read('));end=newunit.index('\n\tdo\n\t{\n\t\tiI = -1;\n\t\tWRAPPER_READ_DECORATED(wrapper, "CvUnit", &iI, "hasTerrainInfo");',start)
optimized=newunit[start:end]
cpp=r'''
#include <cassert>
#include <cstdio>
#include <string>
#include "SaveLoadDefaults.h"
namespace RuntimeProfile{void count(const char*,const char*){}}
typedef int PromotionTypes;
enum{NO_PROMOTION=-1,NO_PROMOTIONLINE=-1,REMAPPED_CLASS_TYPE_PROMOTIONS=0};
struct CvPromotionInfo{
 int line,priority;bool remove,equipment,status,affliction;
 int getPromotionLine()const{return line;}int getLinePriority()const{return priority;}
 bool isRemoveAfterSet()const{return remove;}bool isEquipment()const{return equipment;}bool isStatus()const{return status;}bool isAffliction()const{return affliction;}
};
struct Globals{std::vector<CvPromotionInfo>infos;int getNumPromotionInfos()const{return infos.size();}const CvPromotionInfo&getPromotionInfo(int i)const{return infos.at(i);}}GC;
bool g_pabTempHasPromotion[512];
struct Wrapper{std::vector<int>values,remap;size_t cursor;Wrapper():cursor(0){}void read(int*p){*p=values.at(cursor++);}int getNewClassEnumValue(int,int i,bool){return remap.at(i);}};
#define WRAPPER_READ_DECORATED(w,cl,p,n) (w).read(p)
struct KeyInfo{bool m_bHasPromotion;KeyInfo():m_bHasPromotion(false){}};
struct Unit{std::map<int,KeyInfo>flags;KeyInfo*findOrCreatePromotionKeyedInfo(int i){return &flags[i];}
 void oldRead(Wrapper&wrapper){int iI;
'''+legacy+r'''
 }
 void newRead(Wrapper&wrapper){int iI;SaveLoadDefaults::PromotionScope promotionReadScope;
'''+optimized+r'''
 }
 std::vector<int>snapshot(){std::vector<int>r;for(std::map<int,KeyInfo>::iterator i=flags.begin();i!=flags.end();++i)if(i->second.m_bHasPromotion)r.push_back(i->first);return r;}
};
unsigned seed=1;unsigned randomValue(){seed=seed*1664525u+1013904223u;return seed;}
int main(){
 {SaveLoadDefaults::PromotionScope batch(true);GC.infos.clear();CvPromotionInfo p;p.line=1;p.priority=5;p.remove=true;p.equipment=p.status=p.affliction=false;GC.infos.push_back(p);p.priority=1;p.equipment=true;GC.infos.push_back(p);Wrapper a;a.remap.push_back(0);a.values.push_back(0);a.values.push_back(0);a.values.push_back(-1);Wrapper b=a;Unit before,after;before.oldRead(a);after.newRead(b);assert(before.snapshot()==after.snapshot()&&after.snapshot().size()==1);}
 for(int player=0;player<60;++player){
  SaveLoadDefaults::PromotionScope batch(true);GC.infos.clear();
  for(int i=0;i<40;++i){CvPromotionInfo p;p.line=int(randomValue()%8)-1;p.priority=int(randomValue()%11)-5;p.remove=(randomValue()>>4)%2;p.equipment=(randomValue()>>7)%2;p.status=(randomValue()>>10)%2;p.affliction=(randomValue()>>13)%2;GC.infos.push_back(p);}
  for(int unit=0;unit<15;++unit){Wrapper a;for(int i=0;i<45;++i)a.remap.push_back(i%9==0?-1:(i*7)%40);for(int i=0;i<unit;++i)a.values.push_back(randomValue()%45);a.values.push_back(-1);Wrapper b=a;Unit baseline,candidate;baseline.oldRead(a);candidate.newRead(b);assert(a.cursor==a.values.size()&&b.cursor==b.values.size());assert(baseline.snapshot()==candidate.snapshot());}
 }
 {SaveLoadDefaults::PromotionScope first(true);first.cache().built=true;{SaveLoadDefaults::PromotionScope child;assert(&child.cache()==&first);}assert(first.cache().built);{SaveLoadDefaults::PromotionScope second(true);assert(!second.cache().built);}assert(first.cache().built);}
 puts("PASS actual old/new promotion readers: 900 units, missing/remapped/duplicate IDs, priorities, removeAfterSet, equipment/status/affliction and scoped XML cache lifetime");
}
'''
for afflictions in [False,True]:compile_and_run(('#define OUTBREAKS_AND_AFFLICTIONS\n'if afflictions else'')+cpp,'SaveDefaultsPromotions'+str(int(afflictions)))
plot=(src/'CvPlot.cpp').read_text(encoding='latin1');reset=function(plot,'void CvPlot::reset(int iX, int iY, bool bConstructorCall)')
assert reset.count('bConstructorCall')==1 # Both calls previously use exactly the same initialization body.
assert 'read(pStream,sharedFoundValues,false);'in plot
assert 'if(!freshlyConstructed || !SaveLoadDefaults::options().freshPlots)reset();'in plot
assert (src/'CvMap.cpp').read_text(encoding='latin1').count('m_pMapPlots[iI].read(pStream, hasSharedFoundValues ? m_sharedFoundValues : NULL, true);')==1
print('PASS fresh-allocation shortcut has one explicit owner and retains existing-object reset; actual game round-trip still required')
