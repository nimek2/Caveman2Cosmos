"""Actual assault selector: empty forts need a real capture or visible victim."""
from NativeRegression import ROOT,compile_and_run
ns={}
s=(ROOT/'Test/CityAttackCapabilityRegression.py').read_text()
exec(compile(s[:s.index("compile_and_run(fixture,")],str(ROOT/'Test/CityAttackCapabilityRegression.py'),'exec'),ns)
f=ns['fixture']
f=f.replace('struct Player{bool isAnimal()const{return false;}}player;', 'bool fortMode=false,victim=true,animalOwner=false;struct Player{bool isAnimal()const{return animalOwner;}}player;')
f=f.replace('bool attacker,movable;int mask,checks;','bool attacker,movable;int captureMask;int mask,checks;')
f=f.replace('CvUnit():attacker(false),','CvUnit():captureMask(0),attacker(false),')
for method,bit in [('isNoCapture',1),('isHiddenNationality',2),('isBlendIntoCity',4),('isCargo',8)]:
 f=f.replace('bool '+method+'()const{return false;}','bool '+method+'()const{return (captureMask&'+str(bit)+')!=0;}')
f=f.replace('bool canCoexistWithTeamOnPlot(int,const CvPlot&)const{return false;}','bool canCoexistWithTeamOnPlot(int,const CvPlot&)const{return (captureMask&16)!=0;}')
f=f.replace('isVisiblePotentialEnemyDefender(const CvUnit*)const{return true;}','isVisiblePotentialEnemyDefender(const CvUnit*)const{return victim;}')
f=f.replace('bool isCity(bool=false)const{return cityPlot;}CvCity* getPlotCity()const{return &city;}','bool isCity(bool improvements=false)const{return cityPlot&&(!fortMode||improvements);}CvCity* getPlotCity()const{return fortMode?NULL:&city;}')
f=f.replace('const CvPlot* endpoint;','const CvPlot* endpoint;const CvPlot* origin;')
f=f.replace('endpoint(&home){','endpoint(&home),origin(&home){')
f=f.replace('CvPlot* plot()const{return &home;}bool atPlot(const CvPlot* p)const{return p==&home;}','CvPlot* plot()const{return const_cast<CvPlot*>(origin);}bool atPlot(const CvPlot* p)const{return p==origin;}')
needle=' printf("PASS actual complete city-attack selector:'
assert needle in f
f=f.replace(needle,r'''
 fortMode=true;
 for(int bits=0;bits<128;++bits){
  CvUnitAI gun;gun.attacker=gun.movable=true;gun.mask=3;gun.captureMask=bits&31;
  victim=(bits&32)!=0;animalOwner=(bits&64)!=0;
  gun.army.members.push_back(&gun);
  home.neighbors.clear();home.neighbors.push_back(&plots[0]);home.neighbors.push_back(&plots[1]);
  for(int i=0;i<2;++i){plots[i].id=i;plots[i].odds=100;plots[i].valid=plots[i].enemy=plots[i].cityPlot=plots[i].reachable=plots[i].safe=true;plots[i].neighbors=home.neighbors;}
  gun.origin=&plots[0];const bool productive=victim||(!gun.captureMask&&!animalOwner);
  bool accepted=gun.AI_cityAttack(1,55,false);assert(accepted==productive);
  if(!productive){assert(gun.paths==0&&gun.army.orders==0);}
  // A mixed army can use its capturing member, even with a criminal head.
  if(!animalOwner){CvUnit capturer;capturer.attacker=capturer.movable=true;capturer.mask=3;gun.army.members.push_back(&capturer);assert(gun.AI_cityAttack(1,55,false));}
 }
 // The observed hidden/no-capture Gunfighter no longer shuttles empty posts.
 CvUnitAI raider;raider.attacker=raider.movable=true;raider.mask=3;raider.captureMask=3;
 raider.army.members.push_back(&raider);raider.origin=&plots[0];victim=animalOwner=false;
 for(int i=0;i<6;++i)assert(!raider.AI_cityAttack(1,55,false));
 assert(raider.paths==0&&raider.army.orders==0);
 printf("PASS empty-fort outcome matrix, hidden/NoCapture/cargo/coexist/animal restrictions, visible defenders, mixed capturing groups; 6 repeated Gunfighter decisions issue no assault order.\n");
'''+needle,1)
compile_and_run(f,'empty_fort_assault')
