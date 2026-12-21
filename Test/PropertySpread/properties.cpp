namespace WorldTurn { inline void checkpoint() {} }
#include "production.inc"
int main(int argc,char** argv) {
    options(argv[1]);
    const int n=13824;
    GC.objects.resize(n+382+8690);
    CvPropertyPropagatorDiffuse prop[5];
    BoolExpr cond[5];
    for(int i=0;i<5;++i) {
        prop[i].property=i;
        cond[i].channel=i;
        prop[i].m_pExprTargetCondition=&cond[i];
        GC.groups[i].props.push_back(&prop[i]);
    }
    // A city-only, different-radius rule must never use the shared geometry.
    prop[4].type=GAMEOBJECT_CITY;
    prop[4].m_iTargetRelationData=2;
    // Exercise source eligibility on a different object and a non-default relation.
    CvPropertySource related;
    related.type=GAMEOBJECT_PLOT;
    related.relation=RELATION_NEAR;
    related.property=3;
    GC.groups[5].sources.push_back(&related);
    CvPropertySource source;
    source.type=GAMEOBJECT_UNIT;
    GC.groups[5].sources.push_back(&source);
    CvPropertyInteraction interaction;
    interaction.type=GAMEOBJECT_CITY;
    GC.groups[6].interactions.push_back(&interaction);
    for(int i=0;i<(int)GC.objects.size();++i) {
        auto& obj=GC.objects[i];
        obj.id=i;
        obj.type=i<n?0:i<n+382?1:2;
        if(obj.type!=2) {
            for(int y=-1;y<=1;++y) for(int x=-1;x<=1;++x)
                obj.near.push_back(&GC.objects[(i+n+144*y+x)%n]);
            if(i%97==0) obj.near.push_back(obj.near[0]);
        }
        for(int p=0;p<5;++p) obj.props.value[p]=i%29<3 || obj.type ? (i*17+p*13)%297-100 : 0;
    }
    GC.objects[n+382].near.push_back(&GC.objects[101]);
    CvPropertySolver solver;
    double ms=0;
    for(int round=0;round<4;++round) {
        if(round==1) {
            GC.objects[100].props.value[0]=999;
            prop[3].m_iPercent=0;
            prop[1].m_iPercent=12;
        }
        if(round==2) {
            for(auto& obj:GC.objects) for(int& v:obj.props.value) v=(obj.id*31+v)%401-200;
            prop[3].m_iPercent=5;
        }
        if (round==3) {
            // Activate a second rule for the same channel and change the radius.
            prop[4].property=0;
            prop[4].m_iTargetRelationData=1;
            prop[4].m_iPercent=10;
            prop[4].m_pExprTargetCondition=nullptr;
        }
        auto start=Clock::now();
        solver.doTurn();
        ms+=std::chrono::duration<double,std::milli>(Clock::now()-start).count();
        for(const auto& obj:GC.objects) for(int v:obj.props.value) trace(v);
        trace(evaluations);
    }
    std::cerr<<"neighborhoods="<<scans<<" contexts="<<contexts<<" activations="<<activations<<" ms="<<ms<<'\n';
}
