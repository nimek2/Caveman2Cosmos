#pragma once
#include "WorldCitizenPreview.h"
#include "CvCityAI.h"
#include "CvPlot.h"
#include "CvMap.h"
namespace WorldTurn
{
CitizenPreviewState &captureCitizenPreview(CvCity &city)
{
	CitizenPreviews::Key key(city.getOwner(), city.getID());
	std::map<CitizenPreviews::Key, CitizenPreviewState>::iterator found = active->citizens.cities.find(key);
	if (found != active->citizens.cities.end())
		return found->second;
	CitizenPreviewState state;
	for (int i = 0; i < GC.getNumSpecialistInfos(); ++i)
	{
		state.specialists.push_back(city.getSpecialistCount((SpecialistTypes)i));
		state.forced.push_back(city.getForceSpecialistCount((SpecialistTypes)i));
	}
	for (int i = 0; i < NUM_CITY_PLOTS_4; ++i)
		state.worked.push_back(city.isWorkingPlot(i));
	state.initialSpecialists = state.specialists;
	state.initialWorked = state.worked;
	state.workingPopulation = city.getWorkingPopulation();
	state.specialistPopulation = city.getSpecialistPopulation();
	state.automated = city.isCitizensAutomated();
	for (int i = 0; i < GC.getNumEmphasizeInfos(); ++i)
		state.emphasis.push_back(city.AI_isEmphasize((EmphasizeTypes)i));
	state.initialEmphasis = state.emphasis;
	for (int i = 0; i < GC.getNumSpecialistInfos(); ++i)
		state.specialistEmphasis.push_back(city.AI_isEmphasizeSpecialist((SpecialistTypes)i));
	for (int i = 0; i < NUM_YIELD_TYPES; ++i)
		state.specialYield[i] = static_cast<CvCityAI &>(city).AI_specialYieldMultiplier((YieldTypes)i);
	return active->citizens.cities.insert(std::make_pair(key, state)).first->second;
}
CitizenPreviewState *editCitizenPreview(int owner, int id)
{
	if (!projectingCitizenInput())
		return NULL;
	CvCity *city = GET_PLAYER((PlayerTypes)owner).getCity(id);
	if (!city)
		throw std::runtime_error("Missing citizen-preview city");
	return &captureCitizenPreview(*city);
}
CvCity *previewWorkingCity(const CvPlot &plot, bool &found, bool overrideCity)
{
	found = false;
	if (!inputPresentation())
		return NULL;
	const std::map<int, CitizenPreviews::Key> &cities =
	    overrideCity ? active->citizens.workingOverrides : active->citizens.workingCities;
	std::map<int, CitizenPreviews::Key>::const_iterator i = cities.find(GC.getMap().plotNum(plot.getX(), plot.getY()));
	if (i == cities.end())
		return NULL;
	found = true;
	return i->second.first < 0 ? NULL : GET_PLAYER((PlayerTypes)i->second.first).getCity(i->second.second);
}
bool previewWorkingCityOverride(CvPlot &plot, const CvCity *overrideCity)
{
	if (!projectingCitizenInput())
		return false;
	CvCity *best = plot.getPlotCity();
	if (!best)
		best = const_cast<CvCity *>(overrideCity);
	if (!best && plot.isOwned())
	{
		int bestIndex = -1;
		const int *priority = GC.getCityPlotPriority();
		for (int i = 0; i < NUM_CITY_PLOTS_4; ++i)
		{
			CvPlot *tile = plotCity(plot.getX(), plot.getY(), i);
			CvCity *city = tile ? tile->getPlotCity() : NULL;
			if (city && city->getOwner() == plot.getOwner() &&
			    (!best || priority[i] < priority[bestIndex] ||
			     (priority[i] == priority[bestIndex] &&
			      (city->getGameTurnFounded() < best->getGameTurnFounded() ||
			       (city->getGameTurnFounded() == best->getGameTurnFounded() && city->getID() < best->getID())))))
			{
				best = city;
				bestIndex = i;
			}
		}
	}
	CvCity *old = plot.getWorkingCity();
	if (old && old != best)
	{
		captureCitizenPreview(*old);
		old->setWorkingPlot(old->getCityPlotIndex(&plot), false);
	}
	if (best)
		captureCitizenPreview(*best);
	const int index = GC.getMap().plotNum(plot.getX(), plot.getY());
	active->citizens.workingCities[index] =
	    best ? CitizenPreviews::Key(best->getOwner(), best->getID()) : CitizenPreviews::Key(-1, -1);
	active->citizens.workingOverrides[index] =
	    overrideCity ? CitizenPreviews::Key(overrideCity->getOwner(), overrideCity->getID())
	                 : CitizenPreviews::Key(-1, -1);
	return true;
}
bool previewCitizenMessage(CvMessageData *message)
{
	if (message->getType() != GAMEMESSAGE_DO_TASK)
		return false;
	CvNetDoTask *task = static_cast<CvNetDoTask *>(message);
	const TaskTypes type = task->planningTask();
	if (type != TASK_CHANGE_SPECIALIST && type != TASK_CHANGE_WORKING_PLOT && type != TASK_SET_AUTOMATED_CITIZENS &&
	    type != TASK_CLEAR_WORKING_OVERRIDE && type != TASK_SET_EMPHASIZE && type != TASK_EMPHASIZE_SPECIALIST)
		return false;
	if (task->planningPlayer() != active->owner)
		return true;
	CvCity *city = GET_PLAYER((PlayerTypes)active->owner).getCity(task->planningCity());
	if (!city)
		return true;
	const int data = task->planningData1();
	if ((type == TASK_CHANGE_SPECIALIST || type == TASK_EMPHASIZE_SPECIALIST) &&
	    (data < 0 || data >= GC.getNumSpecialistInfos()))
		return true;
	if (type == TASK_SET_EMPHASIZE && (data < 0 || data >= GC.getNumEmphasizeInfos()))
		return true;
	if ((type == TASK_CHANGE_WORKING_PLOT || type == TASK_CLEAR_WORKING_OVERRIDE) &&
	    (data < 0 || data >= NUM_CITY_PLOTS_4))
		return true;
	captureCitizenPreview(*city);
	// Reuse the real manual/governor allocation logic. Its narrow assignment
	// setters write copies; yields, player totals, events and caches are untouched.
	struct Scope
	{
		bool previous;
		Scope() : previous(active->projectingCitizen)
		{
			active->projectingCitizen = true;
		}
		~Scope()
		{
			active->projectingCitizen = previous;
		}
	};
	{
		Scope scope;
		switch (type)
		{
		case TASK_CHANGE_SPECIALIST:
			city->alterSpecialistCount((SpecialistTypes)data, task->planningData2());
			break;
		case TASK_CHANGE_WORKING_PLOT:
			city->alterWorkingPlot(data);
			break;
		case TASK_CLEAR_WORKING_OVERRIDE:
			city->clearWorkingOverride(data);
			break;
		case TASK_SET_AUTOMATED_CITIZENS:
			city->setCitizensAutomated(task->planningOption());
			break;
		case TASK_SET_EMPHASIZE:
			static_cast<CvCityAI *>(city)->AI_setEmphasize((EmphasizeTypes)data, task->planningOption());
			break;
		case TASK_EMPHASIZE_SPECIALIST:
			static_cast<CvCityAI *>(city)->AI_setEmphasizeSpecialist((SpecialistTypes)data, task->planningOption());
			break;
		default:
			break;
		}
	}
	CvDLLInterfaceIFaceBase *ui = originalDll()->getInterfaceIFace();
	ui->setDirty(CitizenButtons_DIRTY_BIT, true);
	ui->setDirty(ColoredPlots_DIRTY_BIT, true);
	ui->setDirty(InfoPane_DIRTY_BIT, true);
	ui->setDirty(CityScreen_DIRTY_BIT, true);
	ui->setDirty(MiscButtons_DIRTY_BIT, true);
	ui->setDirty(SelectionButtons_DIRTY_BIT, true);
	return true;
}
} // namespace WorldTurn
