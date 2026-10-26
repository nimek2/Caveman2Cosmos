"""Execute the real promotion-help wrapper and its custom-description block."""
import subprocess
from NativeRegression import ROOT, function, compile_and_run

text = (ROOT / 'Sources/CvGameTextMgr.cpp').read_text(encoding='latin1')
# Compare unrelated help parsing with this standalone branch before the port,
# rather than routeRev's extra promotion-help fields.
before = subprocess.check_output(['git', 'show', 'dc512e4ec:Sources/CvGameTextMgr.cpp'], cwd=ROOT).decode('latin1')
parse = function(text, 'void CvGameTextMgr::parsePromotionHelpInternal(')
old_parse = function(before, 'void CvGameTextMgr::parsePromotionHelpInternal(')
start = parse.index("if (promo.getHelp()[0] != '\\0'")
old_start = old_parse.index("if (promo.getHelp()[0] != '\\0'")
comment = ('\t// Assigned stack promotions need only their concrete effects on hover.\n'
           '\t// Keep the general explanation in both Civilopedia entry paths.\n\t')
assert parse[:start].replace(', bool bCivilopediaBodyText)', ')').replace(comment, '\t') == old_parse[:old_start]
narrative = function(parse[start:], "if (promo.getHelp()[0] != '\\0'")
for signature in ('bool CvGameTextMgr::buildPromotionString(',):
    assert function(text, signature) == function(before, signature)

fixture = r'''
#include <cassert>
#include <cstdio>
#include <string>
#define NEWLINE L"\n"
#define SETCOLR L""
#define ENDCOLR L""
#define TEXT_COLOR(x) 0
typedef int PromotionTypes;
const int NO_PROMOTION=-1,NO_TECH=-1;
struct CvWString:std::wstring{
 CvWString(){}CvWString(const char*s){while(*s)push_back(*s++);}
 void Format(const wchar_t*,int,const wchar_t*name){assign(name);}
};
struct CvWStringBuffer{std::wstring value;void append(const std::wstring&s){value+=s;}void append(const wchar_t*s){value+=s;}};
struct CvUnit{bool overridden;bool isPromotionOverriden(int)const{return overridden;}};
struct Promotion{int kind,tech;const wchar_t*getDescription()const{return L"[name]";}
 int getStackSupportKind()const{return kind;}int getTechPrereq()const{return tech;}
 const wchar_t*getHelp()const{return L"[general explanation]";}};
struct Tech{const char*getType()const{return "TECH_ARCHERY";}const wchar_t*getTextKeyWide()const{return L"Archery";}};
struct Globals{bool pedia;int techReads;Promotion promotion;Tech tech;
 bool getIsInPedia()const{return pedia;}const Promotion&getPromotionInfo(int)const{return promotion;}
 const Tech&getTechInfo(int){++techReads;return tech;}} GC;
typedef Promotion CvPromotionInfo;
struct Interface{CvUnit*selected;CvUnit*getHeadSelectedUnit()const{return selected;}};
struct DLL{Interface iface;Interface*getInterfaceIFace(){return &iface;}
 std::wstring getText(const char*,const wchar_t*,const wchar_t*){return L"[requires Archery]";}} dll;
DLL*gDLL=&dll;
void appendNarrative(CvWStringBuffer&szBuffer,const Promotion&promo,const wchar_t*pcNewline,bool bCivilopediaBodyText){NARRATIVE}
struct CvGameTextMgr{
 void setPromotionHelp(CvWStringBuffer&,PromotionTypes,bool);
 void parsePromotionHelpInternal(CvWStringBuffer&b,int,const wchar_t*n,bool,bool details=false){
  b.append(L"[concrete effects]");appendNarrative(b,GC.promotion,n,details);
 }
};
'''.replace('NARRATIVE', narrative)
fixture += function(text, 'void CvGameTextMgr::setPromotionHelp(')
fixture += r'''
int main(){int cases=0;CvGameTextMgr mgr;CvUnit unit;
 for(int repeat=0;repeat<100;++repeat)for(int kind=0;kind<=2;++kind)
 for(int tech=-1;tech<=0;++tech)for(int pedia=0;pedia<2;++pedia)
 for(int body=0;body<2;++body)for(int selected=0;selected<2;++selected)
 for(int overridden=0;overridden<2;++overridden){
  GC.pedia=pedia!=0;GC.promotion.kind=kind;GC.promotion.tech=tech;GC.techReads=0;
  unit.overridden=overridden!=0;dll.iface.selected=selected?&unit:NULL;
  CvWStringBuffer b;mgr.setPromotionHelp(b,0,body!=0);
  bool shown=pedia||!selected||!overridden;bool details=pedia||body;
  assert((b.value.find(L"[concrete effects]")!=std::wstring::npos)==shown);
  assert((b.value.find(L"[general explanation]")!=std::wstring::npos)==(shown&&(kind==0||details)));
  assert((b.value.find(L"[requires Archery]")!=std::wstring::npos)==(shown&&details&&kind==1&&tech!=-1));
  assert((b.value.find(L"[name]")!=std::wstring::npos)==(shown&&!body));
  if(!details)assert(GC.techReads==0);
  CvWStringBuffer invalid;mgr.setPromotionHelp(invalid,NO_PROMOTION,body!=0);assert(invalid.value.empty());
  ++cases;
 }
 puts("PASS concrete effect parser and technology-discovery listing unchanged");
 printf("PASS %d actual tooltip wrapper/description cases: effects-only stack/Overcrowded hovers, no hover tech lookup, explicit/global Pedia detail, normal-promotion descriptions, override filtering and invalid IDs\n",cases);
}
'''
compile_and_run(fixture, 'stack_promotion_tooltip')
