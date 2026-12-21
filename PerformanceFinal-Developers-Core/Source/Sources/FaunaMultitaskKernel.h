#pragma once

// Value-only inputs/outputs. This file deliberately has no Civ4, Python or
// engine headers, globals, pointers into the live world, or shared RNG calls.
#include <vector>
#include <algorithm>
#include <cstdlib>

namespace FaunaKernel
{
    struct Plot
    {
        int terrain, feature, bonus, latitude, rawLatitude, longitude;
        bool hills, flat, peak, fresh;
        int owner, cityOwner, cityId, x, y, area, siteValue, neighbours[8];
        bool water, impassable, visible, adjacentLand;
        Plot() : owner(-1),cityOwner(-1),cityId(-1),x(0),y(0),area(-1),siteValue(0),
            water(false),impassable(false),visible(false),adjacentLand(false)
        { for(int i=0;i<8;++i)neighbours[i]=-1; }
        bool operator==(const Plot& p) const
        {
            return terrain == p.terrain && feature == p.feature && bonus == p.bonus &&
                latitude == p.latitude && rawLatitude == p.rawLatitude && longitude == p.longitude &&
                hills == p.hills && flat == p.flat && peak == p.peak && fresh == p.fresh;
        }
    };
    struct Rule
    {
        int id, minLat, maxLat, minLong, maxLong;
        bool hills, flat, peaks, freshOnly, absoluteLat;
        int owner;
        bool neutralOnly;
        std::vector<int> terrains, features, bonuses, featureTerrains;
        Rule():owner(-1),neutralOnly(false){}
    };
    inline bool contains(const std::vector<int>& values, int x)
    { return std::find(values.begin(), values.end(), x) != values.end(); }
    inline bool matches(const Plot& p, const Rule& r)
    {
        if(r.neutralOnly && p.owner>=0 && p.owner!=r.owner)return false;
        if ((p.hills && !r.hills) || (!p.hills && p.flat && !r.flat)) return false;
        const int lat = r.absoluteLat ? p.latitude : p.rawLatitude;
        if (lat < r.minLat || lat > r.maxLat || (r.freshOnly && !p.fresh)) return false;
        if (r.minLong <= r.maxLong)
        { if (p.longitude < r.minLong || p.longitude > r.maxLong) return false; }
        else if (p.longitude < r.minLong && p.longitude > r.maxLong) return false;
        if (r.terrains.empty() && r.features.empty() && r.bonuses.empty() && !r.peaks) return true;
        if (p.peak) return r.peaks;
        if (contains(r.bonuses, p.bonus)) return true;
        if (p.feature == -1) return contains(r.terrains, p.terrain);
        return contains(r.features, p.feature) &&
            (r.featureTerrains.empty() || contains(r.featureTerrains, p.terrain));
    }
    struct Animal
    {
        int owner, id, group, from, count;
        int destinations[8], bonuses[8], costs[8];
        bool hold;
        int kind, strength, hp, maxHp, build, domain;
        bool heal, pillage, found, guard;
        int attacks[8], enemies[8], victimOwner[8], victimId[8];
        Animal() : owner(-1), id(-1), group(-1), from(-1), count(0), hold(false),
            kind(0),strength(0),hp(100),maxHp(100),build(-1),domain(0),heal(false),pillage(false),found(false),guard(false)
        { for(int i=0;i<8;++i){attacks[i]=enemies[i]=0;victimOwner[i]=victimId[i]=-1;} }
    };
    enum Action { HOLD, MOVE, ATTACK, HEAL, PILLAGE, FOUND, BUILD };
    struct Target
    {
        int owner, plot, domain, job;
        bool city;
        Target(int o=-1,int p=-1,int d=0,bool c=false,int j=-1):owner(o),plot(p),domain(d),job(j<0?(c?0:1):j),city(c){}
    };
    struct Result
    {
        int owner, id, group, from, to, movementCost;
        int action, argument, victimOwner, victimId;
    };
    struct SpawnUnit
    {
        int type, score, cargo;
        SpawnUnit(int t=-1,int s=0,int c=0):type(t),score(s),cargo(c){}
    };
    struct SpawnRequest
    {
        int owner, count, role, rollBound, rollLimit, minDistance;
        bool city;
        std::vector<int> plots;
        std::vector<SpawnUnit> units;
        SpawnRequest():owner(-1),count(0),role(-1),rollBound(1),rollLimit(1),minDistance(0),city(false){}
    };
    struct Birth
    {
        int owner, type, plot, role, birthmark;
        bool city;
    };
    struct Packet
    {
        int turn, map;
        unsigned seed, checksum;
        bool expanded, wrapX, wrapY;
        int width, height, civilizationPlayers;
        std::vector<Plot> plots;
        std::vector<Rule> rules;
        std::vector<Animal> animals;
        std::vector<int> occupancy;
        std::vector<Result> results;
        std::vector<std::vector<int> > spawnPlots;
        std::vector<Target> targets;
        std::vector<int> allUnitPlots;
        std::vector<int> cityPlots;
        std::vector<SpawnRequest> classicRequests;
        std::vector<Birth> births;
        std::vector<int> borderDepth, queue;
        Packet() : turn(-1), map(-1), seed(0), checksum(0),expanded(false),wrapX(false),wrapY(false),width(0),height(0),civilizationPlayers(1000000) {}
    };
    inline unsigned next(unsigned& state)
    { state = state * 1664525u + 1013904223u; return state; }
    inline void hashWord(unsigned& hash, unsigned value)
    {
        for (int b = 0; b < 4; ++b)
        { hash ^= (value >> (b * 8)) & 255u; hash *= 16777619u; }
    }
    inline unsigned resultChecksum(const Packet& p)
    {
        unsigned hash = 2166136261u;
        hashWord(hash, p.turn); hashWord(hash, p.map);
        for (unsigned i = 0; i < p.results.size(); ++i)
        {
            const Result& r = p.results[i];
            hashWord(hash, r.owner); hashWord(hash, r.id); hashWord(hash, r.group);
            hashWord(hash, r.from); hashWord(hash, r.to); hashWord(hash, r.movementCost);
            hashWord(hash,r.action);hashWord(hash,r.argument);hashWord(hash,r.victimOwner);hashWord(hash,r.victimId);
        }
        for (unsigned i = 0; i < p.spawnPlots.size(); ++i)
        {
            hashWord(hash, i); hashWord(hash, p.spawnPlots[i].size());
            for (unsigned j = 0; j < p.spawnPlots[i].size(); ++j) hashWord(hash, p.spawnPlots[i][j]);
        }
        for(unsigned i=0;i<p.births.size();++i)
        {
            const Birth& b=p.births[i];hashWord(hash,b.owner);hashWord(hash,b.type);hashWord(hash,b.plot);
            hashWord(hash,b.role);hashWord(hash,b.birthmark);hashWord(hash,b.city?1:0);
        }
        return hash;
    }
    inline void prepareStorage(Packet& p)
    {
        p.results.resize(p.animals.size());
        p.spawnPlots.resize(p.rules.size());
        for (unsigned i = 0; i < p.spawnPlots.size(); ++i) p.spawnPlots[i].reserve(p.plots.size());
        if(p.expanded){p.borderDepth.resize(p.plots.size());p.queue.resize(p.plots.size());}
        unsigned births=0;for(unsigned i=0;i<p.classicRequests.size();++i)births+=p.classicRequests[i].count;
        p.births.reserve(births);
    }
    inline int distance(const Packet& p,int a,int b)
    {
        int dx=abs(p.plots[a].x-p.plots[b].x),dy=abs(p.plots[a].y-p.plots[b].y);
        if(p.wrapX)dx=(std::min)(dx,p.width-dx);
        if(p.wrapY)dy=(std::min)(dy,p.height-dy);
        return (std::max)(dx,dy);
    }
    inline void prepareBorders(Packet& p)
    {
        unsigned first=0,last=0;
        for(unsigned i=0;i<p.plots.size();++i)
        {
            p.borderDepth[i]=p.plots[i].owner<0?0:1000000;
            if(!p.borderDepth[i])p.queue[last++]=i;
        }
        while(first<last)
        {
            const int at=p.queue[first++];
            for(int n=0;n<8;++n)
            {
                const int to=p.plots[at].neighbours[n];
                if(to>=0 && p.borderDepth[to]>p.borderDepth[at]+1)
                {p.borderDepth[to]=p.borderDepth[at]+1;p.queue[last++]=to;}
            }
        }
    }
    inline void decideNpc(Packet& p,const Animal& a,Result& r,unsigned& rng)
    {
        if(a.hold)return;
        int goal=-1,goalDistance=1000000;
        if(a.kind>=2)
            for(unsigned i=0;i<p.targets.size();++i)
            {
                const Target& t=p.targets[i];
                if(a.kind==3)
                { if(t.owner!=a.owner || t.job!=2)continue; }
                else if(a.kind==4)
                {
                    if(t.job!=3)continue;
                    bool clear=true;
                    for(unsigned c=0;c<p.cityPlots.size();++c)
                        if(distance(p,t.plot,p.cityPlots[c])<3){clear=false;break;}
                    if(!clear)continue;
                }
                else if(t.owner==a.owner || t.owner>=p.civilizationPlayers || t.owner<0 || t.job>1)continue;
                if(t.domain>=0 && a.domain!=t.domain)continue;
                const int d=distance(p,a.from,t.plot)+(t.city?0:4);
                if(d<goalDistance){goalDistance=d;goal=t.plot;}
            }
        int bestAttack=-1,attackScore=-1;
        for(int i=0;i<a.count;++i)
            if(a.attacks[i])
            {
                const int to=a.destinations[i];
                if(a.kind<2 && p.borderDepth[to]>0 && p.borderDepth[to]>=p.borderDepth[a.from])continue;
                const int own=(std::max)(1,a.strength)*(std::max)(1,a.hp)/(std::max)(1,a.maxHp);
                const int foe=(std::max)(1,a.enemies[i]);
                const int odds=100*own/(std::max)(1,own+foe);
                if(odds >= (a.kind<2?55:35))
                {
                    const int score=odds*100+int(next(rng)%100);
                    if(score>attackScore){bestAttack=i;attackScore=score;}
                }
            }
        if(bestAttack>=0)
        {
            r.action=ATTACK;r.to=a.destinations[bestAttack];r.movementCost=a.costs[bestAttack];
            r.victimOwner=a.victimOwner[bestAttack];r.victimId=a.victimId[bestAttack];return;
        }
        if(a.heal && a.hp*4<a.maxHp*3){r.action=HEAL;return;}
        if(a.found){r.action=FOUND;return;}
        if(a.build>=0){r.action=BUILD;r.argument=a.build;return;}
        if(a.pillage){r.action=PILLAGE;return;}
        if(a.guard)return;
        int best=-1000000000;
        for(int i=0;i<a.count;++i)
        {
            if(a.attacks[i])continue;
            const int to=a.destinations[i];
            if(a.kind<2 && p.borderDepth[to]>0 && p.borderDepth[to]>=p.borderDepth[a.from])continue;
            int score=int(next(rng)%10000)+a.bonuses[i]-p.occupancy[to]*64;
            if(a.kind<2 && p.borderDepth[a.from]>0)score-=p.borderDepth[to]*100000;
            if(goal>=0)score+=(distance(p,a.from,goal)-distance(p,to,goal))*20000;
            score-=a.enemies[i]*128;
            if(score>best){best=score;r.action=MOVE;r.to=to;r.movementCost=a.costs[i];}
        }
    }
    inline bool clearSpawnDistance(const Packet& p,int plot,int distanceLimit,bool city)
    {
        if(distanceLimit<0)return true;
        if(city)
        {
            for(unsigned i=0;i<p.cityPlots.size();++i)
                if(distance(p,plot,p.cityPlots[i])<distanceLimit)return false;
            for(unsigned i=0;i<p.births.size();++i)
                if(p.births[i].city && distance(p,plot,p.births[i].plot)<distanceLimit)return false;
        }
        else for(unsigned i=0;i<p.allUnitPlots.size();++i)
            if(distance(p,plot,p.allUnitPlots[i])<=distanceLimit)return false;
        return true;
    }
    inline void decideBirths(Packet& p)
    {
        p.births.erase(p.births.begin(),p.births.end());
        unsigned rng=p.seed^0xa18e475bu;
        for(unsigned i=0;i<p.classicRequests.size();++i)
        {
            const SpawnRequest& q=p.classicRequests[i];
            if(q.plots.empty() || int(next(rng)%unsigned((std::max)(1,q.rollBound)))>=q.rollLimit)continue;
            for(int n=0;n<q.count;++n)
            {
                int plot=-1;
                if(q.city)
                {
                    int best=-1;
                    for(unsigned j=0;j<q.plots.size();++j)
                    {
                        const int at=q.plots[j];
                        if(!clearSpawnDistance(p,at,q.minDistance,true))continue;
                        int score=p.plots[at].siteValue*4;
                        for(int k=0;k<8;++k)
                        {const int adjacentIndex=p.plots[at].neighbours[k];if(adjacentIndex>=0)score+=p.plots[adjacentIndex].siteValue;}
                        score=score*100+int(next(rng)%500);
                        if(score>best){best=score;plot=at;}
                    }
                }
                else for(int attempt=0;attempt<100 && plot<0;++attempt)
                {
                    const int at=q.plots[next(rng)%q.plots.size()];
                    if(clearSpawnDistance(p,at,q.minDistance,false))plot=at;
                }
                if(plot<0)continue;
                Birth birth;birth.owner=q.owner;birth.type=-1;birth.plot=plot;birth.role=q.role;
                birth.birthmark=int(next(rng)%10000);birth.city=q.city;
                if(!q.city)
                {
                    int best=-1;
                    for(unsigned j=0;j<q.units.size();++j)
                    {
                        const SpawnUnit& u=q.units[j];
                        const int score=u.score+int(next(rng)%500)+u.cargo*(25+int(next(rng)%25));
                        if(score>best){best=score;birth.type=u.type;}
                    }
                    if(birth.type<0)continue;
                }
                p.births.push_back(birth);
            }
        }
    }
    inline void run(Packet& p)
    {
        if(p.expanded)prepareBorders(p);
        if (p.results.size() != p.animals.size()) p.results.resize(p.animals.size());
        for (unsigned i = 0; i < p.animals.size(); ++i)
        {
            const Animal& a = p.animals[i];
            Result& r = p.results[i];
            r.owner = a.owner; r.id = a.id; r.group = a.group;
            r.from = a.from; r.to = a.from; r.movementCost = 0;
            r.action=HOLD;r.argument=-1;r.victimOwner=r.victimId=-1;
            unsigned rng = p.seed ^ (unsigned(a.owner) * 2654435761u) ^ unsigned(a.id);
            int best = -1;
            if(p.expanded)decideNpc(p,a,r,rng);
            else if (!a.hold)
                for (int d = 0; d < a.count; ++d)
                {
                    const int target = a.destinations[d];
                    const int score = 1 + int(next(rng) % 10000u) + a.bonuses[d] - p.occupancy[target] * 64;
                    if (score > best) { best = score; r.to = target; r.movementCost = a.costs[d];r.action=MOVE; }
                }
            // Later animals observe earlier fauna positions in this private state.
            if (r.to != r.from) { --p.occupancy[r.from]; ++p.occupancy[r.to]; }
        }
        if (p.spawnPlots.size() != p.rules.size()) p.spawnPlots.resize(p.rules.size());
        for (unsigned r = 0; r < p.rules.size(); ++r)
        {
            std::vector<int>& out = p.spawnPlots[r]; out.erase(out.begin(), out.end());
            for (unsigned i = 0; i < p.plots.size(); ++i)
                if (matches(p.plots[i], p.rules[r])) out.push_back(i);
        }
        if(p.expanded)decideBirths(p);
        p.checksum = resultChecksum(p);
    }
}
