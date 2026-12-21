#pragma once
class CvPopupInfo;
namespace WorldTurn
{
// Transfers the ordinary addPopup ownership only if the world is pending.
bool deferPlayerPopup(CvPopupInfo *info, int owner, bool front);
} // namespace WorldTurn
