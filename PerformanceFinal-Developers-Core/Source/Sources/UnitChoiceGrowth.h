#pragma once
// Growth is needed on a food-production cache candidate or a full unit scan,
// not on a valid non-food cached result. Lifetime: one AI_bestUnitAI call.
class UnitChoiceGrowth {
    bool known,value;
public:
    UnitChoiceGrowth():known(false),value(false){}
    template<class City,class Player,class Counter> bool get(const City& city,const Player& player,bool ignore,Counter countGoodTiles) {
        if(!known){
            if(!ignore && city.foodDifference(true,true)>0 && city.angryPopulation(1)<1)
                value=city.getPopulation()<player.getTotalPopulation()/player.getNumCities()
                    &&(city.*countGoodTiles)(true,false,100,false)>city.getPopulation();
            known=true;
        }
        return value;
    }
};
