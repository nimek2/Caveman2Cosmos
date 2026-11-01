bool CvUnit::canAcquirePromotion(int p,PromotionRequirements::flags f)const {
 return !isHasPromotion(p)&&DoctrinePromotions::allows(*this,p,(f&PromotionRequirements::ForFree)!=0,(f&PromotionRequirements::ForStatus)!=0,(f&PromotionRequirements::Battlefield)!=0);
}
int info(const char*s){int i=GC.getInfoTypeForString(s);assert(i>=0);return i;}
int promo(int s,int r){char name[160];sprintf(name,"PROMOTION_DOCTRINE_%s_%d",DoctrinePromotions::keys[s],r);return info(name);}
int schoolBuilding(int s){return info((std::string("BUILDING_DOCTRINE_")+DoctrinePromotions::keys[s]).c_str());}
CvCity ownCity(0),foreignCity(1);CvPlot ownPlot(&ownCity),foreignPlot(&foreignCity),field;
CvUnit soldier(int s){
 CvUnit u;u.location=&ownPlot;
 const char* classes[]={"RECON","MELEE","MOUNTED","WOODEN_SHIPS","MELEE","MOUNTED","WOODEN_SHIPS","ARCHER","GUN","GUN","WOODEN_SHIPS","SIEGE","GUN","TRACKED","DIESEL_SHIPS","GUN","SIEGE"};
 u.primaryCombat=info((std::string("UNITCOMBAT_")+classes[s]).c_str());
 if(s==3||s==6||s==10||s==14)u.domain=DOMAIN_SEA;
 if(s==16)u.combats.insert(info("UNITCOMBAT_SIEGE_GUNPOWDER"));
 if(s==5)u.combats.insert(info("UNITCOMBAT_ARMOR_HEAVY"));
 return u;
}
void reset(){StackPromotions::planningScores=0;GC.game.on=true;GC.game.final=true;for(int p=0;p<2;++p){players[p].schools.clear();players[p].available.clear();players[p].values.clear();players[p].valuations=0;players[p].towns.clear();players[p].troops.clear();players[p].defence=0;}}
namespace DoctrinePromotions {
int runTests(){
 for(int s=0;s<COUNT;++s){
  for(int r=0;r<RANKS;++r){char name[160];sprintf(name,"PROMOTION_DOCTRINE_%s_%d",keys[s],r);GC.info(GC.promos,name);}
  GC.info(GC.buildings,std::string("BUILDING_DOCTRINE_")+keys[s]);
 }
 GC.info(GC.promos,"PROMOTION_COMBAT1");
 const char*combats[]={"RECON","MELEE","MOUNTED","WOODEN_SHIPS","ARCHER","GUN","SIEGE","TRACKED","WHEELED","DIESEL_SHIPS","ARMOR_MEDIUM","ARMOR_HEAVY","WEAPON_DIST_SHORTBOW","WEAPON_DIST_LONGBOW","THROWING","HELICOPTER","SIEGE_GUNPOWDER"};
 for(int c=0;c<17;++c)GC.ids[std::string("UNITCOMBAT_")+combats[c]]=c;
 GC.ids["UNIT_GREAT_GENERAL"]=0;GC.ids["UNIT_GREAT_ADMIRAL"]=1;
 GC.info(GC.features,"FEATURE_REEF");GC.info(GC.features,"FEATURE_REEF_BEACON");GC.info(GC.features,"FEATURE_FOREST");
 cache();
 assert(school(-1)==-1&&school(info("PROMOTION_COMBAT1"))==-1&&rank(info("PROMOTION_COMBAT1"))==-1);
 for(int s=0;s<COUNT;++s){
  reset();CvUnit u=soldier(s);assert(eligible(u,s));
  assert(isFoundation(schoolBuilding(s)));
  for(int r=0;r<RANKS;++r){assert(school(promo(s,r))==s&&rank(promo(s,r))==r);assert(isBase(promo(s,r))==(r==0));}
  assert(!allows(u,promo(s,0),false,true,false)); // No general/admiral foundation.
  players[0].schools.insert(schoolBuilding(s));
  const int earned=u.xp;u.xp=u.experienceNeeded()-1;
  assert(!allows(u,promo(s,0),false,true,false)&&!allows(u,promo(s,0),true,false,false));
  train(u);assert(u.promotions.empty()&&players[0].valuations==0);
  u.xp=u.experienceNeeded();assert(allows(u,promo(s,0),false,true,false));u.xp=earned;
  assert(allows(u,promo(s,0),false,true,false));
  assert(!allows(u,promo(s,0),false,false,false)); // Cannot spend XP on free base.
  assert(!allows(u,promo(s,0),true,false,true)); // Cannot learn a doctrine in a random battlefield award.
  assert(!allows(u,promo(s,1),false,false,false));
  assert(!allows(u,promo(s,3),true,false,false));
  u.location=&field;assert(!allows(u,promo(s,0),true,false,false));
  u.location=&foreignPlot;assert(!allows(u,promo(s,0),false,true,false));
  u.location=&ownPlot;u.cargo=true;assert(!allows(u,promo(s,0),false,true,false));u.cargo=false;
  train(u);assert(u.isHasPromotion(promo(s,0))&&u.xp==7&&u.level==2&&u.promotions.size()==1);
  train(u);assert(u.promotions.size()==1&&u.xp==7&&u.level==2);
  for(int r=1;r<4;++r){
   assert(allows(u,promo(s,r),false,false,false));
   assert(!allows(u,promo(s,r),true,false,false)&&!allows(u,promo(s,r),false,false,true));
   assert(!allows(u,promo(s,r),false,true,false));
   if(r<3)assert(!allows(u,promo(s,r+1),false,false,false));
   u.promotions.insert(promo(s,r));
  }
  // Saved promotion identities reconstruct the whole paid chain without new
  // save fields, XP awards or reconstruction from a founding city.
  CvUnit loaded=soldier(s);loaded.promotions=u.promotions;players[0].schools.clear();
  assert(selected(loaded)==s&&loaded.promotions.size()==4);
 }
 reset();CvUnit artillery=soldier(16);
 assert(eligible(artillery,16)&&eligible(artillery,11));
 CvUnit wooden=soldier(11);assert(!eligible(wooden,16));
 wooden.combats.insert(info("UNITCOMBAT_SIEGE"));assert(!eligible(wooden,16));
 CvUnit incidental=soldier(1);incidental.combats.insert(info("UNITCOMBAT_SIEGE"));incidental.combats.insert(info("UNITCOMBAT_SIEGE_GUNPOWDER"));assert(!eligible(incidental,16));
 players[0].schools.insert(schoolBuilding(11));players[0].schools.insert(schoolBuilding(16));
 train(artillery);assert(artillery.promotions.empty());
 assert(allows(artillery,promo(16,0),false,true,false)&&allows(artillery,promo(11,0),false,true,false));
 artillery.promotions.insert(promo(16,0));assert(!allows(artillery,promo(11,0),false,true,false));
 CvUnit engineer=soldier(16);engineer.promotions.insert(promo(11,0));assert(!allows(engineer,promo(16,0),false,true,false));
 CvUnit artilleryAI=soldier(16);artilleryAI.human=false;players[0].values[promo(16,3)]=100;
 train(artilleryAI);assert(artilleryAI.isHasPromotion(promo(16,0))&&players[0].valuations==8);
 artilleryAI.primaryCombat=info("UNITCOMBAT_TRACKED");assert(selected(artilleryAI)==16&&!eligible(artilleryAI,16));
 assert(!allows(artilleryAI,promo(16,1),false,false,false));
 puts("PASS: gunpowder artillery eligibility, wooden/incidental siege exclusion, Engineer Corps choice lock, whole-line AI valuation and upgrade identity.");
 reset();players[0].schools.insert(schoolBuilding(1));players[0].schools.insert(schoolBuilding(4));
 CvUnit human=soldier(1);train(human);assert(human.promotions.empty());
 assert(allows(human,promo(1,0),false,true,false)&&allows(human,promo(4,0),false,true,false));
 human.promotions.insert(promo(4,0));assert(!allows(human,promo(1,0),false,true,false));
 players[0].schools.clear();assert(allows(human,promo(4,1),false,false,false)); // Veteran retains learning after loss of school.
 players[0].schools.insert(schoolBuilding(1));players[0].schools.insert(schoolBuilding(4));
 CvUnit ai=soldier(1);ai.human=false;players[0].values[promo(4,1)]=100;train(ai);assert(ai.isHasPromotion(promo(4,0))&&!ai.isHasPromotion(promo(1,0)));
 CvUnit autoHuman=soldier(1);autoHuman.automatic=true;train(autoHuman);assert(autoHuman.isHasPromotion(promo(4,0)));
 CvUnit cavalry=soldier(2);assert(!eligible(cavalry,5));cavalry.combats.insert(info("UNITCOMBAT_ARMOR_MEDIUM"));assert(eligible(cavalry,5));
 cavalry.combats.insert(info("UNITCOMBAT_WEAPON_DIST_SHORTBOW"));assert(!eligible(cavalry,5)&&eligible(cavalry,7));
 CvUnit throwing=soldier(0);throwing.primaryCombat=info("UNITCOMBAT_THROWING");assert(eligible(throwing,0));
 CvUnit wheeled=soldier(13);wheeled.primaryCombat=info("UNITCOMBAT_WHEELED");assert(eligible(wheeled,13));
 CvUnit scout=soldier(0);assert(!eligible(scout,14));scout.domain=DOMAIN_AIR;assert(!eligible(scout,0));
 CvUnit ship=soldier(14);assert(!eligible(ship,3));ship.fighting=false;assert(!eligible(ship,14));
 CvUnit invalid=soldier(1);invalid.npc=true;assert(!eligible(invalid,1));invalid.npc=false;invalid.animal=true;assert(!eligible(invalid,1));invalid.animal=false;invalid.temporary=true;assert(!eligible(invalid,1));invalid.temporary=false;invalid.dead=true;assert(!eligible(invalid,1));
 reset();CvUnit general;general.type=info("UNIT_GREAT_GENERAL");CvUnit admiral;admiral.type=info("UNIT_GREAT_ADMIRAL");
 for(int s=0;s<COUNT;++s){players[0].available.clear();players[0].available.insert(schoolBuilding(s));const bool sea=s==3||s==6||s==10||s==14;assert(canFoundAny(admiral)==sea&&canFoundAny(general)==!sea);}
 general.commander=true;admiral.commodore=true;assert(!canFoundAny(general)&&!canFoundAny(admiral));
 CvUnit veteran=soldier(0),barb,animal;barb.hominid=true;animal.hominid=true;animal.animal=true;
 assert(barbarianCap(veteran,&barb,false,10)==10);veteran.promotions.insert(promo(0,2));
 assert(barbarianCap(veteran,&barb,false,10)==35&&barbarianCap(veteran,NULL,true,10)==35);
 assert(barbarianCap(veteran,&barb,false,-1)==-1&&barbarianCap(veteran,&animal,false,5)==5&&barbarianCap(veteran,NULL,false,10)==10);
 CvUnit sailor=soldier(3);assert(featureDamage(sailor,info("FEATURE_REEF"),10)==10);sailor.promotions.insert(promo(3,3));
 assert(featureDamage(sailor,info("FEATURE_REEF"),10)==0&&featureDamage(sailor,info("FEATURE_REEF_BEACON"),10)==0);
 assert(featureDamage(sailor,info("FEATURE_FOREST"),10)==10&&featureDamage(sailor,info("FEATURE_REEF"),-5)==-5&&featureDamage(sailor,NO_FEATURE,10)==10);
 sailor.promotions.clear();sailor.promotions.insert(promo(10,2));assert(featureDamage(sailor,info("FEATURE_REEF"),10)==0);
 // Execute the actual game-option transition, retaining the learned bits and
 // toggling modifiers exactly once on both units and the national defence.
 reset();CvUnit toggled=soldier(12);toggled.promotions.insert(promo(12,0));toggled.promotions.insert(promo(12,1));toggled.modifierBalance=2;
 CvCity trenchCity;trenchCity.trench=true;players[0].towns.push_back(&trenchCity);players[0].troops.push_back(&toggled);players[0].defence=10;
 GC.game.setOption(GAMEOPTION_COMBAT_MILITARY_DOCTRINES,false);
 assert(!enabled()&&toggled.modifierBalance==0&&players[0].defence==0&&toggled.promotions.size()==2);
 GC.game.setOption(GAMEOPTION_COMBAT_MILITARY_DOCTRINES,false);assert(toggled.modifierBalance==0&&players[0].defence==0);
 assert(!allows(toggled,promo(12,2),false,false,false)&&!eligible(toggled,12));
 assert(barbarianCap(veteran,&barb,false,10)==10&&featureDamage(sailor,info("FEATURE_REEF"),10)==10);
 CvUnit disabled=soldier(12);players[0].schools.insert(schoolBuilding(12));train(disabled);assert(disabled.promotions.empty());
 GC.game.setOption(GAMEOPTION_COMBAT_MILITARY_DOCTRINES,true);
 assert(enabled()&&toggled.modifierBalance==2&&players[0].defence==10&&toggled.promotions.size()==2);
 GC.game.setOption(GAMEOPTION_COMBAT_MILITARY_DOCTRINES,true);assert(toggled.modifierBalance==2&&players[0].defence==10);
 GC.game.setOption(GAMEOPTION_COMBAT_MILITARY_DOCTRINES,false);trenchCity.trench=false;players[0].schools.clear();
 GC.game.setOption(GAMEOPTION_COMBAT_MILITARY_DOCTRINES,true);assert(toggled.modifierBalance==2&&players[0].defence==0);
 // Old saves lacking the remapped option opt out; explicit saved ON/OFF
 // survive. Initialization itself must never reprocess existing modifiers.
 CvTaggedSaveFormatWrapper saved;saved.tagged=true;saved.present=false;GC.game.on=true;GC.init.readDoctrinePromotionsOption(saved);assert(!GC.game.on);
 saved.present=true;GC.game.on=true;GC.init.readDoctrinePromotionsOption(saved);assert(GC.game.on);GC.game.on=false;GC.init.readDoctrinePromotionsOption(saved);assert(!GC.game.on);
 saved.tagged=false;saved.present=false;GC.game.on=true;GC.init.readDoctrinePromotionsOption(saved);assert(GC.game.on);
 GC.game.final=false;toggled.modifierBalance=0;GC.game.setOption(GAMEOPTION_COMBAT_MILITARY_DOCTRINES,false);assert(toggled.modifierBalance==0);
 reset();
 CvUnit sole=soldier(1);sole.human=false;players[0].schools.insert(schoolBuilding(1));
 train(sole);assert(sole.isHasPromotion(promo(1,0))&&players[0].valuations==0);
 reset();CvUnit choice=soldier(1);choice.human=false;
 players[0].schools.insert(schoolBuilding(1));players[0].schools.insert(schoolBuilding(4));
 players[0].values[promo(4,3)]=100;train(choice);
 assert(choice.isHasPromotion(promo(4,0))&&players[0].valuations==8);
 assert(StackPromotions::planningScores==8&&StackPromotions::exact);
 reset();CvUnit autoChoice=soldier(1);autoChoice.automatic=true;
 players[0].schools.insert(schoolBuilding(1));players[0].schools.insert(schoolBuilding(4));train(autoChoice);
 assert(players[0].valuations==8&&StackPromotions::planningScores==0&&StackPromotions::exact);
 reset();CvUnit founder;founder.type=generalId;
 CvUnit recipient=soldier(1),wrong=soldier(3);players[0].troops.push_back(&wrong);
 assert(foundingValue(founder,building(1))==0);
 players[0].troops.push_back(&recipient);assert(foundingValue(founder,building(1))==110);
 assert(foundingValue(founder,building(3))==0);
 founder.type=admiralId;assert(foundingValue(founder,building(3))==110);
 founder.commodore=true;assert(foundingValue(founder,building(3))==0);founder.commodore=false;founder.type=generalId;
 recipient.promotions.insert(promotion(4,0));assert(foundingValue(founder,building(1))==0);
 recipient.promotions.clear();players[0].troops.assign(30,&recipient);assert(foundingValue(founder,building(1))==300);
 // Repeated live eligibility/identity/cap/reef queries perform no string lookup.
 const int lookups=GC.lookups;CvUnit warm=recipient;
 for(int i=0;i<100000;++i){assert(school(0)==0&&rank(0)==0&&isFoundation(0));assert(eligible(warm,1));}
 assert(GC.lookups==lookups);
 // Same-size XML reload may reorder IDs. Rebuild identities, not live scores.
 std::swap(GC.promos[0],GC.promos[1]);GC.ids[GC.promos[0].type]=0;GC.ids[GC.promos[1].type]=1;cache();
 assert(rank(0)==1&&rank(1)==0&&promotion(0,0)==1);
 std::swap(GC.promos[0],GC.promos[1]);GC.ids[GC.promos[0].type]=0;GC.ids[GC.promos[1].type]=1;cache();
 assert(rank(0)==0&&rank(1)==1);
 puts("PASS: XML reload identity cache, 100000 warm queries with zero XML string lookups; zero valuations for one school; eight for two schools; current-army founding values and founder/category limits.");
 reset();players[0].schools.insert(schoolBuilding(1));
 CvUnit townStudent=soldier(1),fieldStudent=soldier(1),foreignStudent=soldier(1),shipCargo=soldier(1),teacher;
 fieldStudent.location=&field;foreignStudent.location=&foreignPlot;shipCargo.cargo=true;
 players[0].troops.push_back(&townStudent);players[0].troops.push_back(&fieldStudent);players[0].troops.push_back(&foreignStudent);players[0].troops.push_back(&shipCargo);
 townStudent.xp=townStudent.experienceNeeded()-1;
 schoolFounded(teacher);assert(townStudent.promotions.empty());
 GC.game.setOption(GAMEOPTION_COMBAT_MILITARY_DOCTRINES,false);GC.game.setOption(GAMEOPTION_COMBAT_MILITARY_DOCTRINES,true);
 assert(townStudent.promotions.empty());townStudent.xp=townStudent.experienceNeeded();
 schoolFounded(teacher);
 assert(townStudent.isHasPromotion(promo(1,0))&&fieldStudent.promotions.empty()&&foreignStudent.promotions.empty()&&shipCargo.promotions.empty());
 schoolFounded(teacher);assert(townStudent.promotions.size()==1);
 puts("PASS: event-based school founding trains city garrisons once; no per-unit turn hook; city-entry and promotion-readiness transitions registered.");
 puts("PASS: all 17 production school rules; human choice; AI choice; single-line lock; XP chain and free/battlefield bypass rejection; city/cargo/NPC/category boundaries; veteran persistence; founder split; barbarian caps and reef damage.");
 puts("PASS: production live option OFF/ON and repeated toggles; retained ranks; national defence; missing/saved ON/saved OFF option migration; initialization without live reprocessing.");
 return 0;
}
}
int main(){return DoctrinePromotions::runTests();}
