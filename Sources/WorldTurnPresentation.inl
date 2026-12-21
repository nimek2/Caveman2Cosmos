#pragma once
#include "CvInfos.h"
#include "CvPopupInfo.h"
#include "WorldTurnPopup.h"
#include "CvUnit.h"
#include "CvCity.h"
#include "CvDLLPythonIFaceBase.h"
#include "WorldTurnCitizens.inl"
namespace WorldTurn
{
bool deferPlayerPopup(CvPopupInfo *info, int owner, bool front)
{
	if (!holdPopups())
		return false;
	struct Owned : Call
	{
		CvPopupInfo *info;
		int owner;
		bool front;
		Owned() : info(NULL)
		{
		}
		~Owned()
		{
			delete info;
		}
		void execute()
		{
			CvPopupInfo *value = info;
			info = NULL;
			GET_PLAYER((PlayerTypes)owner).addPopup(value, front);
		}
	};
	Owned *call = new Owned;
	call->info = info;
	call->owner = owner;
	call->front = front;
	queuePopup(call, "player::addPopup");
	return true;
}
static int inputSelectionOwner = -1, inputSelectionUnit = -1;
void rememberInputSelection(int owner)
{
	CvUnit *unit = originalDll()->getInterfaceIFace()->getHeadSelectedUnit();
	inputSelectionOwner = owner;
	inputSelectionUnit = unit && unit->getOwner() == owner ? unit->getID() : -1;
}
bool previewCityMessage(CvMessageData *message)
{
	const bool push = message->getType() == GAMEMESSAGE_PUSH_ORDER;
	if (!push && message->getType() != GAMEMESSAGE_POP_ORDER)
		return false;
	CvNetPushOrder *add = push ? static_cast<CvNetPushOrder *>(message) : NULL;
	CvNetPopOrder *remove = push ? NULL : static_cast<CvNetPopOrder *>(message);
	const int owner = push ? add->planningPlayer() : remove->planningPlayer();
	const int id = push ? add->planningCity() : remove->planningCity();
	if (owner != active->owner)
		return true;
	CvCity *city = GET_PLAYER((PlayerTypes)owner).getCity(id);
	if (!city)
		return true;
	active->cityPreview.capture(owner, id, city->getOrderQueueForRead());
	if (push)
	{
		const int data = add->planningData();
		const bool save = add->planningAlt();
		OrderData order;
		switch (add->planningOrder())
		{
		case ORDER_TRAIN:
			if (data < 0 || data >= GC.getNumUnitInfos())
				return true;
			order = OrderData::createUnitOrder((UnitTypes)data, GC.getUnitInfo((UnitTypes)data).getDefaultUnitAIType(),
			                                   0xFFFF, 0, (UnitAITypes)0xFF, save);
			break;
		case ORDER_CONSTRUCT:
			if (data < 0 || data >= GC.getNumBuildingInfos())
				return true;
			order = OrderData::createBuildingOrder((BuildingTypes)data, save);
			break;
		case ORDER_CREATE:
			if (data < 0 || data >= GC.getNumProjectInfos())
				return true;
			order = OrderData::createProjectOrder((ProjectTypes)data, save);
			break;
		case ORDER_MAINTAIN:
			if (data < 0 || data >= GC.getNumProcessInfos())
				return true;
			order = OrderData::createProcessOrder((ProcessTypes)data, save);
			break;
		case ORDER_LIST:
			order = OrderData(ORDER_LIST, data, 0, save);
			break;
		default:
			return true;
		}
		active->cityPreview.push(owner, id, order, !(add->planningShift() || add->planningCtrl()),
		                         add->planningShift());
	}
	else
		active->cityPreview.pop(owner, id, remove->planningIndex());
	CvDLLInterfaceIFaceBase *ui = originalDll()->getInterfaceIFace();
	ui->setDirty(InfoPane_DIRTY_BIT, true);
	ui->setDirty(CityScreen_DIRTY_BIT, true);
	ui->setDirty(SelectionButtons_DIRTY_BIT, true);
	return true;
}
void previewMessage(CvMessageData *message)
{
	if (previewCitizenMessage(message))
		return;
	if (previewCityMessage(message))
		return;
	if (message->getType() != GAMEMESSAGE_DO_COMMAND)
		return;
	CvNetDoCommand *command = static_cast<CvNetDoCommand *>(message);
	if (command->planningPlayer() != active->owner || command->planningCommand() != COMMAND_PROMOTION ||
	    command->planningAll() || command->planningData2() >= 0)
		return;
	const int promotion = command->planningData1();
	if (promotion < 0 || promotion >= GC.getNumPromotionInfos())
		return;
	CvUnit *unit = GET_PLAYER((PlayerTypes)active->owner).getUnit(command->planningUnit());
	if (!unit || !unit->canPromote((PromotionTypes)promotion, -1) ||
	    GC.getPromotionInfo((PromotionTypes)promotion).isLeader())
		return;
	active->preview.add(active->owner, unit->getID(), promotion, unit->getRetrainsAvailable() == 0);
	// Input may arrive during the normal EXE frame while the worker remains
	// parked. Invalidate the usual panels without entering a nested update.
	CvDLLInterfaceIFaceBase *ui = originalDll()->getInterfaceIFace();
	ui->setDirty(UnitInfo_DIRTY_BIT, true);
	ui->setDirty(InfoPane_DIRTY_BIT, true);
	ui->setDirty(SelectionButtons_DIRTY_BIT, true);
	ui->setDirty(PlotListButtons_DIRTY_BIT, true);
}
void prepareInputPresentation()
{
	CvDLLInterfaceIFaceBase *ui = originalDll()->getInterfaceIFace();
	if (!ui->getHeadSelectedUnit() && inputSelectionOwner == active->owner && inputSelectionUnit >= 0)
	{
		CvUnit *unit = GET_PLAYER((PlayerTypes)inputSelectionOwner).getUnit(inputSelectionUnit);
		if (unit)
			ui->selectUnit(unit, true, false, false);
	}
}
void redrawInputPresentation()
{
	CvDLLInterfaceIFaceBase *ui = originalDll()->getInterfaceIFace();
	ui->setDirty(UnitInfo_DIRTY_BIT, true);
	ui->setDirty(InfoPane_DIRTY_BIT, true);
	ui->setDirty(SelectionButtons_DIRTY_BIT, true);
	ui->setDirty(PlotListButtons_DIRTY_BIT, true);
	// Existing native/Python main-interface redraw, with the worker stopped and
	// simulation re-entry blocked by rpcDepth/pending. No Python worker thread.
	CyArgsList args;
	args.add(99); // CvScreenEnums.MAIN_INTERFACE in this pinned tree.
	if (!originalDll()->getPythonIFace()->callFunction("CvScreensInterface", "forceScreenRedraw",
	                                                   args.makeFunctionArgs()))
		throw std::runtime_error("Buffered-input interface redraw failed");
	originalDll()->callUpdater();
}
} // namespace WorldTurn
