#pragma once
#include <map>
#include <string>
#include <vector>
#include <cmath>

// The pack contains asset IDs and the source relationships, never a list
// of towns preassembled for one art style. IDs are one-based, zero is absent.
struct PlotCatalog {
    using Text=std::string;
    struct Context {
        Text improvement,bonus,era,style;
        unsigned flags,banks;
        int yields;
    };
    struct Rule {
        Text name;
        WORD model[2]={};
        std::multimap<Text,Text> attrs;
        std::vector<Rule> children;

        const char* get(const char* key,const char* fallback="") const {
            auto it=attrs.find(key);
            return it==attrs.end() ? fallback : it->second.c_str();
        }
        int number(const char* key,int fallback=0) const {
            const char* s=get(key);
            return *s ? atoi(s) : fallback;
        }
        bool allows(const char* key,const Text& value,const char* wildcard) const {
            const char* list=get(key);
            if (!*list) return true;
            bool yes=false;
            const bool present=value!="NO_IMPROVEMENT" && value!="NO_BONUS";
            for (const char* p=list; *p;) {
                size_t n=strcspn(p,",");
                if (*p=='!' && value.size()+1==n && !memcmp(p+1,value.data(),n-1)) return false;
                if ((value.size()==n && !memcmp(p,value.data(),n)) ||
                    (present && strlen(wildcard)==n && !memcmp(p,wildcard,n))) yes=true;
                p+=n;
                if (*p) ++p;
            }
            return yes;
        }
        bool matches(const Context& c) const {
            if (!allows("Artstyle",c.style,"ARTSTYLE_ALL")) return false;
            if (!allows("Improvement",c.improvement,"IMPROVEMENT_ALL")) return false;
            if (!allows("Bonus",c.bonus,"BONUS_ALL")) return false;
            if (number("bImprovementWorkedOnly",!!(c.flags&1))!=!!(c.flags&1)) return false;
            if (number("bBonusWorkedOnly",!!(c.flags&128))!=!!(c.flags&128)) return false;
            if (number("bBonusImprovedOnly",!!(c.flags&64))!=!!(c.flags&64)) return false;
            if (number("bIrrigatedOnly",!!(c.flags&2))!=!!(c.flags&2)) return false;
            return allows("Era",c.era,"ERA_ALL") && allows("ArtStyle",c.style,"ARTSTYLE_ALL");
        }
    };
    struct Output {
        std::vector<FarmLayouts::Piece> pieces;
        UINT primary=0;
        bool improvement=false,bonus=false;
        float x=0,y=0;
        int rotation=0;
        int cut=-1;
    };
    struct Node {
        Rule info;
        std::vector<Rule> rules,refs;
    };
    std::map<Text,Node> nodes;
    std::map<Text,std::vector<const Rule*>> goals;

    bool read(const BYTE*& data,size_t left,UINT count,UINT firstField) {
        if (left<4) return false;
        const size_t size=*reinterpret_cast<const UINT*>(data);
        const size_t bytes=(size+3)&~size_t(3);
        if (size>left-4 || bytes<size || bytes>left-4) return false;
        const char* p=reinterpret_cast<const char*>(data+4);
        const char* end=p+size;
        data+=4+bytes;
        if (!goals.empty()) return true;
        nodes.clear();
        while (p<end) {
            std::vector<Text> col;
            for (;;) {
                const char* start=p;
                while (p<end && *p!='\t' && *p!='\n') ++p;
                if (p==end) return false;
                col.emplace_back(start,p);
                if (*p++=='\n') break;
            }
            if (col.size()<5) return false;
            Node& node=nodes[col[1]];
            Rule r;
            r.name=col[2];
            for (int i=0;i<2;++i) {
                unsigned id=strtoul(col[i+3].c_str(),nullptr,10);
                if (id>count) return false;
                r.model[i]=WORD(id);
            }
            for (size_t i=5;i<col.size();++i) {
                auto at=col[i].find('=');
                if (at==Text::npos) return false;
                r.attrs.emplace(col[i].substr(0,at),col[i].substr(at+1));
            }
            unsigned shadow=r.number("@shadow");
            if (shadow && (shadow<firstField || shadow>count)) return false;
            if (col[0]=="A") node.refs.push_back(std::move(r));
            else if (col[0]=="N") node.info=std::move(r);
            else if (col[0]=="P") node.rules.push_back(std::move(r));
            else if (col[0]=="T" && !node.rules.empty()) node.rules.back().children.push_back(std::move(r));
            else return false;
        }
        for (const auto& item:nodes)
            for (const Rule& ref:item.second.refs)
                if (ref.name.compare(0,5,"goal:")==0) goals[ref.name.substr(5)].push_back(&ref);
        return true;
    }

    enum Mode { Goal, Extra, Fill };
    struct Lot {
        const Node* node;
        float x,y;
        int turn;
        const char* region;
        int width=1,height=1;
        unsigned depth=0;
        float distance() const { return sqrtf(x*x+y*y)-strtof(node->info.get("fPriorityBoost"),nullptr); }
    };
    struct Search {
        const PlotCatalog& db;
        const Context& c;
        Output& out;
        UINT firstField;
        unsigned seed;
        std::vector<Lot> open;
        std::map<const Node*,std::vector<const Rule*>> candidates;
        std::map<const Node*,bool> reachable;
        unsigned pick(unsigned n) {
            seed=1664525*seed+1013904223;
            return (seed>>8)%n;
        }

        Lot child(const Lot& parent,const Rule& to,const Rule& rule) const {
            auto it=db.nodes.find(to.name);
            const char* pair=to.get("Translate","0,0");
            char* end=nullptr;
            float x=strtof(pair,&end),y=*end==',' ? strtof(end+1,nullptr) : 0;
            float angle=parent.turn*.01745329252f;
            float u=cosf(angle),v=sinf(angle);
            if (it==db.nodes.end() || parent.depth>=16) return {};
            const Rule& info=it->second.info;
            Lot lot{&it->second,parent.x+u*x+v*y,parent.y-v*x+u*y,
                    parent.turn+to.number("Rotate"),info.get("RegionTest",rule.get("RegionTest","1"))};
            lot.width=info.number("Width",1);
            lot.height=info.number("Height",1);
            if (lot.turn%180) std::swap(lot.width,lot.height);
            lot.depth=parent.depth+1;
            return lot;
        }
        std::vector<Lot> occupied;
        bool available(const Lot& lot) const {
            if (*lot.region!='0') for (auto& used:occupied) {
                if (fabsf(lot.x-used.x)*2<lot.width+used.width-.01f &&
                    fabsf(lot.y-used.y)*2<lot.height+used.height-.01f) return false;
            }
            if (c.banks && !strstr(lot.region,"NW")) {
                float u=cosf(twist),v=sinf(twist);
                float x=u*lot.x-v*lot.y,y=v*lot.x+u*lot.y;
                float dx=(fabsf(u)*lot.width+fabsf(v)*lot.height)*.5f;
                float dy=(fabsf(v)*lot.width+fabsf(u)*lot.height)*.5f;
                unsigned hit=(y+dy>5) | ((x+dx>5)<<1) | ((dy-y>5)<<2) | ((dx-x>5)<<3);
                if (c.banks&hit) return false;
            }
            return true;
        }
        bool usable(const Rule& r,Mode mode) const {
            if (mode!=Extra && r.number("bExtraGoalOnly")) return false;
            if (mode!=Goal && r.number("bGoalOnly")) return false;
            if (mode==Fill && r.number("bNotBFS")) return false;
            return r.matches(c);
        }
        const std::vector<const Rule*>& choices(const Node* node,Mode mode,const Text& name) {
            auto cached=candidates.try_emplace(node);
            auto& refs=cached.first->second;
            if (cached.second) for (const Rule& r:node->refs) {
                if (mode==Fill ? r.name.compare(0,4,"art:")!=0 : r.name!=name) continue;
                if (!r.model[c.flags&1] && (mode==Fill || (r.number("bPlace",1) && *r.get("NIF")))) continue;
                if (usable(r,mode)) refs.push_back(&r);
            }
            return refs;
        }
        const Rule* choose(const Lot& lot,Mode mode,const Text& name) {
            if (lot.node->refs.empty() || !available(lot)) return nullptr;
            const auto& refs=choices(lot.node,mode,name);
            const Rule* best=nullptr;
            const Text degrees=std::to_string((lot.turn%360+360)%360);
            unsigned n=0;
            for (const auto* r:refs)
                if (r->allows("Rotation",degrees,"ALL") && !pick(++n)) best=r;
            return best;
        }
        // A repeated subdivision has the same reachable leaves at every
        // position. Region tests still run for each actual position.
        bool canReach(const Node* node,Mode mode,const Text& name) {
            auto mark=reachable.emplace(node,false);
            bool& found=mark.first->second;
            if (mark.second) {
                found=!choices(node,mode,name).empty();
                for (const auto& rule:node->rules) if (!found && usable(rule,mode)) {
                    for (const auto& to:rule.children) {
                        auto it=db.nodes.find(to.name);
                        if (it!=db.nodes.end() && canReach(&it->second,mode,name)) {
                            found=true;
                            break;
                        }
                    }
                }
            }
            return found;
        }
        // Backtrack across productions only while looking for a specific
        // goal. Keep siblings from the selected path for subsequent art.
        const Rule* seek(const Lot& at,const Text& name,Mode mode,Lot& result,unsigned depth) {
            if (depth>16 || !at.node || !canReach(at.node,mode,name)) return nullptr;
            if (auto r=choose(at,mode,name)) { result=at; return r; }
            const auto& rules=at.node->rules;
            if (rules.empty()) return nullptr;
            unsigned start=pick(unsigned(rules.size()));
            for (unsigned i=0;i<rules.size();++i) {
                const Rule& rule=rules[(start+i)%rules.size()];
                if (!usable(rule,mode)) continue;
                std::vector<Lot> lots;
                for (auto& t:rule.children) {
                    Lot l=child(at,t,rule);
                    if (l.node) lots.push_back(l);
                }
                std::stable_sort(lots.begin(),lots.end(),nearer);
                for (const Lot& lot:lots) {
                    if (auto r=seek(lot,name,mode,result,depth+1)) {
                        for (const Lot& spare:lots) if (&spare!=&lot) open.push_back(spare);
                        return r;
                    }
                }
            }
            return nullptr;
        }
        static bool nearer(const Lot& a,const Lot& b) { return a.distance()<b.distance(); }

        void place(const Rule& r,const Lot& lot) {
            if (*r.get("bCutTrees")) {
                int radius=r.number("bCutTrees") ? r.number("fCenterCut",43) : 0;
                if (radius>out.cut) out.cut=radius;
            }
            out.improvement|=r.number("bIsPartOfImprovement")!=0;
            out.bonus|=r.number("bIsPartOfBonus")!=0;
            WORD id=r.model[c.flags&1];
            if (!id || !r.number("bPlace",1)) return;
            occupied.push_back(lot);
            int angle=-r.number("Rotate");
            if (r.number("bApplyRotation")) angle-=lot.turn;
            float u=cosf(twist),v=sinf(twist);
            char* end=nullptr;
            const float localX=lot.x+strtof(r.get("Translate"),&end);
            const float localY=lot.y+(*end==',' ? strtof(end+1,nullptr) : 0);
            float x=(u*localX-v*localY)/12,y=(v*localX+u*localY)/12;
            angle+=int(roundf(twist*57.295779513f));
            if (id<firstField) {
                out.primary=id;
                out.rotation=(angle%360+360)%360;
                out.x=x;
                out.y=y;
                id=WORD(r.number("@shadow"));
            }
            if (id) out.pieces.push_back({short(roundf(x*16384)),short(roundf(y*16384)),id,
                                          BYTE(int(roundf(angle/45.f))&7),0});
        }
        int area=0;
        float twist=0;
        void fill() {
            candidates.clear();
            while (area>0 && !open.empty()) {
                auto best=std::min_element(open.begin(),open.end(),nearer);
                Lot lot=*best;
                open.erase(best);
                if (!usable(lot.node->info,Fill)) continue;
                if (const Rule* r=choose(lot,Fill,{})) {
                    const int cells=lot.width*lot.height;
                    if (cells<=0 || cells>area) continue;
                    place(*r,lot);
                    area-=cells;
                    continue;
                }
                const Rule* selected=nullptr;
                unsigned n=0;
                for (const Rule& r:lot.node->rules)
                    if (usable(r,Fill) && !pick(++n)) selected=&r;
                if (selected) for (const Rule& to:selected->children) {
                    Lot l=child(lot,to,*selected);
                    if (l.node) open.push_back(l);
                }
            }
        }
        void request(const Text& name,Mode mode) {
            candidates.clear();
            reachable.clear();
            std::stable_sort(open.begin(),open.end(),nearer);
            for (size_t i=0;i<open.size();++i) {
                Lot lot=open[i],target={};
                if (auto r=seek(lot,name,mode,target,0)) {
                    open.erase(open.begin()+i);
                    if (*r->get("fTwist")) twist=-strtof(r->get("fTwist"),nullptr);
                    area+=r->number("iCropArea")+c.yields*r->number("iCropAreaMultiplier");
                    place(*r,target);
                    if (mode==Goal) {
                        auto range=r->attrs.equal_range("szExtra");
                        for (auto it=range.first;it!=range.second;++it) request(it->second,Extra);
                    }
                    return;
                }
            }
        }
    };

    void select(Output& out,const Context& c,UINT firstField) const {
        auto root=nodes.find("PLOT_ROOT");
        if (root==nodes.end()) return;
        Search search{*this,c,out,firstField,(c.flags>>3)&7};
        search.open.push_back({&root->second,0,0,0,"1"});
        if (goals.count(c.improvement)) search.request("goal:"+c.improvement,Goal);
        auto resource=goals.find(c.bonus);
        if (resource!=goals.end()) {
            const Rule* goal=resource->second.front();
            // A plantation already budgets its crop leaves (including the
            // worked/idle variation). The unplaced resource goal is for a
            // standalone crop, not twelve more cells on top of that budget.
            if (c.improvement=="IMPROVEMENT_PLANTATION" && out.improvement &&
                !goal->number("bPlace",1) && goal->number("bIsPartOfBonus") && search.usable(*goal,Goal)) {
                out.bonus=true;
                if (!search.area) search.area=goal->number("iCropArea");
            }
            // The corn goal is declared on a farm leaf. Without a farm its
            // area still controls the resource, but no house is requested.
            else if (goal->number("iCropAreaMultiplier") && search.usable(*goal,Goal)) {
                search.area+=c.yields*goal->number("iCropAreaMultiplier");
                search.twist=-strtof(goal->get("fTwist"),nullptr);
                out.bonus=goal->number("bIsPartOfBonus")!=0;
            } else search.request("goal:"+c.bonus,Goal);
        }
        search.fill();
    }
};
