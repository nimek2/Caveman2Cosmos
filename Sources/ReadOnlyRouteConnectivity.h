#pragma once
#include <vector>
#include <map>

// One immutable policy/world revision. Valid nodes have undirected geographic
// adjacency; the native finder additionally accepts its root unconditionally.
// Label a target's component lazily, evaluating each plot predicate at most once.
class ReadOnlyRouteConnectivity {
    struct Page {
        std::vector<signed char> valid;
        std::vector<int> labels;
        Page():valid(1024,(signed char)-1),labels(1024,-1){}
    };
    std::map<int,Page> pages;
    int size,nextLabel;
    Page& page(int node){
        std::map<int,Page>::iterator p=pages.find(node/1024);
        if(p==pages.end())p=pages.insert(std::make_pair(node/1024,Page())).first;
        return p->second;
    }
    int label(int node) const {
        std::map<int,Page>::const_iterator p=pages.find(node/1024);
        return p==pages.end()?-1:p->second.labels[node%1024];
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
        queue.push_back(root);this->label(root,label);neighbors.reserve(8);
        for(size_t i=0;i<queue.size();++i){
            neighbors.clear();world.adjacent(queue[i],neighbors);
            for(size_t j=0;j<neighbors.size();++j){
                const int n=neighbors[j];
                if(n>=0 && n<size && this->label(n)<0 && accepts(world,n)){
                    this->label(n,label);queue.push_back(n);
                }
            }
        }
        return label;
    }
public:
    explicit ReadOnlyRouteConnectivity(int count):size(count),nextLabel(0){}
    void reset(int count){pages.clear();size=count;nextLabel=0;}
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
