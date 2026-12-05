# Master integration, 5 December 2026

Merge master `29b8a04875d720de1809809d7f6af52a6a36739a` into
performanceFinal `e2929da963e7286efa87575bc2b099b5313263b8`.

Preserve performanceFinal's caches, Fluid city previews, viewport/minimap,
recalculation and V4/V5 save compatibility. Bring in upstream territory-incursion
rules, deterministic plot hashes, path queue lifetime fixes and the current
save-loading, arithmetic, AI and asset updates. Clear queued path references
before reusing the allocation pools, retaining the constant-time queue reset.

Validation before committing: 33 targeted native/source regression suites pass
with Clang 23. Test fixtures now recognize the canonical research-progress
write tag, current helper methods, sparse artwork and deterministic coordinate
hashes. Frontier comparisons use the same hash for both algorithms because the
upstream hash change intentionally changes historical pointer traversal order.

All 67 production translation units rebuilt with Clang 23.1.6, x86 legacy
VC7.1 STL/CRT ABI, Full LTO and retained standard PGO/CS-PGO profiles. DLL SHA256:
`efad884a3949b53557c14bfbc76929078170846a8a0a80b396b84add3436c662`.
Normal save/autosave paths are enabled; no private benchmark hooks are shipped.
This merge makes no new performance timing claim.

Release artifacts and subsequent package/save smoke evidence are recorded in
`Build/PerformanceFinalMasterForum_2026-12-05`. Forum overlays require the
complete current C2C master above; they do not supply unrelated base artwork
or gameplay modules. Install Assets and Engine together, preserving user saves
and settings. The Developers archive contains matching symbols, source patches,
compiler compatibility inputs, profiles and a portable rebuild recipe.
