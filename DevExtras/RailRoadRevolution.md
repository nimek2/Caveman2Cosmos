# Rail Road Revolution — implementation in progress

Base: master cdfe6d817. Standalone branch: RailRoadRevolution.

Authorized rules:
- Optional, default-on GAMEOPTION_MAP_RAIL_ROAD_REVOLUTION.
- Independent road and railway layers; rail upgrades replace only rail.
- Railroad/Electric Railroad/Maglev/Vactrain/Gravity Train/Jumplane are rail; Highway remains road.
- All units may use primary roads, subject to normal border/domain legality.
- Railway movement is restricted to the same team, independent of stations.
- In routeRev, active appropriate stations gate freight; fallback uses the actual underlying road.
- No railway plot yield bonuses; existing road yields remain.
- Old saves opt in through a popup, then full recalc migrates legacy rail and supplies a technology-valid underlying Highway/Paved Road. New railway construction never grants a free road.
- Workers should prioritize useful city/settlement/resource connections rather than blanket railway construction.

Deliverables: standalone module + tests/build; merge into routeRev preserving dirty work; recalculated benchmark copies of the largest save and Snofru; log pathfinding/workers/economy; measured optimization passes and commits. Never move/delete original player saves.

Storage cleanup explicitly authorized by user: generated repack fixture and inactive MemoryData generation removed after FPK verification; Memory branch retained. Audit: root Build/RailRoadRevolution-cleanup-2026-10-23.
