#include <algorithm>
#include <cassert>
#include <cstdio>
#include <map>
#include <vector>
#define PROFILE_FUNC()
#define PROFILE_EXTRA_FUNC()
typedef int PromotionTypes, UnitCombatTypes;
struct PromotionKeyedInfo { bool m_bHasPromotion; };
typedef std::map<int,PromotionKeyedInfo>::iterator PromotionIterator;
struct CvPromotionInfo {
    std::vector<int> combat;
    bool isEquipment()const{return false;}
    bool isFreetoUnitCombat(int c)const{return std::find(combat.begin(),combat.end(),c)!=combat.end();}
    int getNumFreetoUnitCombats()const{return combat.size();}
    int getFreetoUnitCombat(int i)const{return combat[i];}
};
static int visits;
struct Engine {
    CvPromotionInfo promos[1218];
    int getNumPromotionInfos(){return 1218;}
    int getNumUnitCombatInfos(){return 10;}
    CvPromotionInfo& getPromotionInfo(int i){++visits;return promos[i];}
    Engine& getUnitCombatInfo(int){return *this;}
    int getGroupBase(){return -10;}
    int getQualityBase(){return -10;}
} GC;
namespace PromotionRequirements {typedef int flags; enum {None,Equip,Promote};}
namespace UnitProgress {
    typedef std::vector<int> IDs;
    static bool enabled;
    template<class T> bool use(const T&){return enabled;}
#include "grants.inc"
}
struct CvUnit {
    std::map<int,PromotionKeyedInfo> m_promotionKeyedInfo;
    int retrain=0;
    bool cascade=false;
    std::vector<int> order;
    bool isCommander()const{return false;}
    bool isCommodore()const{return false;}
    bool isHasUnitCombat(int)const{return true;}
    void setHasUnitCombat(int,bool){}
    bool isPromotionFree(int id)const{return id==3;}
    bool isHasPromotion(int id)const{
        auto it=m_promotionKeyedInfo.find(id);
        return it!=m_promotionKeyedInfo.end() && it->second.m_bHasPromotion;
    }
    bool canKeepPromotion(int id,bool,bool)const{return !cascade || (id!=8 && id!=3 && id!=19);}
    bool canAcquirePromotion(int id,int){return !isHasPromotion(id);}
    void changeRetrainsAvailable(int n){retrain+=n;}
    void setHasPromotion(int id,bool on,bool){
        order.push_back(id);
        if(on)m_promotionKeyedInfo[id]={true};
        else m_promotionKeyedInfo.erase(id);
        if(cascade && id==8){
            m_promotionKeyedInfo[3]={true};
            m_promotionKeyedInfo[19]={true};
        }
    }
    void checkPromotionObsoletion();
    void checkFreetoCombatClass();
};
#include "promotions.inc"
int main(){
    GC.promos[100].combat={2,2};
    GC.promos[101].combat={2,7};
    GC.promos[102].combat={7};
    for(bool on:{false,true}){
        UnitProgress::enabled=on;
        visits=0;
        for(int i=0;i<1000;++i){
            CvUnit unit;
            for(int j=0;j<15;++j)unit.m_promotionKeyedInfo[j*2]={true};
            unit.m_promotionKeyedInfo[7]={false};
            unit.checkPromotionObsoletion();
            unit.checkFreetoCombatClass();
            assert((unit.order==std::vector<int>{102,101,100}));
        }
        if(on)std::printf("promotions %d\n",visits);
        CvUnit unit;
        unit.cascade=true;unit.m_promotionKeyedInfo[8]={true};
        unit.checkPromotionObsoletion();
        assert((unit.order==std::vector<int>{8,3,19}) && unit.retrain==2);
    }
}
