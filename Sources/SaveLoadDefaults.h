#pragma once
#include <stdexcept>

// No gameplay defaults are inferred from XML. These tables contain player
// modifier DELTAS whose constructor/reset defaults are the constant zero.
namespace SaveLoadDefaults
{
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
}
