#pragma once
#include <algorithm>
#include <cstdlib>
#include <map>
#include <stdexcept>
#include <vector>

// No gameplay defaults are inferred from XML. These tables contain player
// modifier DELTAS whose constructor/reset defaults are the constant zero.
namespace SaveLoadDefaults
{
    inline bool requested(const char* name)
    {
        const char* value = getenv(name);
        return !(value && value[0] == '0' && value[1] == 0);
    }
    struct Options
    {
        bool freshPlots, promotions, blocks;
        Options():freshPlots(requested("C2C_SAVE_DEFAULTS_RESET")),
            promotions(requested("C2C_SAVE_DEFAULTS_PROMOTIONS")),
            blocks(requested("C2C_SAVE_DEFAULTS_BLOCKS")){}
    };
    inline const Options& options(){static Options value;return value;}
    enum Table
    {
        TerrainYield = 1, BonusCommerce = 2, SpecialistPercent = 4,
        SpecialistExtraYield = 8, ImprovementYield = 16,
        SpecialistExtraCommerce = 32, AllTables = 63
    };
    inline void validateMask(int mask)
    {
        if(mask < 0 || (mask & ~AllTables))throw std::invalid_argument("Invalid default player table mask");
    }
    inline bool allZero(int* const* values,int rows,int columns)
    {
        for(int r=0;r<rows;++r)for(int c=0;c<columns;++c)if(values[r][c]!=0)return false;
        return true;
    }
    struct PromotionRule
    {
        int line, priority;bool removeAfterSet, eligibleLine;
        PromotionRule(int l,int p,bool remove,bool eligible):line(l),priority(p),removeAfterSet(remove),eligibleLine(eligible){}
    };
    inline void promotionFlags(const std::vector<PromotionRule>& rules,std::vector<unsigned char>& keep)
    {
        std::map<int,int> minimum;
        for(size_t i=0;i<rules.size();++i)
        {
            const PromotionRule& r=rules[i];
            std::map<int,int>::iterator at=minimum.find(r.line);
            if(at==minimum.end())minimum.insert(std::make_pair(r.line,r.priority));
            else if(r.priority<at->second)at->second=r.priority;
        }
        keep.resize(rules.size());
        for(size_t i=0;i<rules.size();++i)
        {
            const PromotionRule& r=rules[i];
            // Preserve the existing reader exactly: its lower-priority scan
            // sets the CURRENT promotion, including the remove-after-set case.
            keep[i]=!r.removeAfterSet || (r.line!=-1 && r.eligibleLine && minimum[r.line]<r.priority);
        }
    }
    inline void canonicalPromotions(std::vector<int>& values)
    {
        std::sort(values.begin(),values.end());
        values.erase(std::unique(values.begin(),values.end()),values.end());
    }
    // Save deserialization is serial: the existing wrapper and scratch buffers
    // are shared. A scope is lazy, reset per player, and restores nested callers.
    // No XML-derived result is retained across load sessions or player scopes.
    class PromotionScope
    {
        PromotionScope* previous;bool owner;
        static PromotionScope*& active(){static PromotionScope* value=NULL;return value;}
        PromotionScope(const PromotionScope&);PromotionScope&operator=(const PromotionScope&);
    public:
        bool built;std::vector<unsigned char> keep;
        explicit PromotionScope(bool fresh=false):previous(active()),owner(fresh||!active()),built(false)
        {if(owner)active()=this;}
        ~PromotionScope(){if(owner)active()=previous;}
        PromotionScope& cache(){return *active();}
    };
}
