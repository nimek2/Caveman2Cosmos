#pragma once
// Literal original integer math;only getter expressions and observer macro replaced.
#include <algorithm>
namespace CitizenYieldKernel {
enum Field {EmphasizeYield,FoodProduction,CanPopRush,BaseYield,YieldModifier,CommerceModifier,CommercePercent,FoodDifference,Food,GrowthThreshold,GoodHealth,BadHealth,NoUnhappiness,Happy,Unhappy,Population,ExtraFreeSpecialists,WorkingPopulation,FoodConsumption,YieldRate,Human,BestYield,EmphasizePeople,MilitaryHappiness,PlayerCities,NoMilitaryAnger,AngerDivisor,HurryAnger,HurryLength,ConscriptAnger,ConscriptLength,DefyAnger,DefyLength,GoodTiles,GoodSpecialists,SpecialMultiplier,FoodKept,HurryCost,Production,FoodPerPop,CommerceWeight,EmphasizeCommerce,CultureLevel,AverageMultiplier,FIELD_COUNT};
enum { ARG_COUNT=4,SLOT_COUNT=FIELD_COUNT*ARG_COUNT };
inline int range(int x,int a,int b){return std::max(a,std::min(b,x));}
inline const char* fieldName(int f){static const char* names[]={"EmphasizeYield","FoodProduction","CanPopRush","BaseYield","YieldModifier","CommerceModifier","CommercePercent","FoodDifference","Food","GrowthThreshold","GoodHealth","BadHealth","NoUnhappiness","Happy","Unhappy","Population","ExtraFreeSpecialists","WorkingPopulation","FoodConsumption","YieldRate","Human","BestYield","EmphasizePeople","MilitaryHappiness","PlayerCities","NoMilitaryAnger","AngerDivisor","HurryAnger","HurryLength","ConscriptAnger","ConscriptLength","DefyAnger","DefyLength","GoodTiles","GoodSpecialists","SpecialMultiplier","FoodKept","HurryCost","Production","FoodPerPop","CommerceWeight","EmphasizeCommerce","CultureLevel","AverageMultiplier"};return f>=0&&f<FIELD_COUNT?names[f]:"invalid";}
template<class Reader> int score(Reader& r,short* piYields,short* piCommerceYields,bool bAvoidGrowth,bool bRemove,bool bIgnoreFood,bool bIgnoreGrowth,bool bIgnoreStarvation,bool bWorkerOptimization)
{


	const int iBaseProductionValue = 15;
	const int iBaseCommerceValue[NUM_COMMERCE_TYPES] = { 7,10,7,7 };

	const int iMaxFoodValue = (3 * iBaseProductionValue) - 1;

	int aiYields[NUM_YIELD_TYPES];
	int aiCommerceYieldsTimes100[NUM_COMMERCE_TYPES];

	bool bEmphasizeFood = r.read(EmphasizeYield,YIELD_FOOD);
	bool bFoodIsProduction = r.read(FoodProduction,0);
	bool bCanPopRush = r.read(CanPopRush,0);

	for (int iJ = 0; iJ < NUM_COMMERCE_TYPES; iJ++)
	{
		aiCommerceYieldsTimes100[iJ] = 0;
	}

	for (int iI = 0; iI < NUM_YIELD_TYPES; iI++)
	{
		if (piYields[iI] == 0)
		{
			aiYields[iI] = 0;
		}
		else
		{


			int iOldCityYield = r.read(BaseYield,(YieldTypes)iI);

			int iNewCityYield = (bRemove ? (iOldCityYield - piYields[iI]) : (iOldCityYield + piYields[iI]));
			const int iModifier = r.read(YieldModifier,(YieldTypes)iI);

			iNewCityYield = iNewCityYield * iModifier / 100;
			iOldCityYield = iOldCityYield * iModifier / 100;



			aiYields[iI] = (bRemove ? (iOldCityYield - iNewCityYield) : (iNewCityYield - iOldCityYield));
		}
	}

	for (int iJ = 0; iJ < NUM_COMMERCE_TYPES; iJ++)
	{
		int iModifier = r.read(CommerceModifier,(CommerceTypes)iJ);

		int iCommerceTimes100 = aiYields[YIELD_COMMERCE] * r.read(CommercePercent,(CommerceTypes)iJ);
		if (piCommerceYields != NULL)
		{
			iCommerceTimes100 += piCommerceYields[iJ] * 100;
		}
		aiCommerceYieldsTimes100[iJ] += (iCommerceTimes100 * iModifier) / 100;
	}


	aiYields[YIELD_COMMERCE] = 0;
	for (int iJ = 0; iJ < NUM_COMMERCE_TYPES; iJ++)
	{
		aiYields[YIELD_COMMERCE] += aiCommerceYieldsTimes100[iJ] / 100;
	}

	int iValue = 0;
	int iSlaveryValue = 0;

	int iFoodGrowthValue = 0;
	int iFoodGPPValue = 0;

	if (!bIgnoreFood && aiYields[YIELD_FOOD] != 0)
	{


		iValue += (aiYields[YIELD_FOOD] * 1);

		int iFoodPerTurn = (r.read(FoodDifference,0) - ((bRemove) ? aiYields[YIELD_FOOD] : 0));
		int iFoodLevel = r.read(Food,0);
		int iFoodToGrow = r.read(GrowthThreshold,0);
		int iHealthLevel = r.read(GoodHealth,0) - r.read(BadHealth,0);
		int iHappinessLevel = (r.read(NoUnhappiness,0) ? std::max(3, iHealthLevel + 5) : r.read(Happy,0) - r.read(Unhappy,0));
		int iPopulation = r.read(Population,0);
		int	iExtraPopulationThatCanWork = std::min(iPopulation - range(-iHappinessLevel, 0, iPopulation) + std::min(0, r.read(ExtraFreeSpecialists,0)), NUM_CITY_PLOTS) - r.read(WorkingPopulation,0) + ((bRemove) ? 1 : 0);

		int iConsumptionByPopulation = r.read(FoodConsumption,0);

		int iAdjustedFoodDifference = (r.read(YieldRate,YIELD_FOOD) + std::min(0, iHealthLevel)) - iConsumptionByPopulation;


		if (!bIgnoreStarvation)
		{
			int iStarvingAllowance = 0;
			if (bAvoidGrowth && !r.read(Human,0))
			{
				iStarvingAllowance = std::max(0, (iFoodLevel - std::max(1, ((9 * iFoodToGrow) / 10))));
			}

			if ((iStarvingAllowance < 1) && (iFoodLevel > ((iFoodToGrow * 75) / 100)))
			{
				iStarvingAllowance = 1;
			}


			if ((iFoodPerTurn + iStarvingAllowance) < 0)
			{

				if (std::max(0, iExtraPopulationThatCanWork * aiYields[YIELD_FOOD]) >= -iFoodPerTurn)
				{

					int iHighFoodThreshold = std::min(r.read(BestYield,YIELD_FOOD), iConsumptionByPopulation + 1);
					if (iFoodPerTurn <= (r.read(EmphasizePeople,0) ? 0 : -iHighFoodThreshold) && aiYields[YIELD_FOOD] >= iHighFoodThreshold)
					{

						iValue += 2048 * std::min(aiYields[YIELD_FOOD], -iFoodPerTurn);
					}
					else
					{


						iValue += 2048;
					}
				}
				else
				{

					iValue += 32 * std::min(aiYields[YIELD_FOOD], -iFoodPerTurn);
				}
			}
		}


		if (bWorkerOptimization || !bFoodIsProduction)
		{
			if (!bAvoidGrowth)
			{
				int iPopToGrow = 0;


				if (bWorkerOptimization || (!bIgnoreGrowth))
				{




					iFoodPerTurn += (iExtraPopulationThatCanWork * iConsumptionByPopulation);


					if (iHappinessLevel < 10)
					{


						if (r.read(MilitaryHappiness,0) == 0)
						{
							if (r.read(PlayerCities,0) > 2)
							{
								iHappinessLevel += ((r.read(NoMilitaryAnger,0) * (iPopulation + 1)) / r.read(AngerDivisor,0));
							}
						}


						const int kMaxHappyIncrease = 2;


						int iNewFoodPerTurn = iFoodPerTurn + aiYields[YIELD_FOOD] - iConsumptionByPopulation;
						if ((iHappinessLevel + kMaxHappyIncrease) > 0 && iNewFoodPerTurn > 0)
						{
							int iApproxTurnsToGrow = (iNewFoodPerTurn > 0) ? ((iFoodToGrow - iFoodLevel) / iNewFoodPerTurn) : MAX_INT;


							int iHurryAngerTimer = r.read(HurryAnger,0);
							if (iHurryAngerTimer > 0)
							{
								int iTurnsUntilAngerIsReduced = iHurryAngerTimer % r.read(HurryLength,0);


								if (iTurnsUntilAngerIsReduced <= iApproxTurnsToGrow)
								{
									iHappinessLevel++;
								}
							}


							int iConscriptAngerTimer = r.read(ConscriptAnger,0);
							if (iConscriptAngerTimer > 0)
							{
								int iTurnsUntilAngerIsReduced = iConscriptAngerTimer % r.read(ConscriptLength,0);


								if (iTurnsUntilAngerIsReduced <= iApproxTurnsToGrow)
								{
									iHappinessLevel++;
								}
							}


							int iDefyResolutionAngerTimer = r.read(DefyAnger,0);
							if (iDefyResolutionAngerTimer > 0)
							{
								int iTurnsUntilAngerIsReduced = iDefyResolutionAngerTimer % r.read(DefyLength,0);


								if (iTurnsUntilAngerIsReduced <= iApproxTurnsToGrow)
								{
									iHappinessLevel++;
								}
							}
						}
					}

					if (bEmphasizeFood)
					{

						iHealthLevel += 5;
						iHappinessLevel += 2;
					}

					bool bBarFull = (iFoodLevel + iFoodPerTurn  > ((90 * iFoodToGrow) / 100));

					iPopToGrow = std::max(0, iHappinessLevel);
					int iGoodTiles = r.read(GoodTiles,iHealthLevel > 0);
					iGoodTiles += r.read(GoodSpecialists,iHealthLevel > 0);
					iGoodTiles += bBarFull ? 0 : 1;

					if (!bEmphasizeFood)
					{
						iPopToGrow = std::min(iPopToGrow, iGoodTiles + ((bRemove) ? 1 : 0));
					}


					bool bFillingBar = false;
					if (iPopToGrow == 0 && iHappinessLevel >= 0 && iGoodTiles >= 0 && iHealthLevel >= 0)
					{
						if (!bBarFull)
						{
							if (r.read(SpecialMultiplier,YIELD_PRODUCTION) < 50)
							{
								bFillingBar = true;
							}
						}
					}

					if (r.read(Population,0) < 3)
					{
						iPopToGrow = std::max(iPopToGrow, 3 - r.read(Population,0));
						iPopToGrow += 2;
					}


					if (iPopToGrow > 0 || bFillingBar)
					{


						iFoodGrowthValue = aiYields[YIELD_FOOD];
						if (iHealthLevel < (bFillingBar ? 0 : 1))
						{
							iFoodGrowthValue--;
						}



						int iFactorPopToGrow;

						if (iPopToGrow < 1 || bFillingBar)
							iFactorPopToGrow = 20 - (10 * (iFoodLevel + iFoodPerTurn + aiYields[YIELD_FOOD])) / iFoodToGrow;
						else if (iPopToGrow < 7)
							iFactorPopToGrow = 17 + 3 * iPopToGrow;
						else
							iFactorPopToGrow = 41;

						iFoodGrowthValue *= iFactorPopToGrow;




						int iHighGrowthThreshold = 2 + std::max(std::max(0, 5 - r.read(Population,0)), (iPopToGrow + 1) / 2);
						if (bEmphasizeFood)
						{
							iHighGrowthThreshold *= 2;
						}

						if (iFoodPerTurn > iHighGrowthThreshold)
						{
							iFoodGrowthValue *= 25 + ((75 * iHighGrowthThreshold) / iFoodPerTurn);
							iFoodGrowthValue /= 100;
						}
					}
				}


				if ((r.read(Human,0)) && ((iPopToGrow > 0) || bCanPopRush))
				{

					int iTempValue = std::max(0, 30 * aiYields[YIELD_FOOD] - 15 * iConsumptionByPopulation);
					iTempValue *= std::max(0, 3 * iConsumptionByPopulation - iAdjustedFoodDifference);
					iTempValue /= 3 * std::max(1, iConsumptionByPopulation);
					if (iHappinessLevel < 0)
					{
						iTempValue *= 2;
						iTempValue /= 1 + 2 * -iHappinessLevel;
					}
					iFoodGrowthValue += iTempValue;
				}

				if (bCanPopRush && (iHappinessLevel > 0))
				{
					iSlaveryValue = 30 * 14 * std::max(0, aiYields[YIELD_FOOD] - ((iHealthLevel < 0) ? 1 : 0));
					iSlaveryValue /= std::max(10, r.read(GrowthThreshold,0) * (100 - r.read(FoodKept,0)));

					iSlaveryValue *= 100;
					iSlaveryValue /= r.read(HurryCost,0);

					iSlaveryValue *= iConsumptionByPopulation * 2;
					iSlaveryValue /= iConsumptionByPopulation * 2 + std::max(1, iAdjustedFoodDifference);
				}


				if ((iExtraPopulationThatCanWork > 1) && r.read(EmphasizePeople,0))
				{
					int iAdjust = iConsumptionByPopulation;
					if (iFoodPerTurn == 0)
					{
						iAdjust -= 1;
					}
					iFoodGPPValue += std::max(0, aiYields[YIELD_FOOD] - iAdjust) * std::max(0, (12 + 5 * std::min(0, iHappinessLevel)));
				}
			}
		}
	}


	int iProductionValue = 0;
	int iCommerceValue = 0;
	int iFoodValue = std::min(iFoodGrowthValue, iMaxFoodValue * aiYields[YIELD_FOOD]);

	int adjustedYIELD_PRODUCTION = (((bFoodIsProduction) ? aiYields[YIELD_FOOD] : 0) + aiYields[YIELD_PRODUCTION]);


	iProductionValue += (adjustedYIELD_PRODUCTION * iBaseProductionValue);
	if (!r.read(Production,0) && !r.read(Human,0))
	{
		iProductionValue /= 2;
	}







	if (aiYields[YIELD_PRODUCTION] > 0)
	{
		if (!bFoodIsProduction && r.read(Production,0))
		{
			if (r.read(FoodDifference,0) >= r.read(FoodPerPop,0))
			{
				if (r.read(YieldRate,YIELD_PRODUCTION) < (1 + r.read(Population,0) / 3))
				{
					iValue += 128 + 8 * aiYields[YIELD_PRODUCTION];
				}
			}
		}
	}






	for (int iI = 0; iI < NUM_COMMERCE_TYPES; iI++)
	{
		if (aiCommerceYieldsTimes100[iI] != 0)
		{
			int iCommerceWeight = r.read(CommerceWeight,(CommerceTypes)iI);
			if (r.read(EmphasizeCommerce,(CommerceTypes)iI))
			{
				iCommerceWeight *= 200;
				iCommerceWeight /= 100;
			}
			if (iI == COMMERCE_CULTURE)
			{
				if (r.read(CultureLevel,0) <= (CultureLevelTypes)1)
				{
					iCommerceValue += (15 * aiCommerceYieldsTimes100[iI]) / 100;
				}
			}






			iCommerceValue += (iCommerceWeight * (aiCommerceYieldsTimes100[iI] * iBaseCommerceValue[iI])) / 10000;
		}
	}


	if ((iSlaveryValue > 0) && (iSlaveryValue > iFoodValue))
	{

		iFoodValue = 0;
	}
	else
	{

		iSlaveryValue = 0;
	}

	iFoodValue += iFoodGPPValue;
















	if (r.read(EmphasizeYield,YIELD_PRODUCTION))
	{
		iProductionValue *= 130;
		iProductionValue /= 100;

		if (r.read(FoodProduction,0))
		{
			iFoodValue *= 130;
			iFoodValue /= 100;
		}

		if (!r.read(EmphasizeYield,YIELD_COMMERCE) && iCommerceValue > 0)
		{
			iCommerceValue *= 60;
			iCommerceValue /= 100;
			iCommerceValue = std::max(1, iCommerceValue);
		}
		if (!r.read(EmphasizeYield,YIELD_FOOD) && iFoodValue > 0)
		{
			iFoodValue *= 75;
			iFoodValue /= 100;
			iFoodValue = std::max(1, iFoodValue);
		}
	}
	if (r.read(EmphasizeYield,YIELD_FOOD))
	{
		if (!r.read(FoodProduction,0))
		{
			iFoodValue *= 130;
			iFoodValue /= 100;
			iSlaveryValue *= 130;
			iSlaveryValue /= 100;
		}
	}
	if (r.read(EmphasizeYield,YIELD_COMMERCE))
	{
		iCommerceValue *= 130;
		iCommerceValue /= 100;
		if (!r.read(EmphasizeYield,YIELD_PRODUCTION) && iProductionValue > 0)
		{
			iProductionValue *= 75;
			iProductionValue /= 100;
			iProductionValue = std::max(1, iProductionValue);
		}
		if (!r.read(EmphasizeYield,YIELD_FOOD) && iFoodValue > 0)
		{

			if (!r.read(EmphasizeYield,YIELD_PRODUCTION))
			{
				iFoodValue *= 80;
				iFoodValue /= 100;
				iFoodValue = std::max(1, iFoodValue);
			}
		}
	}

	if (iProductionValue > 0)
	{
		if (r.read(FoodProduction,0))
		{
			iProductionValue *= 100 + (bWorkerOptimization ? 0 : r.read(SpecialMultiplier,YIELD_PRODUCTION));
			iProductionValue /= 100;
		}
		else
		{
			iProductionValue += iSlaveryValue;
			iProductionValue *= (100 + (bWorkerOptimization ? 0 : r.read(SpecialMultiplier,YIELD_PRODUCTION)));

			iProductionValue /= r.read(AverageMultiplier,YIELD_PRODUCTION);
		}

		iValue += std::max(1, iProductionValue);
	}

	if (iCommerceValue > 0)
	{
		iCommerceValue *= (100 + (bWorkerOptimization ? 0 : r.read(SpecialMultiplier,YIELD_COMMERCE)));
		iCommerceValue /= r.read(AverageMultiplier,YIELD_COMMERCE);
		iValue += std::max(1, iCommerceValue);
	}

	if (iFoodValue > 0)
	{
		iFoodValue *= 100;
		iFoodValue /= r.read(AverageMultiplier,YIELD_FOOD);
		iValue += std::max(1, iFoodValue);
	}




	return iValue;
}
}
