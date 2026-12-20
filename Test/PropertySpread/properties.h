#include "common.h"
using std::bind;
using std::placeholders::_1;
using PropertyTypes = int;
using GameObjectTypes = int;
using RelationTypes = int;
enum { NO_GAMEOBJECT=-1, GAMEOBJECT_PLOT, GAMEOBJECT_CITY, GAMEOBJECT_UNIT, NUM_GAMEOBJECTS };
enum { NO_RELATION, RELATION_NEAR, PROPERTYPROPAGATOR_DIFFUSE };
int contexts, scans, evaluations, activations;
struct CvProperties {
    int value[5] = {};
    int getValueByProperty(int p) const { return value[p]; }
    void changeValueByProperty(int p, int n) {value[p] += n;}
    void clearChange() {}
    void addProperties(const CvProperties* other) {
        for (int i=0;i<5;++i) value[i]+=other->value[i];
    }
};
struct CvGameObject;
struct BoolExpr {
    int channel;
    bool evaluate(const CvGameObject*) const;
};
using Objects = std::vector<const CvGameObject*>;
struct CvGameObject {
    int id=0, type=0;
    mutable CvProperties props;
    Objects near;
    int getGameObjectType() const {return type;}
    CvProperties* getProperties() const {return &props;}
    const CvProperties* getPropertiesConst() const {return &props;}
    void enumerateRelatedCond(Objects& out, int, int, const BoolExpr* cond, int) const {
        ++scans;
        for (auto* p:near) if (!cond || cond->evaluate(p)) out.push_back(p);
    }
    void enumerateRelated(Objects& out, int t, int r, int d) const { enumerateRelatedCond(out,t,r,nullptr,d); }
    template<class F> void foreachRelated(int,int,F f,int) const { for (auto* p:near) f(p); }
    template<class F> void foreachManipulator(F) const {}
};
bool BoolExpr::evaluate(const CvGameObject* p) const {
    ++evaluations;
    return (p->id+channel)%(4+channel)!=1;
}
struct Rule {
    int property=0, type=0, relation=NO_RELATION;
    int getRelation() const {return relation;}
    int getRelationData() const {return 1;}
    int getObjectType() const {return type;}
    int getProperty() const {return property;}
    bool isActive(const CvGameObject* obj) const {
        ++activations;
        return type==obj->type && (property>=2 || obj->id%7!=1);
    }
};
struct CvPropertyPropagator:Rule {
    int m_eTargetObjectType=GAMEOBJECT_PLOT, m_eTargetRelation=RELATION_NEAR, m_iTargetRelationData=1;
    BoolExpr* m_pExprTargetCondition=nullptr;
    int getType() const {return PROPERTYPROPAGATOR_DIFFUSE;}
    int getTargetObjectType() const {return m_eTargetObjectType;}
    int getTargetRelation() const {return m_eTargetRelation;}
    int getTargetRelationData() const {return m_iTargetRelationData;}
    void getTargetObjects(const CvGameObject*,Objects&
#ifdef UPDATED
        ,const Objects* = nullptr
#endif
    ) const;
    virtual void getPredict(const std::vector<int>&,std::vector<int>&) const=0;
    virtual void getCorrect(const std::vector<int>&,const std::vector<int>&,std::vector<int>&) const=0;
};
struct CvPropertyPropagatorDiffuse:CvPropertyPropagator {
    int m_iPercent=4;
    int getPercent() const {return m_iPercent;}
    void getPredict(const std::vector<int>&,std::vector<int>&) const;
    void getCorrect(const std::vector<int>&,const std::vector<int>&,std::vector<int>&) const;
};
struct CvPropertySource:Rule {
    int getSourcePredict(const CvGameObject*,int,void*) {return 0;}
    int getSourceCorrect(const CvGameObject*,int,int predicted,void*) {return predicted/7;}
};
struct CvPropertyInteraction:Rule {
    int getSourceProperty() {return 1;}
    int getTargetProperty() {return 2;}
    std::pair<int,int> getPredict(int,int) {return {0,0};}
    std::pair<int,int> getCorrect(int,int,int x,int y) {return {y/9,-x/9};}
};
struct CvPropertyManipulators {
    std::vector<CvPropertySource*> sources;
    std::vector<CvPropertyInteraction*> interactions;
    std::vector<CvPropertyPropagator*> props;
    const auto& getSources() const {return sources;}
    const auto& getInteractions() const {return interactions;}
    const auto& getPropagators() const {return props;}
    const auto* getPropertyManipulators() const {return this;}
};
struct World {
    CvPropertyManipulators groups[7];
    std::vector<CvGameObject> objects;
    int getNumPropertyInfos() const {return 7;}
    const auto& getPropertyInfo(int i) {return groups[i];}
    World& getGame() {return *this;}
    World* getGameObject() {return this;}
    template<class F> void foreach(int type,F f) {for(auto& obj:objects) if(obj.type==type) f(&obj);}
} GC;
