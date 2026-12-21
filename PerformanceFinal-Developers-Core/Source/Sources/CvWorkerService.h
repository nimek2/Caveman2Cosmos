#pragma once

#ifndef CV_WORKER_SERVICE
#define CV_WORKER_SERVICE

#include <vector>

class CvPlot;
class CvCity;
class CvBuildInfo;
class CvUnitAI;

class CvWorkerService
{
public:
	static bool ShouldImproveCity(CvCity* targetCity);
	static bool UsesCityJobs(const CvUnitAI& worker);
	static void GetRoadUpgradeJobs(const CvUnitAI& worker, bool yieldOnly, std::vector<int>& jobs);
	static bool ReserveCityJob(CvUnitAI& worker, CvPlot*& plot, BuildTypes& build);
	static void FinishCityJobAssignment(int map, int owner, int unit, bool started);
	static void ResetCityJobs();
	static bool ImproveBonus(CvUnitAI* unit, int allowedMovementTurns = 4);
	static bool IsPlotValid(CvUnit* unit, CvPlot* plot);
	static BuildTypes GetFastestBuildForImprovementType(const CvPlayer& player, const ImprovementTypes improvementType, const CvPlot* plot,const CvUnitAI* unit = NULL, bool includeCurrentImprovement = true);
};

#endif
