#pragma once
#include <map>
class CvPlot;
// Single owner: simulation owns writes until world publication; paging owns
// draining afterwards. Never call engine code or retain engine entity pointers.
namespace PlotRefresh {
// Record successful native writes, so an unchanged minimap output is skipped
// by value, rather than treating every update request as a visual change.
void minimapPublished(int mode,int x,int y,int color,float alpha);
bool deferMinimap(CvPlot& plot,int color);
enum Layer { LAYOUT=1, FLAG=2, SYMBOLS=4, FEATURE=8, ROUTE=16, RIVER=32, MINIMAP=64, TERRAIN=128, HEIGHTS=256, TEXTURES=512, LIGHT=1024, DARK=2048, BLACK=4096, FOG=LIGHT|DARK|BLACK };
template<class Key> class Queue {
public:
 typedef std::map<Key,unsigned> Entries;
 Entries entries;unsigned requested,coalesced,applied,outside,unchanged;
 Queue():requested(0),coalesced(0),applied(0),outside(0),unchanged(0){}
 void add(Key key,unsigned bits){++requested;unsigned& prior=entries[key];if(prior)++coalesced;prior|=bits;}
 void fog(Key key,unsigned mode){++requested;unsigned& prior=entries[key];if(prior)++coalesced;prior=(prior&~FOG)|mode;}
 void remove(Key key,unsigned bits){typename Entries::iterator i=entries.find(key);if(i==entries.end())return;i->second&=~bits;if(!i->second)entries.erase(i);}
 void reset(){entries.clear();counters();}
 void counters(){requested=coalesced=applied=outside=unchanged=0;}
};
}
