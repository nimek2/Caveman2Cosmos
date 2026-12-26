#pragma once
class CvPopupInfo;
class CvPopup;
class CvDiploParameters;
namespace WorldTurn {
// Transfers the ordinary addPopup ownership only if the world is pending.
bool deferPlayerPopup(CvPopupInfo* info,int owner,bool front);
bool launchDecision(CvPopup* popup);
bool bufferDiplomacy(CvDiploParameters* params,int owner);
}
