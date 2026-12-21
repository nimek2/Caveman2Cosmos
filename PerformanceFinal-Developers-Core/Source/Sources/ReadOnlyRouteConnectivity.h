#pragma once
#include <vector>
#include <map>
#include <algorithm>

// One immutable policy/world revision. Valid nodes have undirected geographic
// adjacency; the native finder additionally accepts its root unconditionally.
// Label a target's component lazily, evaluating each plot predicate at most once.
class ReadOnlyRouteConnectivity {
    struct Page {
        std::vector<signed char> valid;
        std::vector<int> labels;
        unsigned int revision;
        // C2C/VC71: map insertion copies its value. Allocate only after the
        // empty Page has reached its final node, avoiding copied 5 KiB pages.
        Page():revision(0){}
    };
    std::map<int,Page> pages;
    int size,nextLabel;
    unsigned int revision;
    Page& page(int node){
        std::map<int,Page>::iterator p=pages.find(node/1024);
        if(p==pages.end()){
            p=pages.insert(std::make_pair(node/1024,Page())).first;
        }
        if(p->second.revision!=revision){
            const int count=std::min(1024,size-(node/1024)*1024);
            p->second.valid.assign(count,(signed char)-1);
            p->second.labels.assign(count,-1);
            p->second.revision=revision;
        }
        return p->second;
    }
    int label(int node) const {
        std::map<int,Page>::const_iterator p=pages.find(node/1024);
        return p==pages.end() || p->second.revision!=revision?-1:p->second.labels[node%1024];
    }
    void label(int node,int value){page(node).labels[node%1024]=value;}
    template<class World> bool accepts(World& world,int node) {
        signed char& valid=page(node).valid[node%1024];
        if(valid<0)valid=world.accepts(node)?1:0;
        return valid!=0;
    }
    template<class World> int component(World& world,int root) {
        if(label(root)>=0)return label(root);
        const int label=nextLabel++;
        std::vector<int> queue,neighbors;
        Page* adjacentPage=NULL;int adjacentPageIndex=-1;
        queue.push_back(root);this->label(root,label);neighbors.reserve(8);
        for(size_t i=0;i<queue.size();++i){
            neighbors.clear();world.adjacent(queue[i],neighbors);
            for(size_t j=0;j<neighbors.size();++j){
                const int n=neighbors[j];
                if(n>=0 && n<size){
                    // Keep the last page only for this immutable flood. Map
                    // nodes are stable across insertions; no pointer survives
                    // reset/copy. Adjacent cells usually share the same page.
                    const int pageIndex=n/1024;
                    if(pageIndex!=adjacentPageIndex){adjacentPage=&page(n);adjacentPageIndex=pageIndex;}
                    Page& next=*adjacentPage;const int offset=n%1024;
                    if(next.labels[offset]<0){
                        signed char& valid=next.valid[offset];
                        if(valid<0)valid=world.accepts(n)?1:0;
                        if(valid){next.labels[offset]=label;queue.push_back(n);}
                    }
                }
            }
        }
        return label;
    }
public:
    explicit ReadOnlyRouteConnectivity(int count):size(count),nextLabel(0),revision(1){}
    void reset(int count){
        // Answers expire immediately; same-map pages retain storage and are
        // initialized lazily on first touch. Size changes/epoch wrap discard it.
        if(count!=size || ++revision==0){pages.clear();revision=1;}
        size=count;nextLabel=0;
    }
    template<class World> bool connected(World& world,int from,int to) {
        if(from<0 || to<0 || from>=size || to>=size)return false;
        if(from==to)return true;
        if(!accepts(world,to))return false;
        const int target=component(world,to);
        if(accepts(world,from))return label(from)==target;
        // Root exception is directional: an unqualified start can leave into
        // the valid network, but cannot be entered as a destination.
        std::vector<int> neighbors;neighbors.reserve(8);world.adjacent(from,neighbors);
        for(size_t i=0;i<neighbors.size();++i){
            const int n=neighbors[i];
            if(n>=0 && n<size && label(n)==target)return true;
        }
        return false;
    }
};
