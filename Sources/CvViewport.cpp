
#include "FProfiler.h"

#include "CvGameCoreDLL.h"
#include "MapUnits.h"
#include "SceneRedraw.h"
#include "CvBugOptions.h"
#include "CvBonusInfo.h"
#include "CvImprovementInfo.h"
#include "DynamicViewportOptions.h"
#include "CvCity.h"
#include "CvDLLEntityIFaceBase.h"
#include "CvDLLEngineIFaceBase.h"
#include "CvDLLInterfaceIFaceBase.h"
#include "CvDLLFAStarIFaceBase.h"
#include "CvDLLPythonIFaceBase.h"
#include "CvDLLUtilityIFaceBase.h"
#include "CvGameAI.h"
#include "CvGameCoreUtils.h"
#include "CvGlobals.h"
#include "CvInfos.h"
#include "CvMap.h"
#include "CvMessageControl.h"
#include "CvPlayerAI.h"
#include "CvPlot.h"
#include "CvPython.h"
#include "CvSelectionGroup.h"
#include "CvUnit.h"
#include "CvViewport.h"
#include "RollingCameraScroll.h"
#include "GraphicsPagingWindow.h"
#include "RollingWorldEdge.h"
#include "RollingUnitIndicatorGuard.h"
#include "RollingUnitIndicatorReturn.h"
#include "Stopwatch.h"
#include "WorldTurnRpc.h"
#include "MapFlags.h"
#include "Win32.h"

#include <cmath>
#include <deque>
#include <psapi.h>
#include "OffscreenInterfacePath.inl"
#include "RollingTerrainMaterials.h"

namespace DynamicViewportOptions
{
    Startup& startup() { static Startup options; return options; }
    const Settings& get() { return startup().settings; }
    bool fastTerrainRedraw() { return startup().captured && get().fastTerrainRedraw; }
}

namespace LandscapeOverlays { static void configure(bool adaptive, bool terrain, bool units); }

void CvViewport::configureStartupOptions()
{
    DynamicViewportOptions::Startup& options = DynamicViewportOptions::startup();
    if (!GC.bugInitCalled()) return;
    if (!options.captured)
    {
        options.capture(DynamicViewportOptions::Settings(
            getBugOptionBOOL("MainInterface__EnableDynamicViewport", false),
            getBugOptionINT("MainInterface__DynamicViewportWidth", 40),
            getBugOptionINT("MainInterface__DynamicViewportHeight", 26),
            getBugOptionINT("MainInterface__DynamicViewportAheadX", 4),
            getBugOptionINT("MainInterface__DynamicViewportAheadY", 4),
            getBugOptionBOOL("MainInterface__FastTerrainRedraw", true)));
        // The optional D3D9 bridge creates the device before BUG is ready.
        // Only start paging terrain once we know the actual viewport mode.
        HMODULE bridge = GetModuleHandleA("d3d9.dll");
        if (bridge)
        {
            const bool fullMap = !options.settings.enabled;
            const bool adaptive = fullMap && getBugOptionBOOL("MainInterface__GeometryCache", true);
            const bool terrain = fullMap && options.settings.fastTerrainRedraw;
            const bool units = fullMap && getBugOptionBOOL("MainInterface__FastGPUUnitRenderer", true);
            typedef bool (__cdecl *ConfigureRenderers)(bool, bool, bool, bool, float);
            ConfigureRenderers render = reinterpret_cast<ConfigureRenderers>(GetProcAddress(bridge, "C2CFastGPU1"));
            typedef void (__cdecl *ConfigureLandscape)(bool, bool, float);
            ConfigureLandscape configure = reinterpret_cast<ConfigureLandscape>(GetProcAddress(bridge, "C2CLandscapeCache1"));
            if (render)
            {
                const bool flags = render(adaptive, terrain, units, GC.isENABLE_NATIVE_EXE_PATCHES(), GC.getPLOT_SIZE());
                LandscapeOverlays::configure(adaptive, terrain, flags);
            }
            else if (configure)
            {
                configure(adaptive, GC.isENABLE_NATIVE_EXE_PATCHES(), GC.getPLOT_SIZE());
                LandscapeOverlays::configure(adaptive, adaptive && terrain, false);
            }
            else
            {
                typedef void (__cdecl *ConfigureGeometry)(bool);
                ConfigureGeometry legacy = reinterpret_cast<ConfigureGeometry>(GetProcAddress(bridge, "C2CGeometryCache1"));
                if (legacy) legacy(adaptive);
            }
        }
    }
    const DynamicViewportOptions::Settings& settings = options.settings;
    if (GC.getENABLE_VIEWPORTS() != settings.enabled || GC.getVIEWPORT_SIZE_X() != settings.width
        || GC.getVIEWPORT_SIZE_Y() != settings.height)
    {
        GC.setDefineINT("ENABLE_VIEWPORTS", settings.enabled ? 1 : 0, false);
        GC.setDefineINT("VIEWPORT_SIZE_X", settings.width, false);
        GC.setDefineINT("VIEWPORT_SIZE_Y", settings.height, false);
        GC.cacheGlobals();
    }
}

namespace
{
	struct BrowsingSelection
	{
		const CvViewport* viewport;
		int turn;
		bool airlift;
		bool resumeAirlift;
		std::vector<IDInfo> units;
		BrowsingSelection() : viewport(NULL), turn(-1), airlift(false), resumeAirlift(false) {}
	} browsingSelection;

	enum RollingViewportMode { ROLLING_OFF, ROLLING_X, ROLLING_SYNCHRONOUS, ROLLING_CONTROL };
	const unsigned char ROLLING_TERRAIN = 1 << 6;
	const unsigned char ROLLING_BLACK_ART = 1 << 7;
	static_assert(((ROLLING_BLACK_ART | ROLLING_TERRAIN) & ECvPlotGraphics::ALL) == 0, "Rolling plot work flags must be disjoint");

	RollingViewportMode rollingViewportMode()
	{
		static const RollingViewportMode mode = []()
		{
			char option[16] = { 0 };
			const DWORD length = GetEnvironmentVariableA("C2C_ROLLING_VIEWPORT_X", option, sizeof(option));
#if defined(_M_IX86)
			if (length == 0) return ROLLING_X;
#endif
			if (length == 1 && option[0] == '1') return ROLLING_X;
			if (length == 11 && strcmp(option, "synchronous") == 0) return ROLLING_SYNCHRONOUS;
			if (length == 7 && strcmp(option, "control") == 0) return ROLLING_CONTROL;
			return ROLLING_OFF;
		}();
		return mode;
	}

	bool scriptedRollingViewportTest()
	{
		static const bool enabled = []()
		{
			char option[2] = { 0 };
			return GetEnvironmentVariableA("C2C_ROLLING_TEST_SCRIPTED", option, sizeof(option)) == 1
				&& option[0] == '1';
		}();
		return enabled;
	}

	bool rollingVerticalEnabled()
	{
		static const bool enabled = []()
		{
			char option[2] = { 0 };
			const DWORD length = GetEnvironmentVariableA("C2C_ROLLING_TEST_LONG", option, sizeof(option));
			return length == 0 ? rollingViewportMode() == ROLLING_X : length == 1 && option[0] == '1';
		}();
		return enabled;
	}

	bool rollingOption(const char* name)
	{
		char option[2] = { 0 };
		const DWORD length = GetEnvironmentVariableA(name, option, sizeof(option));
		return length == 0 ? rollingViewportMode() == ROLLING_X : length == 1 && option[0] == '1';
	}

	bool deferRollingBlackArt()
	{
		static const bool enabled = rollingOption("C2C_ROLLING_DEFER_BLACK_ART");
		return enabled;
	}

	bool rollingTerrainFootprint()
	{
		static const bool enabled = rollingOption("C2C_ROLLING_TERRAIN_FOOTPRINT");
		return enabled;
	}

	#if defined(_M_IX86)
	typedef bool (__fastcall *IndicatorClick)(void*);
	IndicatorClick originalIndicatorClick = NULL;
	bool __fastcall returnFromRollingIndicator(void* indicator, void*)
	{
		const CvUnit* const indicated = *reinterpret_cast<const CvUnit* const*>(
			reinterpret_cast<const BYTE*>(indicator) + RollingUnitIndicatorReturn::UnitOffset);
		if (indicated && GC.getCurrentViewport()->queueUnitIndicator(indicated)) return true;
		return originalIndicatorClick(indicator);
	}
	#endif

	bool installRollingIndicatorReturn()
	{
#if defined(_M_IX86)
		BYTE* const image = reinterpret_cast<BYTE*>(GetModuleHandleA(NULL));
		if (!image) return false;
		const IMAGE_DOS_HEADER* const dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(image);
		if (dos->e_magic != IMAGE_DOS_SIGNATURE) return false;
		const IMAGE_NT_HEADERS32* const nt = reinterpret_cast<const IMAGE_NT_HEADERS32*>(image + dos->e_lfanew);
		if (nt->Signature != IMAGE_NT_SIGNATURE || nt->OptionalHeader.Magic != IMAGE_NT_OPTIONAL_HDR32_MAGIC) return false;
		const IMAGE_SECTION_HEADER* const sections = IMAGE_FIRST_SECTION(nt);
		const unsigned int base = reinterpret_cast<unsigned int>(image), imageSize = nt->OptionalHeader.SizeOfImage;
		BYTE* function = NULL;
		for (unsigned int i=0; i<nt->FileHeader.NumberOfSections; ++i)
		{
			const unsigned int start = sections[i].VirtualAddress, size = sections[i].Misc.VirtualSize;
			if (start>imageSize || size>imageSize-start) return false;
			if (!(sections[i].Characteristics & IMAGE_SCN_MEM_EXECUTE)) continue;
			for (unsigned int offset=0; offset+RollingUnitIndicatorReturn::ClickSize<=size; ++offset)
				if (RollingUnitIndicatorReturn::matches(image+start+offset))
				{
					if (function) return false;
					function = image+start+offset;
				}
		}
		if (!function) return false;
		DWORD* entry = NULL;
		for (unsigned int i=0; i<nt->FileHeader.NumberOfSections; ++i)
		{
			if (!(sections[i].Characteristics & IMAGE_SCN_MEM_READ) || (sections[i].Characteristics & IMAGE_SCN_MEM_EXECUTE)) continue;
			const unsigned int start = sections[i].VirtualAddress, size = sections[i].Misc.VirtualSize;
			for (unsigned int offset=(RollingUnitIndicatorReturn::ClickSlot+1)*sizeof(DWORD); offset+sizeof(DWORD)<=size; offset+=sizeof(DWORD))
			{
				DWORD* const candidate = reinterpret_cast<DWORD*>(image+start+offset);
				if (*candidate != reinterpret_cast<DWORD>(function)) continue;
				const DWORD locator = candidate[-static_cast<int>(RollingUnitIndicatorReturn::ClickSlot)-1];
				if (locator<base || locator-base>imageSize-20) continue;
				const DWORD type = reinterpret_cast<const DWORD*>(locator)[3];
				static const char name[] = ".?AVCvPlotIndicator@@";
				if (type<base || type-base>imageSize-8-sizeof(name)
					|| memcmp(reinterpret_cast<const void*>(type+8),name,sizeof(name))) continue;
				if (entry) return false; // Fail closed on an ambiguous or unsupported EXE.
				entry = candidate;
			}
		}
		if (!entry) return false;
		DWORD previous;
		if (!VirtualProtect(entry,sizeof(DWORD),PAGE_READWRITE,&previous)) return false;
		originalIndicatorClick = reinterpret_cast<IndicatorClick>(*entry);
		*entry = reinterpret_cast<DWORD>(&returnFromRollingIndicator);
		DWORD ignored; VirtualProtect(entry,sizeof(DWORD),previous,&ignored);
		char path[MAX_PATH];
		const DWORD length = GetEnvironmentVariableA("C2C_UNIT_RETURN_TRACE",path,sizeof(path));
		if (length && length<sizeof(path))
			if (FILE* file=fopen(path,"at")) {fprintf(file,"installed\t%p\t%p\n",function,entry);fclose(file);}
		return true;
#else
		return false;
#endif
	}

	bool installRollingIndicatorGuard()
	{
#if defined(_M_IX86)
		BYTE* const image = reinterpret_cast<BYTE*>(GetModuleHandleA(NULL));
		const IMAGE_DOS_HEADER* const dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(image);
		if (!image || dos->e_magic != IMAGE_DOS_SIGNATURE) return false;
		const IMAGE_NT_HEADERS32* const nt = reinterpret_cast<const IMAGE_NT_HEADERS32*>(image + dos->e_lfanew);
		if (nt->Signature != IMAGE_NT_SIGNATURE || nt->OptionalHeader.Magic != IMAGE_NT_OPTIONAL_HDR32_MAGIC) return false;
		const IMAGE_SECTION_HEADER* const sections = IMAGE_FIRST_SECTION(nt);
		BYTE* function = NULL;
		for (unsigned int i=0;i<nt->FileHeader.NumberOfSections;++i)
		{
			if (!(sections[i].Characteristics & IMAGE_SCN_MEM_EXECUTE)) continue;
			const unsigned int start = sections[i].VirtualAddress;
			const unsigned int size = sections[i].Misc.VirtualSize;
			if (start > nt->OptionalHeader.SizeOfImage || size > nt->OptionalHeader.SizeOfImage-start) return false;
			for (unsigned int offset=0;offset+RollingUnitIndicatorGuard::ExitOffset+4<=size;++offset)
			{
				BYTE* const candidate = image+start+offset;
				if (!RollingUnitIndicatorGuard::matches(candidate)) continue;
				if (function) return false; // Never patch an ambiguous/unsupported executable.
				function=candidate;
			}
		}
		if (!function) return false;
		BYTE* const stub = static_cast<BYTE*>(VirtualAlloc(NULL,64,MEM_RESERVE|MEM_COMMIT,PAGE_READWRITE));
		if (!stub) return false;
		const RollingUnitIndicatorGuard::Plan patch = RollingUnitIndicatorGuard::plan(
			reinterpret_cast<unsigned int>(function),reinterpret_cast<unsigned int>(stub));
		memcpy(stub,&patch.code[0],patch.code.size());
		DWORD previous;
		if (!VirtualProtect(stub,patch.code.size(),PAGE_EXECUTE_READ,&previous)
			|| !FlushInstructionCache(GetCurrentProcess(),stub,patch.code.size()))
		{
			VirtualFree(stub,0,MEM_RELEASE);return false;
		}
		BYTE* const site = function+RollingUnitIndicatorGuard::HookOffset;
		if (!VirtualProtect(site,patch.entry.size(),PAGE_EXECUTE_READWRITE,&previous))
		{
			VirtualFree(stub,0,MEM_RELEASE);return false;
		}
		memcpy(site,&patch.entry[0],patch.entry.size());
		DWORD ignored;
		VirtualProtect(site,patch.entry.size(),previous,&ignored);
		FlushInstructionCache(GetCurrentProcess(),site,patch.entry.size());
		// Process-lifetime trampoline contains only native x86 instructions and
		// EXE addresses; it does not reference this DLL. No on-disk EXE change.
		char path[MAX_PATH]={0};
		const DWORD length=GetEnvironmentVariableA("C2C_ROLLING_INDICATOR_GUARD_TRACE",path,sizeof(path));
		if (length && length<sizeof(path))
			if (FILE* file=fopen(path,"wt")) {fprintf(file,"installed\t%p\t%p\n",function,stub);fclose(file);}
		return true;
#else
		return false;
#endif
	}

	bool installViewportIndicatorGuardWithLogging()
	{
		const bool guarded = installRollingIndicatorGuard();
		if (!guarded && GC.isENABLE_NATIVE_EXE_PATCHES())
		{
			OutputDebugString("C2C: ViewportUnitIndicatorGuard failed to install -- native unit-indicator crash workaround NOT applied for this EXE build.\n");
		}
		return guarded;
	}

	bool rollingIndicatorGuardReady()
	{
		static const bool guarded = GC.isENABLE_NATIVE_EXE_PATCHES() && installViewportIndicatorGuardWithLogging();
		return guarded;
	}

	bool tryInstallViewportIndicatorReturn()
	{
		const bool installed = GC.isENABLE_NATIVE_EXE_PATCHES() && rollingIndicatorGuardReady() && installRollingIndicatorReturn();
		if (!installed && GC.isENABLE_NATIVE_EXE_PATCHES())
		{
			OutputDebugString("C2C: ViewportUnitIndicatorReturn failed to install -- click-to-recenter on offscreen unit indicators NOT applied for this EXE build.\n");
		}
		return installed;
	}

	bool tryInstallOffscreenInterfacePath()
	{
		const bool installed = GC.isENABLE_NATIVE_EXE_PATCHES() && OffscreenInterfacePath::install();
		if (!installed && GC.isENABLE_NATIVE_EXE_PATCHES())
		{
			OutputDebugString("C2C: OffscreenInterfacePath failed to install -- offscreen pathfinding preview NOT applied for this EXE build.\n");
		}
		return installed;
	}

	void hideRollingModels(CvPlot& plot)
	{
		if (CvCity* city = plot.getPlotCity())
		{
			if (city->getEntity()) city->setVisible(false);
		}
		foreach_(CvUnit* unit, plot.units())
		{
			if (CvUnit::isRealEntity(unit->getEntity()))
			{
				unit->setPagingGraphicsHidden(true);
				// The native entity can have been replaced while the hidden flag was
				// already set. Always hide the current scene instance as well.
				unit->setVisible(false);
			}
		}
	}

	bool retireRollingUnit(CvUnit& unit)
	{
		if (!CvUnit::isRealEntity(unit.getEntity())) return false;
		unit.setVisible(false);
		gDLL->getEntityIFace()->RemoveUnitFromBattle(&unit);
		unit.removeEntity();
		unit.destroyEntity();
		gDLL->getEntityIFace()->createUnitEntity(&unit);
		if (CvUnit::isRealEntity(unit.getEntity())) unit.setVisible(false);
		return true;
	}

	bool prioritizeRollingVisibleTerrain()
	{
		static const bool enabled = []()
		{
			char option[2] = { 0 };
			return GetEnvironmentVariableA("C2C_ROLLING_VISIBLE_FIRST", option, sizeof(option)) == 1
				&& option[0] == '1';
		}();
		return enabled;
	}

	bool splitRollingSeamGeometry()
	{
		static const bool enabled = rollingOption("C2C_ROLLING_SPLIT_GEOMETRY");
		return enabled;
	}

	bool skipRollingUnrevealedTerrain()
	{
		static const bool enabled = rollingOption("C2C_ROLLING_TERRAIN_SKIP_UNREVEALED");
		return enabled;
	}

	int rollingTerrainAheadTiles(bool vertical = false)
	{
		static const int tiles = []()
		{
			char option[2] = { 0 };
			const DWORD length = GetEnvironmentVariableA("C2C_ROLLING_TERRAIN_AHEAD", option, sizeof(option));
			return length == 1 && option[0] >= '0' && option[0] <= '4' ? option[0] - '0' : -1;
		}();
		return tiles >= 0 ? tiles : (vertical ? DynamicViewportOptions::get().aheadY : DynamicViewportOptions::get().aheadX);
	}

	void logTerrainFootprint(const char* event, const CvPlot& camera, int originX, int originY, int screenSamples,
		int deferred, int pending, int visiblePending, int loadedVisible, int loadedAhead, double elapsed,
		int neutralAdmissions = 0, int lightened = 0, int darkened = 0, int blackAdmissions = 0, int blackReveals = 0,
		int treeCleanup = 0)
	{
		static const std::string path = []()
		{
			char option[MAX_PATH] = { 0 };
			const DWORD length = GetEnvironmentVariableA("C2C_ROLLING_TERRAIN_FOOTPRINT_TRACE", option, sizeof(option));
			return length > 0 && length < sizeof(option) ? std::string(option, length) : std::string();
		}();
		if (path.empty()) return;
		if (FILE* trace = fopen(path.c_str(), "at"))
		{
			fseek(trace, 0, SEEK_END);
			if (ftell(trace) == 0)
			{
				fputs("event\tutc_seconds\tcamera_x\tcamera_y\torigin_x\torigin_y\tscreen_samples\tdeferred\t"
					"pending\tvisible_pending\tloaded_visible\tloaded_ahead\telapsed_ms\tneutral_admissions\t"
					"native_lighten\tnative_darken\tblack_admissions\tblack_reveals\ttree_cleanup\n", trace);
			}
			FILETIME timestamp;
			GetSystemTimeAsFileTime(&timestamp);
			ULARGE_INTEGER ticks;
			ticks.LowPart = timestamp.dwLowDateTime;
			ticks.HighPart = timestamp.dwHighDateTime;
			const double utc = (ticks.QuadPart - 116444736000000000ULL) / 10000000.0;
			fprintf(trace, "%s\t%.3f\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%.3f\t%d\t%d\t%d\t%d\t%d\t%d\n", event, utc,
				camera.getX(), camera.getY(), originX, originY, screenSamples, deferred, pending,
				visiblePending, loadedVisible, loadedAhead, elapsed, neutralAdmissions, lightened, darkened, blackAdmissions,
				blackReveals, treeCleanup);
			fclose(trace);
		}
	}

	FILE* openRollingBlackPlotArtTrace()
	{
		static const std::string path = []()
		{
			char option[MAX_PATH] = { 0 };
			const DWORD length = GetEnvironmentVariableA("C2C_ROLLING_DEFER_BLACK_ART_TRACE", option, sizeof(option));
			return length > 0 && length < sizeof(option) ? std::string(option, length) : std::string();
		}();
		if (path.empty()) return NULL;
		if (FILE* trace = fopen(path.c_str(), "at"))
		{
			fseek(trace, 0, SEEK_END);
			if (ftell(trace) == 0)
			{
				fputs("event\tworld_x\tworld_y\tslot_x\tslot_y\trevealed\n", trace);
			}
			return trace;
		}
		return NULL;
	}

	void logRollingBlackPlotArt(FILE* trace, const char* event, const CvPlot& plot, int x, int y, bool revealed)
	{
		fprintf(trace, "%s\t%d\t%d\t%d\t%d\t%d\n", event, plot.getX(), plot.getY(), x, y, revealed ? 1 : 0);
	}

	struct StripResidency
	{
		int samples, incoming, departing, paged, released, units, deferredBlackArt;
		StripResidency() : samples(0), incoming(0), departing(0), paged(0), released(0), units(0), deferredBlackArt(0) {}
	};

	size_t rollingPrivateBytes()
	{
		PROCESS_MEMORY_COUNTERS_EX memory;
		return GetProcessMemoryInfo(GetCurrentProcess(), reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&memory), sizeof(memory))
			? memory.PrivateUsage : 0;
	}

	void sampleStripOnScreen(CvDLLEngineIFaceBase& engine, bool vertical, int origin, int first, int width,
		int worldSize, bool wraps, int& samples, int& stripSamples,
		const std::vector<unsigned char>& retained, int stride)
	{
		RECT client;
		if (!GetClientRect(GetActiveWindow(), &client) || client.right < 5 || client.bottom < 5) return;
		for (int row = 0; row <= 4; ++row)
		{
			for (int col = 0; col <= 4; ++col)
			{
				NiPoint3 point;
				const CvPlot* const plot = engine.pickPlot(col * (client.right - 1) / 4,
					row * (client.bottom - 1) / 4, point);
				if (!plot) continue;
				++samples;
				if (!retained.empty())
				{
					const int slot = plot->getViewportY() * stride + plot->getViewportX();
					if (slot >= 0 && slot < (int)retained.size() && !retained[slot]) ++stripSamples;
					continue;
				}
				const int rawDistance = (vertical ? plot->getY() : plot->getX()) - origin;
				const int distance = wraps ? RollingViewport::wrap(rawDistance, worldSize) : rawDistance;
				if (distance >= first && distance < first + width) ++stripSamples;
			}
		}
	}

	int rollingColumnsPerUpdate()
	{
		static const int columns = []()
		{
			char option[2] = { 0 };
			if (GetEnvironmentVariableA("C2C_ROLLING_VIEWPORT_BATCH_COLUMNS", option, sizeof(option)) != 1)
			{
				return 0;
			}
			const int value = option[0] - '0';
			return value >= 1 && value <= RollingViewport::MaxColumnsPerUpdate ? value : 1;
		}();
		if (columns) return columns;
		if (rollingViewportMode() != ROLLING_X) return 1;
		return RollingViewport::ColumnsPerUpdate;
	}

	void logRollingShift(const char* action, int previous, int next, const CvPlot& camera,
		int retained, int rebuilt, DWORD elapsed)
	{
		char path[MAX_PATH] = { 0 };
		const DWORD length = GetEnvironmentVariableA("C2C_ROLLING_VIEWPORT_TRACE", path, sizeof(path));
		if (length == 0 || length >= sizeof(path)) return;
		if (FILE* trace = fopen(path, "at"))
		{
			fseek(trace, 0, SEEK_END);
			if (ftell(trace) == 0)
			{
				fputs("action\told_x\tnew_x\tcamera_x\tcamera_y\tretained\trebuilt\telapsed_ms\n", trace);
			}
			fprintf(trace, "%s\t%d\t%d\t%d\t%d\t%d\t%d\t%lu\n", action, previous, next,
				camera.getX(), camera.getY(), retained, rebuilt, elapsed);
			fclose(trace);
		}
	}

	void logRollingBatch(unsigned int shiftId, const char* phase, int previous, int next, const CvPlot& camera,
		int columnsLeft, int rebuilt, double elapsed, DWORD age, bool vertical)
	{
		char path[MAX_PATH] = { 0 };
		const DWORD length = GetEnvironmentVariableA("C2C_ROLLING_VIEWPORT_BATCH_TRACE", path, sizeof(path));
		if (length == 0 || length >= sizeof(path)) return;
		if (FILE* trace = fopen(path, "at"))
		{
			fseek(trace, 0, SEEK_END);
			if (ftell(trace) == 0)
			{
				fputs("shift_id\tphase\told_x\tnew_x\tcamera_x\tcamera_y\tcolumns_left\tplots_rebuilt\telapsed_ms\tage_ms\taxis\n", trace);
			}
			fprintf(trace, "%u\t%s\t%d\t%d\t%d\t%d\t%d\t%d\t%.3f\t%lu\t%c\n", shiftId, phase, previous, next,
				camera.getX(), camera.getY(), columnsLeft, rebuilt, elapsed, age, vertical ? 'Y' : 'X');
			fclose(trace);
		}
	}

	void logAutoplayCamera(const char* action, int x, int y)
	{
		char path[MAX_PATH];
		const DWORD length = GetEnvironmentVariableA("C2C_AUTOPLAY_CAMERA_TRACE", path, sizeof(path));
		if (!length || length >= sizeof(path)) return;
		if (FILE* trace = fopen(path, "at"))
		{
			fprintf(trace, "%s\t%d\t%d\t%d\n", action, GC.getGame().getGameTurn(), x, y);
			fclose(trace);
		}
	}

	void logRollingPick(int origin, const CvPlot& camera)
	{
		char path[MAX_PATH] = { 0 };
		const DWORD length = GetEnvironmentVariableA("C2C_ROLLING_VIEWPORT_PICK_TRACE", path, sizeof(path));
		if (length == 0 || length >= sizeof(path)) return;
		RECT client;
		if (!GetClientRect(GetActiveWindow(), &client) || client.right <= 0 || client.bottom <= 0) return;
		NiPoint3 point;
		const CvPlot* const picked = gDLL->getEngineIFace()->pickPlot((client.right - 1) / 2, (client.bottom - 1) / 2, point);
		if (FILE* trace = fopen(path, "at"))
		{
			fseek(trace, 0, SEEK_END);
			if (ftell(trace) == 0)
			{
				fputs("origin_x\tcamera_x\tcamera_y\tpick_x\tpick_y\n", trace);
			}
			fprintf(trace, "%d\t%d\t%d\t%d\t%d\n", origin, camera.getX(), camera.getY(),
				picked ? picked->getX() : -1, picked ? picked->getY() : -1);
			fclose(trace);
		}
	}
}

namespace
{
	const int CAMERA_SECTOR_SIZE = 10;
	const int CAMERA_EDGE_MARGIN = 5;

	// The active scene continues to request graphics through the pager after a shift.
	const CvViewport* pagedCameraViewport = NULL;
	DWORD cameraPreloadStart = 0;
	const CvViewport* pendingLoadedViewport = NULL;
	const CvViewport* loadedViewport = NULL;
	int loadedViewportX, loadedViewportY, loadedViewportWidth, loadedViewportHeight;
	TeamTypes loadedViewportTeam = NO_TEAM;

	// Paging OFF keeps resident graphics, but entering strips still need a draw order.
	const CvViewport* unpagedRollingViewport = NULL;
	std::vector<CvPlot*> unpagedRollingGraphics;

	void clearUnpagedRollingGraphics(const CvViewport& viewport)
	{
		if (unpagedRollingViewport != &viewport) return;
		unpagedRollingGraphics.clear();
		unpagedRollingViewport = NULL;
	}

	void queueUnpagedRollingGraphics(CvViewport& viewport, bool vertical, int delta)
	{
		if (GC.isGraphicalPaging() || delta == 0) return;
		if (unpagedRollingViewport != &viewport) unpagedRollingGraphics.clear();
		unpagedRollingViewport = &viewport;
		int x, y;
		viewport.getMapOffset(x, y);
		const int width = abs(delta);
		const int axisSize = vertical ? viewport.getGridHeight() : viewport.getGridWidth();
		const int crossSize = vertical ? viewport.getGridWidth() : viewport.getGridHeight();
		const int first = delta > 0 ? axisSize - width : 0;
		for (int axis = first; axis < first + width; ++axis)
		{
			for (int cross = 0; cross < crossSize; ++cross)
			{
				CvPlot* plot = GC.getMap().plot(x + (vertical ? cross : axis), y + (vertical ? axis : cross));
				if (!plot) continue;
				// Deferred terrain will apply this demand when its surface is ready.
				plot->setRequireGraphicsVisible(ECvPlotGraphics::ALL, true, false);
				if (std::find(unpagedRollingGraphics.begin(), unpagedRollingGraphics.end(), plot) == unpagedRollingGraphics.end())
					unpagedRollingGraphics.push_back(plot);
			}
		}
	}

	void updateUnpagedRollingGraphics(CvViewport& viewport)
	{
		if (unpagedRollingViewport != &viewport) return;
		if (GC.isGraphicalPaging())
		{
			clearUnpagedRollingGraphics(viewport);
			return;
		}
		if (viewport.hasPendingAction() || CvPlotPaging::landmarksOnly()) return;
		const CvPlot* camera = gDLL->getInterfaceIFace()->getLookAtPlot();
		if (!camera) return;
		const CvMap& map = GC.getMap();
		const CvPlotPaging::TerrainView view = CvPlotPaging::measureTerrainView(map, viewport, *camera, 0, 0, rollingTerrainAheadTiles(), rollingTerrainAheadTiles(true));
		win32::Stopwatch timer;
		timer.Start();
		int background = 0;
		// Finish visible demand first. Ahead/background work yields between frames;
		// unlike adaptive paging, it is eventually all loaded and never evicted here.
		for (int pass = CvPlotPaging::TERRAIN_SCREEN; pass >= CvPlotPaging::TERRAIN_BACKGROUND; --pass)
		{
			for (size_t i = 0; i < unpagedRollingGraphics.size();)
			{
				CvPlot* plot = unpagedRollingGraphics[i];
				if (!viewport.isInViewport(plot->getX(), plot->getY()))
				{
					unpagedRollingGraphics.erase(unpagedRollingGraphics.begin() + i);
					continue;
				}
				if (view.priority(map, plot->getX(), plot->getY()) != pass) { ++i; continue; }
				if (pass != CvPlotPaging::TERRAIN_SCREEN && (background >= 4 || timer.ElapsedMilliseconds() >= 3.0)) return;
				plot->showRequiredGraphics();
				unpagedRollingGraphics.erase(unpagedRollingGraphics.begin() + i);
				if (pass != CvPlotPaging::TERRAIN_SCREEN) ++background;
			}
		}
		if (unpagedRollingGraphics.empty()) unpagedRollingViewport = NULL;
	}


	void preloadLoadedViewport(CvViewport& viewport)
	{
		if (!GC.viewportsEnabled() || !GC.isGraphicalPaging() || !GC.IsGraphicsInitialized()
			|| GC.getGame().getActiveTeam() == NO_TEAM
			|| CvPlotPaging::deferPageIns() || CvPlotPaging::landmarksOnly()) return;

		loadedViewport = &viewport;
		viewport.getMapOffset(loadedViewportX, loadedViewportY);
		loadedViewportWidth = viewport.getGridWidth();
		loadedViewportHeight = viewport.getGridHeight();
		loadedViewportTeam = GC.getGame().getActiveTeam();
		for (int i = 0; i < viewport.numPlots(); ++i)
		{
			CvPlot* plot = viewport.plotByIndex(i);
			if (!plot) continue;
			plot->setPagingGraphicsLimited(false, false);
			// The normal visibility filter still keeps unexplored graphics hidden.
			plot->setRequireGraphicsVisible(ECvPlotGraphics::ALL, true);
			if (CvCity* city = plot->getPlotCity())
			{
				if (city->isRevealed(loadedViewportTeam, false)) city->setupGraphical();
			}
			if (plot->isVisible(loadedViewportTeam, false))
			{
				foreach_(CvUnit* unit, plot->units())
				{
					if (CvUnit::isRealEntity(unit->getEntity()) && !unit->isDead()
						&& !unit->isInvisible(loadedViewportTeam, false))
						unit->setupGraphical();
				}
			}
		}
	}

	struct PreloadAxis
	{
		int start, end, size;

		PreloadAxis(int length, int center, bool wraps) : size(length)
		{
			const int lengthToLoad = std::min(length, CAMERA_SECTOR_SIZE);
			start = center < 0 || (wraps && lengthToLoad == length)
				? (length - lengthToLoad) / 2 : center - CAMERA_SECTOR_SIZE / 2;
			end = start + lengthToLoad;
			if (!wraps)
			{
				start = std::max(0, start);
				end = std::min(length, end);
			}
		}

		int coordinate(int index) const
		{
			return (index + size) % size;
		}
	};

	struct PreloadArea
	{
		PreloadAxis x, y;

		PreloadArea(const CvViewport& view, int worldX, int worldY) :
			x(view.getGridWidth(), worldX < 0 ? -1 : view.getViewportXFromMapX(worldX), view.isWrapX()),
			y(view.getGridHeight(), worldY < 0 ? -1 : view.getViewportYFromMapY(worldY), view.isWrapY())
		{
		}
	};

	bool canPreloadPlot(const CvPlot& plot, TeamTypes team)
	{
		return plot.isRevealed(team, false) && plot.isVisible(team, false);
	}

	bool cameraAreaReady(const CvViewport& view, int worldX, int worldY)
	{
		const TeamTypes team = GC.getGame().getActiveTeam();
		if (team == NO_TEAM)
		{
			return true;
		}
		const PreloadArea area(view, worldX, worldY);
		for (int y = area.y.start; y < area.y.end; ++y)
		{
			for (int x = area.x.start; x < area.x.end; ++x)
			{
				const CvPlot& plot = *view.plot(area.x.coordinate(x), area.y.coordinate(y));
				if (!canPreloadPlot(plot, team))
				{
					continue;
				}
				if (plot.isLayoutDirty())
				{
					return false;
				}
				for (int layer = 0; layer < ECvPlotGraphics::NUM; ++layer)
				{
					if (!plot.isGraphicsVisible(ECvPlotGraphics::fromIndex(layer)))
					{
						return false;
					}
				}
				const CvCity* const city = plot.getPlotCity();
				if (city && city->isRevealed(team, false) && (!city->getEntity() || city->isLayoutDirty()))
				{
					return false;
				}
				for (const CvUnit* const unit : plot.units())
				{
					if (!unit->isInvisible(team, false) && !unit->isDead())
					{
						const CvUnit* const center = plot.getCenterUnit(false);
						if (!center || !center->getEntity() || center->isUsingDummyEntities())
						{
							return false;
						}
						break;
					}
				}
			}
		}
		return true;
	}

	bool exportsTreeTileArt(const CvPlot& plot)
	{
		const FeatureTypes feature = plot.getFeatureTypeExternal();
		return feature != NO_FEATURE
			&& GC.getFeatureInfo(feature).getArtInfo()->getTileArtType() == TILE_ART_TYPE_TREES;
	}

	int cameraSectorOrigin(int camera, int size, int mapSize, bool wraps)
	{
		if (size >= mapSize)
		{
			return 0;
		}
		const int next = (camera / CAMERA_SECTOR_SIZE - 1) * CAMERA_SECTOR_SIZE;
		return wraps ? (next + mapSize) % mapSize : range(next, 0, mapSize - size);
	}

	int viewportOffsetNearEdge(int camera, int origin, int size, int mapSize, bool wraps)
	{
		if (size >= mapSize || camera < 0)
		{
			return origin;
		}
		int next = origin;
		if (camera < CAMERA_EDGE_MARGIN)
		{
			next -= CAMERA_SECTOR_SIZE;
		}
		else if (camera >= size - CAMERA_EDGE_MARGIN)
		{
			next += CAMERA_SECTOR_SIZE;
		}
		return wraps ? (next + mapSize) % mapSize : range(next, 0, mapSize - size);
	}
}

void resetLoadedViewportGraphics()
{
	pendingLoadedViewport = loadedViewport = NULL;
}

bool retainLoadedViewportGraphics(const CvViewport& viewport, bool discard)
{
	if (!loadedViewport) return false;
	int x, y;
	viewport.getMapOffset(x, y);
	if (discard || loadedViewport != &viewport || loadedViewportTeam != GC.getGame().getActiveTeam()
		|| loadedViewportWidth != viewport.getGridWidth() || loadedViewportHeight != viewport.getGridHeight()
		|| loadedViewportX != x || loadedViewportY != y
		|| viewport.getTransformType() != VIEWPORT_TRANSFORM_TYPE_WINDOW)
	{
		loadedViewport = NULL;
		return false;
	}
	return true;
}

void CvViewport::preloadCameraArea()
{
	const TeamTypes team = GC.getGame().getActiveTeam();
	if (team == NO_TEAM || !m_pLookatPlot)
	{
		return;
	}
	const PreloadArea area(*this, m_pLookatPlot->getX(), m_pLookatPlot->getY());
	for (int y = area.y.start; y < area.y.end; ++y)
	{
		for (int x = area.x.start; x < area.x.end; ++x)
		{
			CvPlot& target = *plot(area.x.coordinate(x), area.y.coordinate(y));
			if (canPreloadPlot(target, team))
			{
				target.setRequireGraphicsVisible(ECvPlotGraphics::ALL, true);
			}
		}
	}
	cameraPreloadStart = GetTickCount();
}

void CvViewport::clearCameraPaging()
{
	LandscapeOverlays::reset(this);
	if (pagedCameraViewport == this)
	{
		pagedCameraViewport = NULL;
	}
}

bool isCameraPagedPlot(const CvPlot& plot)
{
	return pagedCameraViewport && GC.isGraphicalPaging() && GC.getCurrentViewport() == pagedCameraViewport
		&& plot.isInViewport() && pagedCameraViewport->plot(plot.getViewportX(), plot.getViewportY()) == &plot;
}

CvViewport::CvViewport(CvMap* pMap)
	: m_pMap(pMap)
	, m_iXOffset(0)
	, m_iYOffset(0)
	, m_iXSize(0)
	, m_iYSize(0)
	, m_rollingX(RollingViewport::Width)
	, m_rollingXInProgress(false)
	, m_lastRollingFrame(0)
	, m_rollingStart(0)
	, m_rollingShiftId(0)
	, m_rollingStartX(0)
	, m_rollingColumns(0)
	, m_rollingVertical(false)
	, m_rollingBordersPending(false)
	, m_rollingRebuilds(0)
	, m_rollingSeamCount(0)
	, m_transformType(VIEWPORT_TRANSFORM_TYPE_WINDOW)
	, m_pLookatPlot(NULL)
	, m_autoplayCameraPlayer(NO_PLAYER)
	, m_autoplayCameraX(0)
	, m_autoplayCameraY(0)
	, m_autoplayCameraForceCenter(false)
	, m_globeTexturePending(false)
	, m_pathPreviewPending(false)
	, m_pathPreviewTurn(-1)
	, m_pathPreviewInteractive(false)
	, m_pendingMinimapX(-1)
	, m_pendingMinimapY(-1)
	, m_sectorSwitch(false)
	, m_sectorOffsetX(0)
	, m_sectorOffsetY(0)
	, m_sectorPreload(false)
	, m_minimapNavigation(false)
	, m_minimapBrowsing(false)
	, m_pendingUnitCycle(false)
	, m_minimapBrowsingSinceTick(0)
	, m_inhibitSelection(false)
	, m_bDisplayCityScreen(false)
	, m_bSelectCity(false)
	, m_bAddSelectedCity(false)
	, m_state(VIEWPORT_ACTION_STATE_NONE)
//	, m_countdown(0)
	, m_eSpoofHiddenGraphics(VIEWPORT_SPOOF_NONE)
	, m_spoofTransitionStartTickCount(0)
{
	clearRollingWork();
	resizeForMap();

	m_mode = VIEWPORT_MODE_UNINITIALIZED;
}

CvViewport::~CvViewport()
{
	RollingTerrainMaterials::release(*this);
	clearBrowsingSelection();
	clearUnpagedRollingGraphics(*this);
	clearCameraPaging();
	if (pendingLoadedViewport == this) pendingLoadedViewport = NULL;
	if (loadedViewport == this) loadedViewport = NULL;
}

void CvViewport::setMapOffset(int iX, int iY)
{
	m_iXOffset = iX;
	m_iYOffset = iY;
	m_rollingX.reset();
	m_rollingY.reset();
	clearRollingWork();
	m_globeTexturePending = false;

	m_mode = VIEWPORT_MODE_INITIALIZED;
	m_pathPreviewPending = true;
}

void CvViewport::setupInterfacePathFinder()
{
	// Preview requests use viewport coordinates, not canonical map coordinates.
	// Reconfigure after a resize/transform change as well as on initial setup.
	gDLL->getFAStarIFace()->Initialize(&GC.getInterfacePathFinder(m_pMap->getType()),
		getGridWidth(), getGridHeight(), isWrapX(), isWrapY(), pathDestValid,
		interfacePathHeuristic, pathCost, pathValid, pathAdd, NULL, NULL);
	m_pathPreviewPending = true;
}

void CvViewport::invalidatePathPreview()
{
	// Retained EXE nodes refer to slots whose world plots may just have changed.
	gDLL->getFAStarIFace()->ForceReset(&GC.getInterfacePathFinder(m_pMap->getType()));
	m_pathPreviewPending = true;
}

void CvViewport::refreshPathPreview()
{
	if (m_rollingXInProgress || m_state != VIEWPORT_ACTION_STATE_NONE
		|| m_inhibitSelection || m_transformType != VIEWPORT_TRANSFORM_TYPE_WINDOW)
	{
		return;
	}
	CvGame& game = GC.getGame();
	const PlayerTypes player = game.getActivePlayer();
	if (player == NO_PLAYER || !GET_PLAYER(player).isHumanPlayer() || !GET_PLAYER(player).isTurnActive()
		|| GET_PLAYER(player).isEndTurn() || gDLL->GetAutorun() || game.getAIAutoPlay(player) > 0
		|| WorldTurn::pending() || gDLL->GetWorldBuilderMode())
	{
		// Keep the request pending until interactive human control resumes.
		m_pathPreviewInteractive = false;
		return;
	}
	CvUnit* selected = gDLL->getInterfaceIFace()->getHeadSelectedUnit();
	if (!selected || selected->isDead() || selected->getOwner() != player
		|| !selected->plot())
	{
		// Auto-selection can finish later in CvGame::update.
		m_pathPreviewInteractive = false;
		return;
	}
	const IDInfo selection = selected->getIDInfo();
	const bool resident = selected->plot()->isInViewport();
	if (resident && (!m_pathPreviewInteractive || !(m_pathPreviewSelection == selection)
		|| m_pathPreviewTurn != game.getGameTurn()))
	{
		// The EXE can retain a preview for the previous unit/turn even without
		// a viewport remap or mouse movement during automatic selection.
		invalidatePathPreview();
	}
	if (!resident) m_pathPreviewInteractive = false;
	if (!m_pathPreviewPending) return;
	m_pathPreviewSelection = selection;
	m_pathPreviewTurn = game.getGameTurn();
	m_pathPreviewInteractive = resident;
	m_pathPreviewPending = false;
	// Defer callbacks into the EXE until every admitted slot has been remapped.
	// A stationary mouse and unchanged selection still need a fresh preview.
	// Explicit browsing keeps an offscreen source selected for distant orders.
	// Retain remap/cursor refreshes there, without reentering selection updates.
	if (resident) gDLL->getInterfaceIFace()->makeSelectionListDirty();
	gDLL->getInterfaceIFace()->setDirty(ColoredPlots_DIRTY_BIT, true);
	gDLL->getInterfaceIFace()->setDirty(HighlightPlot_DIRTY_BIT, true);
	gDLL->getInterfaceIFace()->updateCursorType();
}

bool CvViewport::usesRollingViewport() const
{
	return rollingViewportMode() != ROLLING_OFF
		&& GC.viewportsEnabled() && m_iXSize > 0 && m_iYSize > 0
		&& m_iXSize <= DynamicViewportOptions::MaxSize && m_iYSize <= DynamicViewportOptions::MaxSize
		&& (m_pMap->getGridWidth() >= m_iXSize + RollingViewport::Step
			|| (!m_pMap->isWrapY() && m_pMap->getGridHeight() >= m_iYSize + RollingViewport::Step));
}

bool CvViewport::usesRollingX() const
{
	return rollingViewportMode() != ROLLING_CONTROL && m_transformType == VIEWPORT_TRANSFORM_TYPE_WINDOW
		&& usesRollingViewport();
}

bool CvViewport::usesRollingY() const
{
	return usesRollingX() && rollingVerticalEnabled() && !m_pMap->isWrapY()
		&& m_pMap->getGridHeight() >= m_iYSize + RollingViewport::Step;
}

void CvViewport::clearRollingWork()
{
	clearUnpagedRollingGraphics(*this);
	m_rollingModelCandidates.clear();
	m_jumpBuilderView.valid = false;
	m_jumpBuilders.clear();
	m_rollingColumns = 0;
	m_rollingBordersPending = false;
	m_rollingSeamCount = 0;
	m_rollingTerrainPending = 0;
	m_rollingTerrainCameraX = m_rollingTerrainCameraY = -1;
	m_rollingTerrainLeadX = m_rollingTerrainLeadY = 0;
	const int slots = GC.viewportsEnabled() && m_iXSize <= DynamicViewportOptions::MaxSize
        && m_iYSize <= DynamicViewportOptions::MaxSize ? m_iXSize * m_iYSize : 0;
    m_rollingPlotWork.assign(slots, 0);
    m_rollingUnrevealedTerrain.assign(slots, 0);
	m_rollingWorldVoid.assign(slots, 0);
	m_edgeCameraActive = false;
    m_rollingSeamSlots.resize(slots);
}

namespace RollingCameraScroll
{
#if defined(_WIN32) && defined(_M_IX86)
	namespace
	{
		// The checked GOG BtS 3.19 executable shares these paths between arrows
		// and mouse-edge scrolling. Up and down use different instructions.
		const DWORD scrollSites[] = { 0x2DC3F, 0x2DCAF, 0x2DD48, 0x2DDE1 };
		const BYTE original[] = {
			0xD9, 0x44, 0x24, 0x30, 0xD8, 0x4C, 0x24, 0x10,
			0xD9, 0x44, 0x24, 0x34, 0xD8, 0x4C, 0x24, 0x10,
			0xD9, 0x44, 0x24, 0x38, 0xD8, 0x4C, 0x24, 0x10
		};
		const BYTE verticalOriginal[] = {
			0xD9, 0x44, 0x24, 0x3C, 0xD8, 0x4C, 0x24, 0x10,
			0xD9, 0x44, 0x24, 0x40, 0xD8, 0x4C, 0x24, 0x10,
			0xD9, 0x44, 0x24, 0x44, 0xD8, 0x4C, 0x24, 0x10
		};
		const SIZE_T patchLength = scrollSites[3] - scrollSites[0] + sizeof(original);
		// The host caches CAMERA_MAX_DISTANCE here. Stay below the 9900-unit
		// globe terrain transition while the renderer contains only a local ring.
		const DWORD cameraMaxDistanceOffset = 0x88717C;
		const float rollingMaxCameraDistance = 8200.0f;
		BYTE* patchedImage = NULL;
		float* scale = NULL;
		float previousMaxCameraDistance = 0.0f;
		float appliedMaxCameraDistance = 0.0f;

		BYTE* compatibleImage()
		{
			const HMODULE host = GetModuleHandleA(NULL);
			if (!host || GetModuleHandleA("Civ4BeyondSword.exe") != host)
				return NULL;

			BYTE* const image = reinterpret_cast<BYTE*>(host);
			const IMAGE_DOS_HEADER* const dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(image);
			if (dos->e_magic != IMAGE_DOS_SIGNATURE || dos->e_lfanew != 0x140)
				return NULL;

			const IMAGE_NT_HEADERS32* const pe = reinterpret_cast<const IMAGE_NT_HEADERS32*>(image + dos->e_lfanew);
			if (pe->Signature != IMAGE_NT_SIGNATURE
				|| pe->FileHeader.Machine != IMAGE_FILE_MACHINE_I386
				|| pe->FileHeader.TimeDateStamp != 0x4A0C27E6
				|| pe->OptionalHeader.Magic != IMAGE_NT_OPTIONAL_HDR32_MAGIC
				|| pe->OptionalHeader.SizeOfImage != 0xC0A000
				|| pe->OptionalHeader.AddressOfEntryPoint != 0x4F47FA
				|| pe->OptionalHeader.CheckSum != 0xBEEBF4)
				return NULL;

			for (size_t direction = 0; direction < 4; ++direction)
				if (memcmp(image + scrollSites[direction], direction < 2 ? verticalOriginal : original, sizeof(original)) != 0)
					return NULL;

			return image;
		}

		bool install()
		{
			BYTE* const image = compatibleImage();
			if (!image) return false;

			SYSTEM_INFO systemInfo;
			GetSystemInfo(&systemInfo);
			const DWORD pageSize = systemInfo.dwPageSize;
			BYTE* const allocation = static_cast<BYTE*>(VirtualAlloc(NULL, 2 * pageSize,
				MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE));
			if (!allocation) return false;

			// Same three x87 products as the original code, multiplied by the
			// scroll scale. CALL moved each ESP-relative operand by 4 bytes.
			BYTE instructions[] = {
				0xD9, 0x44, 0x24, 0x34, 0xD8, 0x4C, 0x24, 0x14, 0xD8, 0x0D, 0, 0, 0, 0,
				0xD9, 0x44, 0x24, 0x38, 0xD8, 0x4C, 0x24, 0x14, 0xD8, 0x0D, 0, 0, 0, 0,
				0xD9, 0x44, 0x24, 0x3C, 0xD8, 0x4C, 0x24, 0x14, 0xD8, 0x0D, 0, 0, 0, 0,
				0xC3
			};
			const DWORD scaleAddress = reinterpret_cast<DWORD>(allocation);
			for (size_t operand = 10; operand + sizeof(scaleAddress) < sizeof(instructions); operand += 14)
				memcpy(instructions + operand, &scaleAddress, sizeof(scaleAddress));

			float* const multiplier = reinterpret_cast<float*>(allocation);
			*multiplier = 1.0f;
			BYTE* const stub = allocation + pageSize;
			memcpy(stub, instructions, sizeof(instructions));
			// The vertical path uses a different local vector. Its three FLD
			// operands are 12 bytes later in the same native stack frame.
			for (size_t operand = 3; operand < sizeof(instructions); operand += 14)
				instructions[operand] += 12;
			BYTE* const verticalStub = stub + 64;
			memcpy(verticalStub, instructions, sizeof(instructions));
			DWORD protection;
			if (!VirtualProtect(stub, 64 + sizeof(instructions), PAGE_EXECUTE_READ, &protection)
				|| !FlushInstructionCache(GetCurrentProcess(), stub, 64 + sizeof(instructions)))
			{
				VirtualFree(allocation, 0, MEM_RELEASE);
				return false;
			}

			BYTE* const patchStart = image + scrollSites[0];
			if (!VirtualProtect(patchStart, patchLength, PAGE_EXECUTE_READWRITE, &protection))
			{
				VirtualFree(allocation, 0, MEM_RELEASE);
				return false;
			}

			for (size_t direction = 0; direction < 4; ++direction)
			{
				BYTE* const site = image + scrollSites[direction];
				const DWORD target = reinterpret_cast<DWORD>(direction < 2 ? verticalStub : stub) - reinterpret_cast<DWORD>(site + 5);
				site[0] = 0xE8;
				memcpy(site + 1, &target, sizeof(target));
				memset(site + 5, 0x90, sizeof(original) - 5);
			}
			DWORD ignored;
			if (!FlushInstructionCache(GetCurrentProcess(), patchStart, patchLength)
				|| !VirtualProtect(patchStart, patchLength, protection, &ignored))
			{
				for (size_t direction = 0; direction < 4; ++direction)
					memcpy(image + scrollSites[direction], direction < 2 ? verticalOriginal : original, sizeof(original));
				VirtualProtect(patchStart, patchLength, protection, &ignored);
				if (FlushInstructionCache(GetCurrentProcess(), patchStart, patchLength))
					VirtualFree(allocation, 0, MEM_RELEASE);
				return false;
			}
			patchedImage = image;
			scale = multiplier;
			return true;
		}

		void traceInstallation(bool supported)
		{
			char path[MAX_PATH] = { 0 };
			const DWORD length = GetEnvironmentVariableA("C2C_ROLLING_CAMERA_SCROLL_TRACE", path, sizeof(path));
			if (length == 0 || length >= sizeof(path)) return;
			if (FILE* const trace = fopen(path, "wt"))
			{
				fputs("horizontal_scale\tvertical_scale\tpatched_directions\n", trace);
				fputs(supported ? "0.7\t0.7\t4\n" : "1.0\t1.0\t0\n", trace);
				fclose(trace);
			}
		}
	}

	void updateZoomLimit(bool active)
	{
		if (!patchedImage) return;
		float& maxDistance = *reinterpret_cast<float*>(patchedImage + cameraMaxDistanceOffset);
		if (active)
		{
			const CvViewport* viewport = GC.getCurrentViewport();
            const float limit = rollingMaxCameraDistance * DynamicViewportOptions::cameraScale(
                viewport->getGridWidth(), viewport->getGridHeight());
            if (maxDistance > limit)
			{
				previousMaxCameraDistance = maxDistance;
				maxDistance = limit;
				appliedMaxCameraDistance = limit;
			}
		}
		else if (previousMaxCameraDistance > 0.0f)
		{
			if (maxDistance == appliedMaxCameraDistance) maxDistance = previousMaxCameraDistance;
			previousMaxCameraDistance = 0.0f;
		}
	}

	bool isZoomLimited()
	{
		return previousMaxCameraDistance > 0.0f;
	}

	void setActive(bool active)
	{
		// Called by the game's frame update on the same thread as scrolling.
		if (active)
		{
			static const bool supported = []()
			{
				const bool installed = install();
				if (installed) *scale = 0.7f;
				traceInstallation(installed);
				return installed;
			}();
			if (supported) *scale = 0.7f;
		}
		else if (scale)
		{
			*scale = 1.0f;
		}
		updateZoomLimit(active);
	}

	void detach()
	{
		if (!scale) return;
		updateZoomLimit(false);
		*scale = 1.0f;
		BYTE* const patchStart = patchedImage + scrollSites[0];
		DWORD protection;
		if (!VirtualProtect(patchStart, patchLength, PAGE_EXECUTE_READWRITE, &protection))
			return;
		for (size_t direction = 0; direction < 4; ++direction)
			memcpy(patchedImage + scrollSites[direction], direction < 2 ? verticalOriginal : original, sizeof(original));
		DWORD ignored;
		VirtualProtect(patchStart, patchLength, protection, &ignored);
		if (FlushInstructionCache(GetCurrentProcess(), patchStart, patchLength))
			VirtualFree(scale, 0, MEM_RELEASE);
	}
#else
	void setActive(bool) {}
	void detach() {}
	bool isZoomLimited() { return false; }
#endif
}

#include "MapFlags.inl"
#include "CvGameTextMgr.h"
#include "MapMarkers.h"
#include "MapMarkers.inl"

namespace LandscapeOverlays
{
	// Hide ownership only at the EXE's culture mesh lookup. The minimap,
	// Python and game logic must always see the real revealed owner.
	const void* borderReader = NULL;
	const void* globeUnitBarReader = NULL;
	static bool requested = false;
	static bool unitRenderer = false;
	static const CvViewport* current = NULL;
	static GraphicsPagingWindow::ViewArea area;
	static bool full = false;
	static TeamTypes globeTeam = NO_TEAM;
	static GraphicsPagingWindow::ViewArea globeArea;
	static std::deque<IDInfo> pendingGlobeCities;

	// Independent of the adaptive pager. Use the camera projection already
	// sampled for the overlays, but keep a much smaller margin for models.
	static GraphicsPagingWindow::ViewArea models;
	static GraphicsPagingWindow::ViewArea retention;
	static std::deque<GraphicsPagingWindow::Tile> entering;
	static bool distant = false;
	static bool zoomChanging = false;
	static DWORD savedSince = 0;

	// The engine may still be playing the last move. Resolve IDs again
	// after the grace period, since a unit can move, die or change owner.
	struct PendingUnit
	{
		IDInfo id;
		DWORD since;
	};
	static std::deque<PendingUnit> pendingUnits;

	bool enabled() { return requested; }

	// One texel per plot. The south-east corner owns its four river arms.
	// Reuse the table while moving the camera, including across map seams.
	typedef unsigned (__cdecl *UploadSurface)(unsigned, unsigned, float, unsigned, const DWORD*);
	static UploadSurface upload = NULL;
	static unsigned layers = 0;
	// The low byte of the surface mask stores visibility and the remembered
	// owner. Only use this encoding with a bridge that understands both.
	typedef bool (__cdecl *BorderBridge)(int first, const DWORD* data, unsigned count);
	static BorderBridge borders = NULL;
	static bool allViewBorders = false;
#if defined(_WIN32) && defined(_M_IX86)
	// The UI walks every player's units even when the globe hides their bars.
	// Identify the entire loop, including its empty-list exit, UnitInfo dirty
	// bit and the four delay imports. Never redirect an unrecognised caller.
	static const void* resolveUnitBarReader()
	{
		const BYTE* image = reinterpret_cast<const BYTE*>(GetModuleHandleA(NULL));
		HMODULE core = GetModuleHandleA("CvGameCoreDLL.dll");
		if (!GC.isENABLE_NATIVE_EXE_PATCHES() || size_t(image) != 0x400000 || !core || UnitInfo_DIRTY_BIT != 21)
			return NULL;
		static const char loop[] =
			"\x6a\x00\x8d\x54\x24\x10\x52\x8b\xcb\xff\x15\x58\x26\xbc\x00"
			"\x8b\xf0\x85\xf6\x74\x6f\x8b\x2d\x5c\x26\xbc\x00\x8b\x1d\x64\x26\xbc\x00"
			"\x8b\x46\x04\xf6\x40\x1c\x01\x74\x47\x8b\xce\xff\x15\x60\x26\xbc\x00"
			"\x84\xc0\x75\x2d\x8b\x8f\x28\x02\x00\x00\x33\xc0\xb8\x15\x00\x00\x00"
			"\x8b\xd0\xc1\xea\x05\x8d\x14\x91\x83\xe0\x1f\xb9\x01\x00\x00\x00"
			"\x89\x4c\x24\x10\x8b\xc8\x8b\x44\x24\x10\xd3\xe0\x85\x02\x74\x0e"
			"\x8b\x4e\x04\x8b\x01\xff\x50\x28\x6a\x00\x8b\xce\xff\xd3"
			"\x6a\x00\x8d\x4c\x24\x10\x51\x8b\x4c\x24\x1c\xff\xd5\x8b\xf0\x85\xf6\x75\x9d\x5e";
		const FARPROC imports[] = {
			GetProcAddress(core, "?firstUnit@CvPlayer@@QBEPAVCvUnit@@PAH_N@Z"),
			GetProcAddress(core, "?nextUnit@CvPlayer@@QBEPAVCvUnit@@PAH_N@Z"),
			GetProcAddress(core, "?isInfoBarDirty@CvUnit@@QBE_NXZ"),
			GetProcAddress(core, "?setInfoBarDirty@CvUnit@@QAEX_N@Z")
		};
		using namespace RollingTerrainMaterials;
		for (FARPROC fn : imports)
			if (!fn || !imageRange(reinterpret_cast<const BYTE*>(core), reinterpret_cast<const void*>(fn), 1, codeAccess))
				return NULL;
		if (!imageRange(image, image + 0x1047A6, sizeof(loop)-1, codeAccess)
			|| !imageRange(image, image + 0x7C2658, sizeof(imports), dataAccess)
			|| memcmp(image + 0x1047A6, loop, sizeof(loop)-1)
			|| memcmp(image + 0x7C2658, imports, sizeof(imports))) return NULL;
		return image + 0x1047B5;
	}

	// The EXE delay-loads the owner getter. Do not hide owners until its
	// import actually points to the export used by this DLL.
	static const BYTE* borderImage = NULL;
	static FARPROC ownerGetter = NULL;
	static void resolveBorderReader()
	{
		if (borderImage && !memcmp(borderImage + 0x7C2958, &ownerGetter, sizeof(ownerGetter)))
		{
			borderReader = borderImage + 0x1FCF09;
			borderImage = NULL;
		}
	}
#endif
	typedef void (__cdecl *FogBridge)(bool);
	static FogBridge plotFog = NULL;
	static bool terrainActive = false;
	static bool usingPlotFog = false;
	typedef bool (__cdecl *ViewBridge)(int, int, float*);
	static ViewBridge terrainView = NULL;
	static CvPlotPaging::TerrainView measured;
	// Plot coordinates survive capture and do not retain CvCity pointers.
	static std::vector<std::vector<int> > cityRows;
	static volatile LONG paletteDirty = 1;
	bool gpuBorders = false;

	void invalidatePalette() { if (borders) InterlockedExchange(&paletteDirty, 1); }

	static void updateBorders(bool normalView)
	{
#if defined(_WIN32) && defined(_M_IX86)
		if (borderImage) resolveBorderReader();
#endif
		if (!borders || !borderReader) return;
		bool active = false;
		if ((!normalView && !allViewBorders) || !layers)
		{
			if (gpuBorders) borders(-1, NULL, 0);
		}
		else if (!gpuBorders && !borders(-2, NULL, 0)) return;
		else if (!gpuBorders || paletteDirty)
		{
			InterlockedExchange(&paletteDirty, 0);
			DWORD colors[MAX_PLAYERS+1] = {};
			for (int i = 0; i < MAX_PLAYERS; ++i)
			{
				const PlayerColorTypes player = GET_PLAYER(PlayerTypes(i)).getPlayerColor();
				if (player == NO_PLAYERCOLOR) continue;
				const ColorTypes primary = ColorTypes(GC.getPlayerColorInfo(player).getColorTypePrimary());
				if (primary == NO_COLOR) continue;
				const NiColorA c = GC.getColorInfo(primary).getColor();
				colors[i+1] = 0xff000000 | (DWORD(c.r*255) << 16) | (DWORD(c.g*255) << 8) | DWORD(c.b*255);
			}
			active = borders(-1, colors, MAX_PLAYERS+1);
		}
		else active = borders(-2, NULL, 0);
		if (active != gpuBorders)
		{
			gpuBorders = active;
			gDLL->getEngineIFace()->SetDirty(CultureBorders_DIRTY_BIT, true);
			if (allViewBorders) gDLL->getEngineIFace()->SetDirty(GlobeTexture_DIRTY_BIT, true);
		}
	}
	// The bridge publishes its supported art only after a successful GPU
	// upload. Unknown art and installations without the pack stay native.
	typedef unsigned (__cdecl *ObjectArt)(const char*, int, const DWORD*, unsigned);
	static ObjectArt objectArt = NULL;
	typedef unsigned (__cdecl *ImprovementArt)(int, int, const char*, const char*, const char*,
		const char*, const char*, unsigned, unsigned, int);
	static ImprovementArt improvementArt = NULL;
	static bool improvementsReady = false;
	static const DWORD ownedImprovement = 1u << 20;
	// The object mask alone cannot distinguish a changed layout from a fog update.
	// Keep the XML IDs instead of copying the strings passed to the renderer.
	struct ImprovementPlacement
	{
		ImprovementTypes type;
		BonusTypes bonus;
		EraTypes era;
		ArtStyleTypes style;
		unsigned flags, banks;
		int yields;
		unsigned result;
	};
	static std::map<unsigned, ImprovementPlacement> improvementPlacements;
	static int farmType, verticalType;
	static bool artReady = false, pendingWonders = true;
	// Bits 0..7 hold a corner group. Bits 27..31 hold a standalone wonder.
	static std::vector<DWORD> featureArt;
	static std::vector<BYTE> bonuses;
	static std::vector<DWORD> objects;
	static volatile LONG surfaceDirty = 1, heightsDirty = 1;
	static TeamTypes surfaceTeam = NO_TEAM;
	static bool surfaceDebug = false;

	bool surfaceRivers() { return (layers & 1) != 0; }

	// Visibility and remembered routes can change while the simulation is
	// on a worker. Batch edits until the next render update.
	static std::vector<DWORD> cells;
	static std::vector<LONG> changed;
	static std::vector<BYTE> routeStyles;
	static std::vector<DWORD> nativeArt;

	bool ownsModels(const CvPlot& plot)
	{
		if (!artReady || !improvementsReady || (layers & 3) != 3) return false;
		const unsigned i = GC.getMap().plotNum(plot.getX(), plot.getY());
		return i/32 < nativeArt.size() && !(nativeArt[i/32] & (1u << (i%32)));
	}

	static BYTE routeStyle(RouteTypes type)
	{
		return unsigned(type) < routeStyles.size() ? routeStyles[type] : 0;
	}

	bool surfaceRoute(RouteTypes type) { return (layers & 2) && routeStyle(type); }

	void invalidateSurface(const CvPlot& plot, bool heights)
	{
		if (!upload || changed.empty()) return;
		if (heights) InterlockedExchange(&heightsDirty, 1);
		const unsigned i = GC.getMap().plotNum(plot.getX(), plot.getY());
		if (i / 32 < changed.size())
		{
			_InterlockedOr(&changed[i / 32], 1u << (i % 32));
			if (!surfaceDirty) InterlockedExchange(&surfaceDirty, 1);
		}
	}

	static DWORD featureId(const CvPlot& plot)
	{
		const unsigned feature = plot.getFeatureType();
		if (feature >= featureArt.size()/16) return 0;
		const unsigned variety = plot.getFeatureVariety();
		return variety < 16 ? featureArt[16*feature+variety] : 0;
	}

	static bool riverArt(const CvPlot& p)
	{
		const FeatureTypes feature = p.getFeatureType();
		const CvArtInfoFeature* art = feature==NO_FEATURE ? NULL : GC.getFeatureInfo(feature).getArtInfo();
		return art && art->isRiverArt();
	}

	bool surfaceTileArt(const CvPlot& plot)
	{
		if (artReady && featureId(plot)) return true;
		// Only a river pass with floodplain textures can own the bank mask.
		if ((layers & 4) && riverArt(plot)) return true;
		if (artReady) return false;
		// The first terrain draw opens the model pack. Avoid constructing
		// temporary native entities while the bridge is still loading it.
		return pendingWonders && upload && objectArt && improvementArt && CvPlot::isSurfaceLandmark(plot.getFeatureType());
	}
	bool surfaceBonus(BonusTypes type) { return artReady && unsigned(type) < bonuses.size() && bonuses[type]; }

	bool surfaceImprovement(const CvPlot& plot)
	{
		if (!artReady || !improvementsReady) return false;
		const unsigned i = GC.getMap().plotNum(plot.getX(), plot.getY());
		return i < objects.size() && (objects[i] & ownedImprovement);
	}

	static void prepareArt()
	{
		farmType = GC.getInfoTypeForString("IMPROVEMENT_FARM");
		verticalType = GC.getInfoTypeForString("IMPROVEMENT_VERTICAL_FARM");
		featureArt.assign(16*GC.getNumFeatureInfos(), 0);
		bonuses.assign(GC.getNumBonusInfos(), 0);
		for (int i=0; i<GC.getNumFeatureInfos(); ++i)
		{
			const CvFeatureInfo& f = GC.getFeatureInfo(FeatureTypes(i));
			const CvArtInfoFeature* art = f.getArtInfo();
			if (!art || !f.getArtDefineTag()) continue;
			if (art->getTileArtType()==TILE_ART_TYPE_NONE && improvementsReady
				&& !f.isVisibleAlways() && CvPlot::isSurfaceLandmark(FeatureTypes(i)))
			{
				// Great Barrier Reef shares its art tag with ordinary coral.
				featureArt[16*i] = objectArt(f.getArtDefineTag(), -3, NULL, 0) << 27;
				continue;
			}
			if (art->getTileArtType()==TILE_ART_TYPE_NONE && improvementsReady && !art->isRiverArt())
			{
				// A registered standalone mesh owns only its exact XML variety.
				for (int j=0; j<art->getNumVarieties() && j<16; ++j)
				{
					const unsigned id = objectArt(f.getArtDefineTag(), -4-j, NULL, 0);
					if (id && id<=1023) featureArt[16*i+j] = (id<<22) | (1u<<21);
				}
				continue;
			}
			if (art->getTileArtType()==TILE_ART_TYPE_HALF_TILING)
			{
				// Only a complete IcePack catalogue can claim this variety.
				featureArt[16*i] = BYTE(objectArt(f.getArtDefineTag(), -2, NULL, 0));
				continue;
			}
			if (art->getTileArtType()!=TILE_ART_TYPE_TREES) continue;
			for (int j=0; j<art->getNumVarieties() && j<16; ++j)
				featureArt[16*i+j] = BYTE(objectArt(f.getArtDefineTag(), j, NULL, 0));
		}
		for (unsigned i=0; i<bonuses.size(); ++i)
		{
			const char* tag = GC.getBonusInfo(BonusTypes(i)).getArtDefineTag();
			if (tag && *tag) bonuses[i] = BYTE(objectArt(tag, -1, NULL, 0));
		}
	}

	// BtS prefers S, W, N, E. A matching improvement across the water
	// disqualifies a bank only when another crossing is available.
	static int riverBank(const CvPlot& plot, ImprovementTypes type)
	{
		static const DirectionTypes order[] = { DIRECTION_SOUTH, DIRECTION_WEST, DIRECTION_NORTH, DIRECTION_EAST };
		int bank = 0;
		for (int i = 0; i < 4; ++i)
		{
			const DirectionTypes side = order[i];
			if (!plot.isRiverCrossing(side)) continue;
			if (!bank) bank = i + 1;
			const CvPlot* across = plotDirection(plot.getX(), plot.getY(), side);
			if (!across || across->getRevealedImprovementType(GC.getGame().getActiveTeam(), true) != type)
			{
				bank = i + 1;
				break;
			}
		}
		// Values 1..4 select the bank. The next four request KFM event 5.
		if (!bank) return 9; // World Builder can leave the model on a dry plot.
		return plot.isRiverCrossingFlowClockwise(order[bank-1]) ? bank + 4 : bank;
	}

	// The bridge caches the result in world space until this plot changes.
	// It returns bit 0 for a complete improvement, bit 1 for a combined crop.
	static unsigned placeImprovement(unsigned index, const CvPlot& plot, TeamTypes team, ImprovementTypes type,
		bool worked, BonusTypes bonus, bool improved, bool bonusWorked)
	{
		const CvImprovementInfo& info = GC.getImprovementInfo(type);
		const bool farm = (type == farmType || type == verticalType) && !plot.isWater();
		const bool water = farm ? plot.isIrrigationAvailable(false) : plot.isIrrigated();
		const int x = plot.getX(), y = plot.getY();
		unsigned flags = worked | (water << 1) | (((x*13+y*7)&7) << 3) | (improved << 6)
			| (bonusWorked << 7) | (plot.isWater() << 8);
		if (info.isRequiresRiverSide()) flags |= riverBank(plot, type) << 10;
		PlayerTypes player = plot.getRevealedOwner(team, true);
		if (player == NO_PLAYER) player = GC.getGame().getActivePlayer();
		const EraTypes era = player == NO_PLAYER ? GC.getGame().getCurrentEra() : GET_PLAYER(player).getCurrentEra();
		const ArtStyleTypes style = player == NO_PLAYER ? NO_ARTSTYLE : GET_PLAYER(player).getArtStyleType();
		const unsigned banks = plot.isRiverCrossing(DIRECTION_NORTH) | (plot.isRiverCrossing(DIRECTION_EAST) << 1)
			| (plot.isRiverCrossing(DIRECTION_SOUTH) << 2) | (plot.isRiverCrossing(DIRECTION_WEST) << 3);
		int yields = 0;
		if (farm)
		{
			const bool visible = plot.isActiveVisible(false);
			for (int i=0; i<NUM_YIELD_TYPES; ++i)
				yields += visible ? plot.getYield((YieldTypes)i) : plot.calculateYield((YieldTypes)i, true);
		}
		const auto it = improvementPlacements.find(index);
		if (it != improvementPlacements.end())
		{
			const ImprovementPlacement& last = it->second;
			if (last.type == type && last.bonus == bonus && last.era == era && last.style == style
				&& last.flags == flags && last.banks == banks && last.yields == yields)
				return last.result;
		}
		const unsigned result = improvementArt(x, y, info.getArtDefineTag(), info.getType(),
			bonus == NO_BONUS ? "NO_BONUS" : GC.getBonusInfo(bonus).getType(),
			era >= 0 ? GC.getEraInfo(era).getType() : "",
			style >= 0 ? GC.getArtStyleTypes(style).c_str() : "", flags, banks, yields);
		// Cache both ownership bits, including crops that replace a separate bonus.
		// Leave native fallbacks eligible for a later retry.
		if (result & 1)
		{
			const ImprovementPlacement next = { type, bonus, era, style, flags, banks, yields, result };
			improvementPlacements[index] = next;
		}
		else if (it != improvementPlacements.end()) improvementPlacements.erase(it);
		return result;
	}

	static DWORD objectCell(unsigned index, const CvPlot& plot, TeamTypes team, bool& native)
	{
		const bool revealed = plot.isRevealed(team, true);
		ImprovementTypes improvement = NO_IMPROVEMENT;
		bool active = false;
		if (improvementsReady && revealed) plot.getMapImprovementState(improvement, active);
		if (improvementsReady && improvement == NO_IMPROVEMENT && (objects[index] & ownedImprovement))
		{
			improvementPlacements.erase(index);
			improvementArt(plot.getX(), plot.getY(), NULL, NULL, NULL, NULL, NULL, 0, 0, 0);
		}
		if (!revealed)
		{
			const FeatureTypes f = plot.getFeatureType();
			return f != NO_FEATURE && GC.getFeatureInfo(f).isVisibleAlways() ? featureId(plot) : 0;
		}
		BonusTypes type;
		bool improved, worked;
		plot.getMapBonusState(type, improved, worked);
		const unsigned placed = improvement == NO_IMPROVEMENT ? 0 :
			placeImprovement(index, plot, team, improvement, active, type, improved, worked);
		const RouteTypes route = plot.getRevealedRouteType(team, true);
		native = (route != NO_ROUTE && !routeStyle(route))
			|| (type != NO_BONUS && !surfaceBonus(type))
			|| (improvement != NO_IMPROVEMENT && !(placed & 1));
		const DWORD id = surfaceBonus(type) && !(placed & 2) ? bonuses[type] : 0;
		return ((placed & 1) ? ownedImprovement : 0) | featureId(plot) | (id << 8) | (improved << 16) | (worked << 17)
			| (plot.isCity() << 18) | ((plot.getRevealedImprovementType(team, true)!=NO_IMPROVEMENT) << 19);
	}

	static void prepareRoutes()
	{
		// Matches the style indices in MapModels.py. Unrecognised mod
		// extensions can still use their native graphics.
		const char* types[] = { "ROUTE_TRAIL", "ROUTE_PATH", "ROUTE_ROAD", "ROUTE_PAVED_ROAD",
			"ROUTE_RAILROAD", "ROUTE_HIGHWAY", "ROUTE_ELECTRIC_RAILROAD", "ROUTE_MAGLEV",
			"ROUTE_VACTRAIN", "ROUTE_GRAVITY_TRAIN", "ROUTE_JUMPLANE", "ROUTE_TUNNEL" };
		routeStyles.assign(GC.getNumRouteInfos(), 0);
		for (unsigned i = 0; i < sizeof(types) / sizeof(*types); ++i)
		{
			const int route = GC.getInfoTypeForString(types[i], true);
			if (unsigned(route) < routeStyles.size()) routeStyles[route] = BYTE(i + 1);
		}
	}

	static bool crossingArt = false;
	typedef unsigned (__cdecl *RouteExits)(unsigned style, unsigned neighbours, unsigned rivers);
	static RouteExits routeExits = NULL;
	static volatile LONG bridgePolicyDirty = 0;

	void invalidateBridges()
	{
		if (crossingArt && upload) InterlockedExchange(&bridgePolicyDirty, 1);
	}

	static DWORD crossings(const CvPlot& p, unsigned style)
	{
		const PlayerTypes viewer = GC.getGame().getActivePlayer();
		// Bit 15 distinguishes per-bank codes from legacy half-edge flags,
		// including on a dry tile next to a river.
		const DWORD format = routeExits ? 0x8000u : 0;
		if (viewer == NO_PLAYER || !p.getRiverCrossingCount()) return format;
		DWORD flags = 0;
		if (routeExits)
		{
			// Native route selection uses isRoute for the neighbourhood,
			// but only a revealed route can supply a visible bank.
			unsigned neighbours = 0, rivers = 0;
			CvPlot* adjacentPlots[NUM_DIRECTION_TYPES];
			for (int i = 0; i < NUM_DIRECTION_TYPES; ++i)
			{
				CvPlot* other = adjacentPlots[i] = plotDirection(p.getX(), p.getY(), (DirectionTypes)i);
				if (other && other->isRoute()) neighbours |= 1u << i;
				if (p.isRiverCrossing((DirectionTypes)i)) rivers |= 1u << i;
			}
			const unsigned exits = routeExits(style, neighbours, rivers);
			// N, E, S, W: 0 dry, 1 no approach, 2 dock, 3 bridge-capable.
			for (int i = 0; i < NUM_DIRECTION_TYPES; i += 2)
			{
				if (!(rivers & (1u << i))) continue;
				const unsigned code = !(exits & (1u << i)) ? 1u :
					(p.shouldDisplayBridge(adjacentPlots[i], viewer) ? 3u : 2u);
				flags |= code << i;
			}
		}
		else
		{
			for (int i = 0; i < 4; ++i)
			{
				if (!p.isRiverCrossing((DirectionTypes)i)) continue;
				CvPlot* other = plotDirection(p.getX(), p.getY(), (DirectionTypes)i);
				if (other) flags |= (p.shouldDisplayBridge(other, viewer) ? 1u : 2u) << (2*i);
			}
		}
		// Unused bits of style, river arms and flow. MapSurface strips
		// these before the shared fog and terrain texture is sampled.
		return format | ((flags & 15) << 28) | ((flags & 112) << 17) | ((flags & 128) << 6);
	}

	static DWORD surfaceCell(const CvPlot& p, TeamTypes team, bool scout = false)
	{
		// The coastline crosses plot boundaries. A black neighbour still
		// contributes its water bit, never its owner, routes or visibility.
		const DWORD water = p.isWater() ? 16 : 0;
		if (!scout && !p.isRevealed(team, true)) return water << 8;
		const CvPlot* east = plotDirection(p.getX(), p.getY(), DIRECTION_EAST);
		const CvPlot* south = plotDirection(p.getX(), p.getY(), DIRECTION_SOUTH);
		DWORD arms = 0, flow = water;
		if (p.isNOfRiver()) { arms |= 1; if (p.getRiverWEDirection() == CARDINALDIRECTION_WEST) flow |= 1; }
		if (p.isWOfRiver()) { arms |= 2; if (p.getRiverNSDirection() == CARDINALDIRECTION_NORTH) flow |= 2; }
		if (east && east->isNOfRiver()) { arms |= 4; if (east->getRiverWEDirection() == CARDINALDIRECTION_EAST) flow |= 4; }
		if (south && south->isWOfRiver()) { arms |= 8; if (south->getRiverNSDirection() == CARDINALDIRECTION_SOUTH) flow |= 8; }
		if (riverArt(p)) flow |= 64; // Shared bank mask, bit 14.
		const DWORD style = routeStyle(scout ? p.getRouteType() : p.getRevealedRouteType(team, true));
		const bool visible = scout || p.isVisible(team, true);
		const DWORD state = borders ? ((visible ? 128 : 0) | DWORD((scout ? p.getOwner() : p.getRevealedOwner(team, true))+1)) : (visible ? 255 : 0);
		return (style << 24) | ((16 | arms) << 16) | (flow << 8) | state
			| (style && crossingArt ? crossings(p, style) : 0);
	}

	// A successful surface upload belongs to the terrain renderer even
	// when the unit renderer (and thus its flag bridge) is disabled.
	bool ownsTerrain()
	{
		return terrainActive && layers && surfaceTeam != NO_TEAM && surfaceTeam == GC.getGame().getActiveTeam()
			&& !GC.viewportsEnabled() && !CvMap::isSwitchInProgress()
			&& !CvPlotPaging::landmarksOnly() && !GC.getGame().isGameMultiPlayer();
	}

	bool previewFogReady()
	{
		return usingPlotFog && borders && plotFog && layers && !surfaceDebug && surfaceTeam != NO_TEAM
			&& surfaceTeam == GC.getGame().getActiveTeam() && cells.size() == GC.getMap().numPlots()
			&& !GC.getGame().isModderGameOption(MODDERGAMEOPTION_FOGWAR_DECAY);
	}

	// During Fluid the main surface is frozen. Patch short runs directly in
	// the renderer, never the authoritative cells or CvPlot visibility.
	void previewSight(const std::map<int,int>& counts, bool restore)
	{
		if (counts.empty() || !previewFogReady()) return;
		const CvMap& map = GC.getMap();
		std::vector<DWORD> run;
		for (auto it = counts.begin(); it != counts.end();)
		{
			const int first = it->first;
			run.clear();
			do
			{
				const int index = it->first;
				DWORD mask = cells[index];
				if (!restore)
				{
					mask = surfaceCell(*map.plotByIndex(index),surfaceTeam,true);
					if (it->second <= 0) mask &= ~128u;
				}
				run.push_back(mask);
				++it;
			}
			while (it != counts.end() && it->first == first + int(run.size()));
			if (!borders(first,&run[0],run.size()))
			{
				// A failed patch must force a full refresh at handoff.
				InterlockedExchange(&heightsDirty,1);
				InterlockedExchange(&surfaceDirty,1);
				return;
			}
		}
	}

	static void updateSurface(const CvMap& map)
	{
		if (!upload) return;
		const TeamTypes team = GC.getGame().getActiveTeam();
		const bool debug = GC.getGame().isDebugMode();
		const bool ready = objectArt && layers && objectArt(NULL, -1, NULL, 0);
		const bool improvements = ready && improvementArt && improvementArt(-1, -1, NULL, NULL, NULL, NULL, NULL, 0, 0, 0);
		const bool finishWonders = pendingWonders && (ready ||
			(!cells.empty() && (!layers || !objectArt || !objectArt(NULL, -3, NULL, 0))));
		if (finishWonders) pendingWonders = false;
		static bool editing = false;
		const bool editor = gDLL->GetWorldBuilderMode();
		const bool handover = ready != artReady || improvements != improvementsReady || finishWonders
			|| (MapCityArt::persistent() && editing != editor);
		editing = editor;
		improvementsReady = improvements;
		const bool policy = InterlockedExchange(&bridgePolicyDirty, 0) != 0;
		if (!handover && !policy && !surfaceDirty && team == surfaceTeam && debug == surfaceDebug) return;
		InterlockedExchange(&surfaceDirty, 0);
		const bool rebuild = team != surfaceTeam || debug != surfaceDebug || cells.size() != map.numPlots() || handover;
		surfaceTeam = team;
		surfaceDebug = debug;
		if (rebuild)
		{
			MapMarkers::reset();
			improvementPlacements.clear();
			cityRows.assign(enabled() && ready && MapCityArt::persistent() ? map.getGridHeight() : 0, std::vector<int>());
			prepareRoutes();
			artReady = ready;
			if (artReady) prepareArt();
			objects.resize(artReady ? map.numPlots() : 0);
			cells.resize(map.numPlots());
			changed.assign((cells.size()+31)/32, 0);
			nativeArt.assign(changed.size(), 0);
			MapCityArt::reset();
		}
		std::vector<const CvPlot*> cityUpdates;
		bool maskOnly = borders && layers && !rebuild && !heightsDirty;
		unsigned first = cells.size(), last = 0;
		for (unsigned block = 0; block < changed.size(); ++block)
		{
			if (!rebuild && !policy && !changed[block]) continue;
			const unsigned bits = rebuild ? ~0u : unsigned(InterlockedExchange(&changed[block], 0));
			for (unsigned j = 0; j < 32 && block*32+j < cells.size(); ++j)
			{
				const unsigned i = block*32+j;
				if (!(bits & (1u << j)))
				{
					if (policy && (cells[i] >> 24))
					{
						const DWORD next = surfaceCell(*map.plotByIndex(i), team);
						if (next != cells[i]) maskOnly = false;
						cells[i] = next;
					}
					continue;
				}
				const CvPlot& plot = *map.plotByIndex(i);
				if (!rebuild && (plot.isCity() || (artReady && (objects[i] & (1u<<18)))))
					MapMarkers::dirty(plot.getX(), plot.getY());
				const DWORD oldCell = cells[i];
				cells[i] = surfaceCell(plot, team);
				if (oldCell != cells[i])
				{
					if ((oldCell ^ cells[i]) & ~255u) maskOnly = false;
					if ((oldCell ^ cells[i]) & 0x10107fu) MapCityArt::changeBorder(plot);
					if (first > i) first = i;
					last = i;
				}
				if (artReady)
				{
					if (!cityRows.empty())
					{
						std::vector<int>& row = cityRows[plot.getY()];
						const int x = plot.getX();
						if (rebuild)
						{
							if (plot.isCity()) row.push_back(x);
						}
						else
						{
							std::vector<int>::iterator it = std::find(row.begin(), row.end(), x);
							if (!plot.isCity()) { if (it != row.end()) row.erase(it); }
							else if (it == row.end()) row.push_back(x);
						}
					}
					if (MapCityArt::persistent() && (plot.isCity() || (objects[i] & (1u<<18))))
						cityUpdates.push_back(&plot);
					if (MapCityArt::persistent() && !rebuild && ((oldCell ^ cells[i]) & 0x101000))
					{
						for (int dir = 0; dir < NUM_DIRECTION_TYPES; ++dir)
						{
							const CvPlot* p = plotDirection(plot.getX(), plot.getY(), (DirectionTypes)dir);
							if (p && p->isCity()) cityUpdates.push_back(p);
						}
					}
					bool native = false;
					const DWORD next = objectCell(i, plot, team, native);
					const DWORD flag = 1u << j;
					if (native) nativeArt[block] |= flag;
					else nativeArt[block] &= ~flag;
					const bool transfer = ((objects[i] ^ next) & ownedImprovement) != 0;
					if (objects[i] != next) maskOnly = false;
					objects[i] = next;
					if (!handover && transfer && !outsideModels(plot))
					{
						CvPlot* changedPlot = map.plotByIndex(i);
						changedPlot->releasePlotBuilder();
						changedPlot->setLayoutDirty(true);
					}
				}
			}
		}
		// Ownership and fog do not affect the network meshes or object instances.
		if (maskOnly && (first > last || borders(first, &cells[first], last-first+1)))
		{
			for (size_t i = 0; i < cityUpdates.size(); ++i) MapCityArt::refresh(*cityUpdates[i]);
			MapCityArt::updateWalls(map);
			return;
		}
		if (heightsDirty || rebuild) measured.valid = false;
		const unsigned old = layers;
		layers = upload(map.getGridWidth(), map.getGridHeight(), GC.getPLOT_SIZE(),
			map.isWrapX() | (map.isWrapY() << 1) | (InterlockedExchange(&heightsDirty, 0) << 2), &cells[0]);
		if (!layers) MapCityArt::reset();
		else
			for (size_t i = 0; i < cityUpdates.size(); ++i) MapCityArt::refresh(*cityUpdates[i]);
		if (layers) MapCityArt::updateWalls(map);
		if (artReady && (!layers || !objectArt(NULL, -1, &objects[0], objects.size())))
			artReady = false;
		if (old != layers || handover || ready != artReady)
		{
			clearSavedModels();
			for (int i = 0; i < map.numPlots(); ++i)
			{
				CvPlot* plot = map.plotByIndex(i);
				if (handover || ready != artReady) plot->refreshSurfaceArt();
				if (outsideModels(*plot)) continue;
				if ((old ^ layers) & 2) plot->updateRouteSymbol();
				if (((old ^ layers) & 1) && plot->isRiverMask()) plot->updateRiverSymbol();
			}
		}
	}

	// Redraw requests after visibility or modifier changes don't replace
	// the map. Re-evaluate the surface masks and models on the next upload.
	// Map generation, viewport switches and debug mode rebuild explicitly.
	void refreshTerrain()
	{
		if (ownsTerrain())
		{
			InterlockedExchange(&bridgePolicyDirty, 1);
			return;
		}
		gDLL->getEngineIFace()->RebuildAllPlots();
	}

	void rebuildTerrain(const CvPlot& plot, bool heights, bool textures)
	{
		if (!heights && !textures) return;
		const int x = plot.getViewportX(), y = plot.getViewportY();
		if (heights) invalidateSurface(plot, true);
		// Drawing is deferred to the owner thread. Coalesce changes on the
		// worker before asking for an EXE interface or composing materials.
		if (WorldTurn::inSimulation() && CvPlotPaging::deferWorldTerrain(x, y, heights, textures)) return;
		CvDLLEngineIFaceBase* engine = gDLL->getEngineIFace();
		if (textures && RollingTerrainMaterials::ground && !WorldTurn::inSimulation()
			&& !CvMap::isSwitchInProgress() && !GC.viewportsEnabled() && GC.getMap().plot(x, y) == &plot
			&& RollingTerrainMaterials::ground(NULL, x, y))
		{
			// A real plot-type change still updates the EXE height field for
			// mouse picking and river carving. Ground textures are already done.
			if (heights) engine->RebuildPlot(x, y, true, false);
			return;
		}
		if (textures && upload && DynamicViewportOptions::fastTerrainRedraw()
			&& !GC.viewportsEnabled() && GC.getGame().isFinalInitialized()
			&& !WorldTurn::inSimulation() && !CvMap::isSwitchInProgress()
			&& GC.isENABLE_NATIVE_EXE_PATCHES() && GC.getMap().plot(x, y) == &plot
			&& GC.getCurrentViewport() && RollingTerrainMaterials::rebuildFullMap(
				engine, GC.getMap(), *GC.getCurrentViewport(), x, y, heights)) return;
		engine->RebuildPlot(x, y, heights, textures);
	}

	void reset(const CvViewport* view)
	{
		if (view && view != current) return;
		globeUnitBarReader = NULL;
		MapFlags::reset();
		MapMarkers::reset();
		MapUnits::reset();
		clearSavedModels();
		MapCityArt::reset();
		terrainActive = false;
		usingPlotFog = false;
		if (plotFog) plotFog(false);
		MapCityArt::display(false);
		if (layers && upload) upload(0, 0, 0, 0, NULL);
		gpuBorders = false;
		layers = 0;
		artReady = improvementsReady = false;
		pendingWonders = true;
		improvementPlacements.clear();
		cityRows.clear();
		measured.valid = false;
		std::vector<DWORD>().swap(objects);
		surfaceTeam = NO_TEAM;
		std::vector<LONG>().swap(changed);
		std::vector<DWORD>().swap(cells);
		surfaceDirty = 1;
		current = NULL;
		full = false;
		distant = false;
		zoomChanging = false;
		globeTeam = NO_TEAM;
		pendingGlobeCities.clear();
		area = GraphicsPagingWindow::ViewArea();
		models = GraphicsPagingWindow::ViewArea();
		retention = GraphicsPagingWindow::ViewArea();
		entering.clear();
		pendingUnits.clear();
	}

	bool outside(const CvPlot& plot)
	{
		if (!enabled() || full) return false;
		const CvMap& map = GC.getMap();
		return !area.contains(GraphicsPagingWindow::Tile(plot.getX(), plot.getY()),
			map.getGridWidth(), map.getGridHeight(), map.isWrapX(), map.isWrapY());
	}

	bool outsideCity(const CvCity& city)
	{
		if (!outside(*city.plot())) return false;
		if (globeTeam == NO_TEAM || !city.isRevealed(globeTeam, true)) return true;
		const CvMap& map = GC.getMap();
		return !globeArea.contains(GraphicsPagingWindow::Tile(city.getX(), city.getY()),
			map.getGridWidth(), map.getGridHeight(), map.isWrapX(), map.isWrapY());
	}

	bool billboardOnly()
	{
		return distant;
	}

	static void releaseCity(CvCity& city)
	{
		if (!MapCityArt::persistent()) MapCityArt::hide(city);
		city.setVisible(false);
		city.removeEntity();
		city.destroyEntity();
	}

	static bool updateGlobeArea(bool resetView)
	{
		static DWORD lastSample;
		const DWORD now = GetTickCount();
		if (!resetView && now - lastSample < 100) return false;
		lastSample = now;
		// Picking on the curved map is expensive even when nothing moves.
		// The camera zoom getter is available only through CyCamera.
		static const CvPlot* lastCamera;
		static long lastZoom;
		static RECT lastClient;
		const CvPlot* camera = gDLL->getInterfaceIFace()->getLookAtPlot();
		RECT client = {};
		GetClientRect(GetActiveWindow(), &client);
		long zoom = -1;
		if (Cy::call_optional("CvAppInterface", "getGlobeCameraZoom", zoom)
			&& !resetView && camera == lastCamera && zoom == lastZoom && EqualRect(&client, &lastClient)) return false;
		lastCamera = camera;
		lastZoom = zoom;
		lastClient = client;
		const CvMap& map = GC.getMap();
		const GraphicsPagingWindow::ViewArea screen = CvPlotPaging::measureGlobeView(map);
		const int dx = GraphicsPagingWindow::signedOffset(globeArea.x, screen.x, map.getGridWidth(), map.isWrapX());
		const int dy = GraphicsPagingWindow::signedOffset(globeArea.y, screen.y, map.getGridHeight(), map.isWrapY());
		// Leave space for billboards crossing the screen edge and reuse the
		// outer margin during small moves. Shrink again when zooming in.
		if (!resetView && globeArea.contains(dx + screen.left - 2, dy + screen.bottom - 2)
			&& globeArea.contains(dx + screen.right + 2, dy + screen.top + 2)
			&& globeArea.right - globeArea.left <= screen.right - screen.left + 14
			&& globeArea.top - globeArea.bottom <= screen.top - screen.bottom + 14) return false;
		globeArea = screen;
		globeArea.left -= 4;
		globeArea.right += 4;
		globeArea.bottom -= 4;
		globeArea.top += 4;
		return true;
	}

	// The native billboard needs a city entity. Leave the regular model and
	// border areas untouched, and resolve IDs again if a city changes hands.
	static void updateGlobeCities(TeamTypes team)
	{
		if (updateGlobeArea(globeTeam != team))
		{
			const bool changedTeam = globeTeam != NO_TEAM && globeTeam != team;
			globeTeam = team;
			pendingGlobeCities.clear();
			for (int i = 0; i < MAX_PLAYERS; ++i)
			{
				const CvPlayer& player = GET_PLAYER((PlayerTypes)i);
				if (!player.isAlive()) continue;
				foreach_(CvCity* city, player.cities())
				{
					if (city->getEntity())
					{
						if (outsideCity(*city)) releaseCity(*city);
						else if (changedTeam) city->updateVisibility();
					}
					else if (city->isRevealed(team, true) && !outsideCity(*city))
						pendingGlobeCities.push_back(city->getIDInfo());
				}
			}
		}
		if (pendingGlobeCities.empty()) return;
		win32::Stopwatch timer;
		timer.Start();
		while (!pendingGlobeCities.empty() && timer.ElapsedMilliseconds() < 2.0)
		{
			CvCity* city = ::getCity(pendingGlobeCities.front());
			pendingGlobeCities.pop_front();
			if (city && !city->getEntity() && city->isRevealed(team, true))
				city->updateVisibility();
		}
	}

	bool outsideModels(const CvPlot& plot)
	{
		if (!enabled() || full) return false;
		const CvMap& map = GC.getMap();
		return !models.contains(GraphicsPagingWindow::Tile(plot.getX(), plot.getY()),
			map.getGridWidth(), map.getGridHeight(), map.isWrapX(), map.isWrapY());
	}

	bool outsideUnitModels(const CvPlot& plot)
	{
		return outsideModels(plot) && GC.getENABLE_DYNAMIC_UNIT_ENTITIES();
	}

	void deferUnitRelease(const CvUnit& unit)
	{
		if (CvUnit::isRealEntity(unit.getEntity()))
		{
			const PendingUnit entry = { unit.getIDInfo(), GetTickCount() };
			pendingUnits.push_back(entry);
		}
	}

	static void releaseUnits()
	{
		if (pendingUnits.empty() || full || CvMap::isSwitchInProgress()
			|| current != GC.getMap().getCurrentViewport() || CvPlotPaging::landmarksOnly()) return;
		const DWORD now = GetTickCount();
		for (int i = 0; i < 16 && !pendingUnits.empty() && now - pendingUnits.front().since >= 500; ++i)
		{
			const IDInfo id = pendingUnits.front().id;
			pendingUnits.pop_front();
			CvUnit* unit = ::getUnit(id);
			if (!CvUnit::isValidCommandUnit(unit) || !CvUnit::isRealEntity(unit->getEntity())
				|| !outsideUnitModels(*unit->plot())) continue;
			if (unit->IsSelected() || unit->isDelayedDeath() || unit->getGroup()->isBusy())
			{
				deferUnitRelease(*unit);
				continue;
			}
			unit->reloadEntity(false, true);
		}
	}

	static void moveModels(const CvMap& map, const GraphicsPagingWindow::ViewArea& next,
		const GraphicsPagingWindow::ViewArea& keep, bool resetView)
	{
		using namespace GraphicsPagingWindow;
		const ViewArea empty;
		const int w = map.getGridWidth(), h = map.getGridHeight();
		const bool wrapX = map.isWrapX(), wrapY = map.isWrapY();
		if (!resetView && !full && models.sameAs(next) && retention.sameAs(keep)) return;
		if (resetView || full) entering.clear();
		std::deque<Tile> departing;
		if (!resetView && !full)
		{
			updateViewQueue(departing, empty, empty, retention, keep, w, h, wrapX, wrapY);
		}
		updateViewQueue(entering, resetView || full ? empty : models, empty, next, empty, w, h, wrapX, wrapY);
		// A short reversal can reuse the native animation controllers. A jump
		// should release them before populating the new camera footprint.
		const bool scroll = !resetView && !full && models.contains(Tile(next.x, next.y), w, h, wrapX, wrapY);
		if (!scroll) clearSavedModels();
		else if (!departing.empty()) savedSince = GetTickCount();
		models = next;
		retention = keep;
		if (full && !resetView)
		{
			// Returning from the globe or editor can leave models anywhere.
			for (int i = 0; i < map.numPlots(); ++i)
			{
				CvPlot* plot = map.plotByIndex(i);
				if (!models.contains(Tile(plot->getX(), plot->getY()), w, h, wrapX, wrapY))
					plot->setLandscapeModels(false);
			}
		}
		for (std::deque<Tile>::const_iterator it = departing.begin(); it != departing.end(); ++it)
		{
			if (CvPlot* plot = map.plot(it->x, it->y)) plot->setLandscapeModels(false, scroll);
		}
	}

	static void loadModels()
	{
		if (distant || zoomChanging || entering.empty() || !enabled() || full || CvMap::isSwitchInProgress()
			|| current != GC.getMap().getCurrentViewport() || CvPlotPaging::landmarksOnly()) return;
		win32::Stopwatch timer;
		timer.Start();
		while (!entering.empty() && timer.ElapsedMilliseconds() < 2.0)
		{
			const GraphicsPagingWindow::Tile tile = entering.front();
			entering.pop_front();
			if (CvPlot* plot = GC.getMap().plot(tile.x, tile.y)) plot->setLandscapeModels(true);
		}
	}

	static void configure(bool adaptive, bool terrain, bool units)
	{
		requested = adaptive;
		unitRenderer = units;
		MapUnits::configure(units);
		if (!terrain) return;
#if defined(_WIN32) && defined(_M_IX86)
		RollingTerrainMaterials::ground = reinterpret_cast<RollingTerrainMaterials::GroundBridge>(
			GetProcAddress(GetModuleHandleA("d3d9.dll"), "C2CMapGround1"));
		if (RollingTerrainMaterials::ground && (!GC.isENABLE_NATIVE_EXE_PATCHES()
			|| !RollingTerrainMaterials::supported()
			|| !RollingTerrainMaterials::ground(RollingTerrainMaterials::composeGround, -1, -1)))
			RollingTerrainMaterials::ground = NULL;
		improvementArt = reinterpret_cast<ImprovementArt>(GetProcAddress(GetModuleHandleA("d3d9.dll"), "C2CMapImprovements1"));
		objectArt = reinterpret_cast<ObjectArt>(GetProcAddress(GetModuleHandleA("d3d9.dll"), "C2CMapObjects1"));
		upload = reinterpret_cast<UploadSurface>(GetProcAddress(GetModuleHandleA("d3d9.dll"), "C2CMapSurface3"));
		crossingArt = upload != NULL;
		routeExits = crossingArt ? reinterpret_cast<RouteExits>(GetProcAddress(GetModuleHandleA("d3d9.dll"), "C2CMapRouteExits1")) : NULL;
		if (!upload) upload = reinterpret_cast<UploadSurface>(GetProcAddress(GetModuleHandleA("d3d9.dll"), "C2CMapSurface2"));
		const BYTE* image = GC.isENABLE_NATIVE_EXE_PATCHES() ? reinterpret_cast<const BYTE*>(GetModuleHandleA(NULL)) : NULL;
		const BYTE lookup[] = { 0x6A, 0x01, 0x51, 0x8B, 0xC8, 0xFF, 0x15, 0x58, 0x29, 0xBC, 0x00, 0x83, 0xF8, 0xFF };
		HMODULE core = GetModuleHandleA("CvGameCoreDLL.dll");
		ownerGetter = core ? GetProcAddress(core, "?getRevealedOwner@CvPlot@@QBE?AW4PlayerTypes@@W4TeamTypes@@_N@Z") : NULL;
		if (ownerGetter && size_t(image) == 0x400000
			&& RollingTerrainMaterials::imageRange(image, image + 0x1FCEFE, sizeof(lookup), RollingTerrainMaterials::codeAccess)
			&& RollingTerrainMaterials::imageRange(image, image + 0x7C2958, sizeof(ownerGetter), RollingTerrainMaterials::dataAccess)
			&& !memcmp(image + 0x1FCEFE, lookup, sizeof(lookup)))
		{
			borderImage = image;
			resolveBorderReader();
		}
		if (upload && RollingTerrainMaterials::ground)
		{
			MapCityArt::configure();
			MapMarkers::configure(GetModuleHandleA("d3d9.dll"));
		}
		if (adaptive && upload && RollingTerrainMaterials::ground)
			terrainView = reinterpret_cast<ViewBridge>(GetProcAddress(GetModuleHandleA("d3d9.dll"), "C2CMapView1"));
		if (upload && RollingTerrainMaterials::ground)
			plotFog = reinterpret_cast<FogBridge>(GetProcAddress(GetModuleHandleA("d3d9.dll"), "C2CMapFog1"));
		if (upload && (borderReader || borderImage) && RollingTerrainMaterials::ground)
		{
			HMODULE bridge = GetModuleHandleA("d3d9.dll");
			borders = reinterpret_cast<BorderBridge>(GetProcAddress(bridge, "C2CMapBorders2"));
			allViewBorders = borders != NULL;
			if (!borders) borders = reinterpret_cast<BorderBridge>(GetProcAddress(bridge, "C2CMapBorders1"));
		}
#endif
	}

	static CvPlotPaging::TerrainView measureView(const CvMap& map, const CvViewport* view, const CvPlot* camera, bool stable)
	{
		// On a jump the renderer can still describe the frame before the
		// move. Only associate a full sample with a settled camera centre.
		static float previous[16];
		static RECT client;
		float clip[16];
		RECT size;
		const HWND window = GetActiveWindow();
		const bool known = stable && terrainView && !GC.viewportsEnabled() && !heightsDirty
			&& !IsIconic(window) && GetClientRect(window, &size)
			&& terrainView(map.getGridWidth(), map.getGridHeight(), clip);
		if (known && measured.valid && EqualRect(&client, &size) && !memcmp(previous, clip, sizeof(clip)))
			return measured;
		const CvPlotPaging::TerrainView visible = CvPlotPaging::measureTerrainView(map, *view, *camera, 0, 0, 0);
		measured.valid = false;
		if (known && visible.valid)
		{
			measured = visible;
			client = size;
			memcpy(previous, clip, sizeof(clip));
		}
		return visible;
	}

	// Only the old rectangle can have departing billboards. Recheck the
	// overlap for cities that changed visibility or owner during a move.
	static void updateCityRows(const CvMap& map, const GraphicsPagingWindow::ViewArea& window, bool departing)
	{
		using namespace GraphicsPagingWindow;
		const int w = map.getGridWidth(), h = map.getGridHeight();
		const bool wx = map.isWrapX(), wy = map.isWrapY();
		const int first = wy ? std::max(window.bottom, -h/2) : std::max(window.bottom, -window.y);
		const int last = wy ? std::min(window.top, (h-1)/2) : std::min(window.top, h-1-window.y);
		for (int dy = first; dy <= last; ++dy)
		{
			const int y = mapCoordinate(window.y+dy, h, wy);
			const std::vector<int>& row = cityRows[y];
			for (size_t i = 0; i < row.size(); ++i)
			{
				const int x = row[i];
				if (!window.contains(signedOffset(window.x, x, w, wx), dy)
					|| (departing && area.contains(Tile(x, y), w, h, wx, wy))) continue;
				CvCity* city = map.plot(x, y)->getPlotCity();
				if (!city) continue;
				if (departing)
				{
					if (city->getEntity()) releaseCity(*city);
				}
				else if (!city->getEntity() && city->isRevealed(surfaceTeam, true)) city->updateVisibility();
			}
		}
	}

	static void update()
	{
		if ((!enabled() && !upload && !unitRenderer) || !GC.IsGraphicsInitialized() || !GC.getGame().isFinalInitialized()
			|| CvMap::isSwitchInProgress() || GC.getGame().getActiveTeam() == NO_TEAM) return;
		const CvMap& map = GC.getMap();
		const CvViewport* view = map.getCurrentViewport();
		if (!view) return;
		updateSurface(map);
		const bool all = gDLL->GetWorldBuilderMode()
			|| view->getTransformType() != VIEWPORT_TRANSFORM_TYPE_WINDOW;
		const bool globe = !all && gDLL->getEngineIFace()->isGlobeviewUp();
#if defined(_WIN32) && defined(_M_IX86)
		if (globe && layers && RollingTerrainMaterials::ground)
		{
			static const void* const reader = resolveUnitBarReader();
			globeUnitBarReader = reader;
		}
		else if (globeUnitBarReader)
		{
			// The EXE can clear the global dirty bit while bars are hidden.
			// Replay it once for the landing view, even after a camera jump.
			globeUnitBarReader = NULL;
			gDLL->getInterfaceIFace()->setDirty(UnitInfo_DIRTY_BIT, true);
		}
#endif
		MapMarkers::update(map, view->getGridWidth() == map.getGridWidth()
			&& view->getGridHeight() == map.getGridHeight() && view->getTransformType() == VIEWPORT_TRANSFORM_TYPE_WINDOW);
		updateBorders(!all && !globe);
		if (unitRenderer) MapUnits::update(map, !all, globe);
		if (unitRenderer) MapFlags::sync(map, !all, !globe && !CvPlotPaging::landmarksOnly()
			&& !gDLL->getInterfaceIFace()->isBareMapMode());
		if (all) MapCityArt::display(false);
		// Special views, fading exploration and the city screen can deliberately
		// shade a visible plot differently from the active team visibility.
		terrainActive = layers && RollingTerrainMaterials::ground && !all && !globe && !surfaceDebug;
		usingPlotFog = plotFog && layers && !all && !globe && !surfaceDebug
			&& !gDLL->getInterfaceIFace()->isCityScreenUp() && !gDLL->getInterfaceIFace()->isBareMapMode()
			&& !GC.getGame().isModderGameOption(MODDERGAMEOPTION_FOGWAR_DECAY);
		if (plotFog) plotFog(usingPlotFog);
		// Only AMR should page entities and limit the active area.
		if (!enabled())
		{
			current = view;
			MapCityArt::display(!all && !globe);
			return;
		}
		static int savedTurn = -1;
		static TeamTypes savedTeam = NO_TEAM;
		if (all || globe || savedTurn != GC.getGame().getGameTurn() || savedTeam != GC.getGame().getActiveTeam()
			|| (savedSince && GetTickCount() - savedSince >= 5000))
		{
			clearSavedModels();
			savedSince = 0;
			savedTurn = GC.getGame().getGameTurn();
			savedTeam = GC.getGame().getActiveTeam();
		}
		if (globe)
		{
			distant = true;
			MapCityArt::display(false);
			if (!MapMarkers::enabled()) updateGlobeCities(GC.getGame().getActiveTeam());
			return;
		}
		// Reconcile cities even when the camera returns to the same plot.
		const bool leavingGlobe = globeTeam != NO_TEAM;
		const GraphicsPagingWindow::ViewArea previousArea = area;
		const bool localCities = !all && !full && !leavingGlobe && view == current && artReady && layers
			&& cityRows.size() == map.getGridHeight() && !GC.viewportsEnabled();
		const bool resetView = current != view;
		std::vector<int> bounds;
		if (all)
		{
			if (!resetView && full && !leavingGlobe) return;
			distant = false;
			entering.clear();
			pendingUnits.clear();
		}
		else
		{
			const CvPlot* camera = gDLL->getInterfaceIFace()->getLookAtPlot();
			if (!camera || map.plot(camera->getX(), camera->getY()) != camera) return;
			const int x = camera->getX(), y = camera->getY();
			static int lastX, lastY, lastSpan;
			static DWORD lastSample;
			const DWORD now = GetTickCount();
			const bool sameCenter = !resetView && !full && x == lastX && y == lastY;
			if (sameCenter && !leavingGlobe && now - lastSample < 100) return;
			lastX = x;
			lastY = y;
			lastSample = now;
			const CvPlotPaging::TerrainView visible = measureView(map, view, camera, sameCenter && !leavingGlobe);
			// Missing rays at a pole should not shrink the visible area.
			const int rx = visible.valid ? 2 : 12, ry = visible.valid ? 2 : 8;
			const int left = std::min(-rx, visible.screen.left), right = std::max(rx, visible.screen.right);
			const int bottom = std::min(-ry, visible.screen.bottom), top = std::max(ry, visible.screen.top);
			// sampleScreen already includes a one-tile guard. Keep models in the
			// outer margin on reversals, but do not load that margin on jumps.
			GraphicsPagingWindow::ViewArea keep(x, y);
			keep.left = left - 2;
			keep.right = right + 2;
			keep.bottom = bottom - 2;
			keep.top = top + 2;
			GraphicsPagingWindow::ViewArea next = keep;
			if (visible.valid)
			{
				next.left = left;
				next.right = right;
				next.bottom = bottom;
				next.top = top;
			}
			// Estimate tile width from the sampled footprint without the guard
			// tiles. Scale the thresholds down on smaller displays so normal
			// play still has models. The gap avoids toggling at a zoom step.
			if (resetView || full) distant = false;
			const int span = visible.screen.right - visible.screen.left - 2;
			// Avoid filling transient rings during a zoom. Allow one tile of
			// projection jitter and never delay a move to another plot.
			zoomChanging = sameCenter && visible.valid && lastSpan > 0 && std::abs(span - lastSpan) > 1;
			lastSpan = visible.valid ? span : 0;
			RECT client;
			if (visible.screenSamples && span > 0 && GetClientRect(GetActiveWindow(), &client)
				&& client.right > 0 && client.bottom > 0)
			{
				const int pixels = client.right / span;
				const int height = std::min(1440, (int)client.bottom);
				distant = distant ? pixels * 1440 < 120 * height : pixels * 1440 <= 104 * height;
			}
			// Freeze both the resident window and its unfinished queue. On
			// zoom-in moveModels discards stale requests before loading again.
			// Borders, signs and city billboards keep following the camera.
			if (!distant && !zoomChanging) moveModels(map, next, keep, resetView);
			else if (resetView || full)
			{
				const GraphicsPagingWindow::ViewArea empty;
				moveModels(map, empty, empty, resetView);
			}
			const int dx = GraphicsPagingWindow::signedOffset(area.x, x, map.getGridWidth(), map.isWrapX());
			const int dy = GraphicsPagingWindow::signedOffset(area.y, y, map.getGridHeight(), map.isWrapY());
			// Keep the artificial edge of the ownership grid off screen. Reuse
			// the margin while scrolling, but shrink again after zooming in.
			const bool keepArea = !resetView && !full && area.contains(dx + left - 2, dy + bottom - 2)
				&& area.contains(dx + right + 2, dy + top + 2)
				&& area.right - area.left <= right - left + 16 && area.top - area.bottom <= top - bottom + 16;
			MapCityArt::display(!distant);
			if (keepArea && !leavingGlobe) return;
			if (!keepArea)
			{
				area.x = x;
				area.y = y;
				area.left = left - 5;
				area.right = right + 5;
				area.bottom = bottom - 5;
				area.top = top + 5;
				const int data[] = { x, y, area.left, area.right, area.bottom, area.top,
					map.isWrapX() ? map.getGridWidth() : 0, map.isWrapY() ? map.getGridHeight() : 0 };
				bounds.assign(data, data + 8);
			}
		}
		if (leavingGlobe)
		{
			globeTeam = NO_TEAM;
			pendingGlobeCities.clear();
		}
		current = view;
		full = all;
		// Without a distance pager, restore the missing layers once on entry
		// to the globe or editor. Showing the lines also rebuilds plot layouts.
		if (all && !GC.isGraphicalPaging())
		{
			for (int i = 0; i < map.numPlots(); ++i)
				map.plotByIndex(i)->setRequireGraphicsVisible(ECvPlotGraphics::ROUTE | ECvPlotGraphics::RIVER | ECvPlotGraphics::FEATURE, true);
		}
		const bool refreshOverlays = all || !bounds.empty();
		if (refreshOverlays && borderReader && !gpuBorders) gDLL->getEngineIFace()->SetDirty(CultureBorders_DIRTY_BIT, true);
		// Keep CvCity and its simulation data alive, recreating the native
		// entity only on entry. The Fast Terrain overlay is independent.
		if (localCities)
		{
			updateCityRows(map, previousArea, true);
			updateCityRows(map, area, false);
		}
		else for (int i = 0; i < MAX_PLAYERS; ++i)
		{
			const CvPlayer& player = GET_PLAYER((PlayerTypes)i);
			if (!player.isAlive()) continue;
			if (all && GC.getENABLE_DYNAMIC_UNIT_ENTITIES())
			{
				foreach_(CvUnit* unit, player.units())
				{
					if (unit->isUsingDummyEntities() && CvUnit::isValidCommandUnit(unit))
						unit->reloadEntity(false, true);
				}
			}
			foreach_(CvCity* city, player.cities())
			{
				if (outside(*city->plot()))
				{
					if (city->getEntity()) releaseCity(*city);
				}
				else if (!city->getEntity()) city->updateVisibility();
			}
		}
		if (refreshOverlays) Cy::call("CvAppInterface", "updateCameraSigns", Cy::Args() << bounds << resetView);
	}
}

bool CvViewport::isRollingCameraZoomLimited()
{
	return RollingCameraScroll::isZoomLimited();
}

void CvViewport::updateRollingFrame()
{
	if (WorldTurn::pending() || SceneRedraw::state.active) return;
	if (GC.IsGraphicsInitialized() && GC.getGame().isFinalInitialized() && !Win32::isRenderWindowReady()) return;
	LandscapeOverlays::update();
	LandscapeOverlays::loadModels();
	LandscapeOverlays::releaseUnits();
	if (rollingViewportMode() == ROLLING_X && GC.IsGraphicsInitialized() && GC.getGame().isFinalInitialized())
	{
		CvViewport* const viewport = GC.getCurrentViewport();
		const bool rolling = viewport && GC.viewportsEnabled()
			&& viewport->m_mode == VIEWPORT_MODE_INITIALIZED && viewport->usesRollingX();
		RollingCameraScroll::setActive(rolling);
		if (viewport && !viewport->hasPendingAction()) viewport->updateRollingWorldEdges();
		const int remaining = viewport ? viewport->m_rollingColumns : 0;
		if (viewport && (!viewport->hasPendingAction() || viewport->m_rollingSeamCount)) viewport->updateRollingX(true);
		// If the next batch was interrupted, publish the partial shift once.
		if (viewport && viewport->m_rollingBordersPending && remaining == viewport->m_rollingColumns)
		{
			gDLL->getEngineIFace()->SetDirty(CultureBorders_DIRTY_BIT, true);
			viewport->m_rollingBordersPending = false;
		}
		if (viewport && !viewport->hasPendingAction()) viewport->updateRollingWorldEdges();
		if (viewport) updateUnpagedRollingGraphics(*viewport);
		if (viewport && !viewport->m_jumpBuilders.empty() && !viewport->hasPendingAction())
		{
			viewport->updateJumpBuilders();
		}
		// Advance a map or unit jump outside the input callback, without waiting
		// for another game tick. A map change can pump render messages.
		if (rolling
			&& !viewport->m_sectorPreload && !viewport->m_rollingXInProgress && !CvMap::isSwitchInProgress()
			&& !viewport->m_bSelectCity && !viewport->m_bDisplayCityScreen
			&& ((!viewport->m_sectorSwitch && viewport->m_state == VIEWPORT_ACTION_STATE_BRING_INTO_VIEW)
				|| (viewport->m_sectorSwitch && (viewport->m_state == VIEWPORT_ACTION_STATE_BRING_INTO_VIEW_COMPLETE
					|| viewport->m_state == VIEWPORT_ACTION_STATE_SET_SELECTION
					|| viewport->m_state == VIEWPORT_ACTION_STATE_SET_LOOKAT)))
			&& viewport->isRollingJumpTarget())
		{
			viewport->processActionState();
		}
		if (viewport) viewport->restoreBrowsingSelection();
	}
	else
	{
		RollingCameraScroll::setActive(false);
	}
}

ECvPlotGraphics::type CvViewport::rollingModelRequests(const CvPlot& plot, ECvPlotGraphics::type requested) const
{
	if (rollingViewportMode() != ROLLING_X || m_rollingXInProgress || m_rollingPlotWork.empty()
		|| !usesRollingX() || !isInViewport(plot.getX(), plot.getY()))
	{
		return ECvPlotGraphics::NONE;
	}
	const unsigned char pending = m_rollingPlotWork[plotNum(getViewportXFromMapX(plot.getX()), getViewportYFromMapY(plot.getY()))];
	ECvPlotGraphics::type ready = static_cast<ECvPlotGraphics::type>(pending & requested);
	if ((ready & ECvPlotGraphics::UNIT) && !plot.isActiveVisible(false)) ready &= ~ECvPlotGraphics::UNIT;
	if (ready & ECvPlotGraphics::CITY)
	{
		const CvCity* const city = plot.getPlotCity();
		if (!city || !city->isRevealed(GC.getGame().getActiveTeam(), false)) ready &= ~ECvPlotGraphics::CITY;
	}
	return ready;
}

ECvPlotGraphics::type CvViewport::takeRollingModelRequests(const CvPlot& plot, ECvPlotGraphics::type requested)
{
	const ECvPlotGraphics::type ready = rollingModelRequests(plot, requested);
	if (ready != ECvPlotGraphics::NONE)
	{
		unsigned char& pending = m_rollingPlotWork[plotNum(getViewportXFromMapX(plot.getX()), getViewportYFromMapY(plot.getY()))];
		pending &= ~ready;
		if (!(pending & (ECvPlotGraphics::UNIT | ECvPlotGraphics::CITY)))
		{
			const auto candidate = std::find(m_rollingModelCandidates.begin(), m_rollingModelCandidates.end(), &plot);
			if (candidate != m_rollingModelCandidates.end()) m_rollingModelCandidates.erase(candidate);
		}
	}
	return ready;
}

bool CvViewport::isRollingWorldVoid(const CvPlot& plot) const
{
	if (!usesRollingX() || !isInViewport(plot.getX(), plot.getY())
		|| m_pMap->plot(plot.getX(), plot.getY()) != &plot) return false;
	const int index = plotNum(getViewportXFromMapX(plot.getX()), getViewportYFromMapY(plot.getY()));
	return index >= 0 && index < static_cast<int>(m_rollingWorldVoid.size()) && m_rollingWorldVoid[index];
}

void CvViewport::updateRollingWorldEdges()
{
	if (!usesRollingX() || m_mode != VIEWPORT_MODE_INITIALIZED
		|| gDLL->getEngineIFace()->isGlobeviewUp() || gDLL->getEngineIFace()->isCameraLocked()
		|| gDLL->getInterfaceIFace()->isCityScreenUp()) return;
	const int edgeX = RollingWorldEdge::side(m_pMap->isWrapX(), m_iXOffset, m_iXSize, m_pMap->getGridWidth());
	const int edgeY = usesRollingY()
		? RollingWorldEdge::side(m_pMap->isWrapY(), m_iYOffset, m_iYSize, m_pMap->getGridHeight()) : 0;
	// The native scene wraps its resident slots even in the middle of the world.
	// Keep the camera inside the resident buffer while strip/seam work catches up.
	const int guardX = m_pMap->getGridWidth() > m_iXSize
		? RollingWorldEdge::cameraGuard(m_iXSize, RollingViewport::HorizontalMargin, RollingViewport::HorizontalStep) : -1;
	const int guardY = usesRollingY()
		? RollingWorldEdge::cameraGuard(m_iYSize, RollingViewport::VerticalMargin, RollingViewport::VerticalStep) : -1;
	CvDLLEngineIFaceBase* const engine = gDLL->getEngineIFace();
	float width, height;
	engine->GetLandscapeGameDimensions(width, height);
	if (width <= 0.0f || height <= 0.0f) return;
	bool succeeded = false;
	const long encoded = Cy::call<long>("CvAppInterface", "clampViewportWorldCamera", Cy::Args()
		<< plotXToPointX(m_rollingX.slot(0)) << plotYToPointY(m_rollingY.slot(0))
		<< width << height << m_iXSize << m_iYSize << edgeX << edgeY << !m_edgeCameraActive
		<< guardX << guardY, &succeeded);
	if (!succeeded) return;
	m_edgeCameraActive = true;
	if (!edgeX && !edgeY && std::find(m_rollingWorldVoid.begin(), m_rollingWorldVoid.end(), 1) == m_rollingWorldVoid.end()) return;
	const int cameraX = encoded % 256, cameraY = encoded / 256;
	bool changed = false;
	// Only change slots whose nearest rendered copy is beyond the real world.
	// Gameplay terrain, ownership, exploration and map dimensions stay intact.
	for (int y = 0; y < m_iYSize; ++y)
	{
		for (int x = 0; x < m_iXSize; ++x)
		{
			const int index = plotNum(x, y);
			const bool empty = RollingWorldEdge::isVoid(m_rollingX.distance(x), cameraX, m_iXSize, edgeX)
				|| RollingWorldEdge::isVoid(m_rollingY.distance(y), cameraY, m_iYSize, edgeY);
			CvPlot& resident = *plot(x, y);
			if (empty == (m_rollingWorldVoid[index] != 0))
			{
				if (empty) hideRollingModels(resident);
				continue;
			}
			m_rollingWorldVoid[index] = empty;
			changed = true;
			if (m_rollingPlotWork[index] & ROLLING_TERRAIN)
			{
				m_rollingPlotWork[index] &= ~ROLLING_TERRAIN;
				--m_rollingTerrainPending;
			}
			// Clear placeholders before RebuildPlot reads the exported terrain.
			m_rollingUnrevealedTerrain[index] = false;
			m_rollingPlotWork[index] &= ~ROLLING_BLACK_ART;
			if (empty)
			{
				resident.destroyGraphics(false);
				resident.setRequireGraphicsVisible(ECvPlotGraphics::ALL, false, false);
				// These plots remain resident. The EXE iterates their cities and
				// dereferences each entity even when its model is hidden.
				hideRollingModels(resident);
				engine->BlackenVisibility(resident.getFOWIndex());
			}
			engine->RebuildPlot(x, y, true, true);
			engine->RebuildRiverPlotTile(x, y, true, false);
			engine->RebuildTileArt(x, y);
			if (!empty)
			{
				// A restored slot must expose real art and restore its native FOW.
				// setupGraphical() restores models only; it does not undo BlackenVisibility.
				const TeamTypes team = GC.getGame().getActiveTeam();
				if (team != NO_TEAM && resident.isRevealed(team, false))
				{
					if (resident.isActiveVisible(false) || gDLL->getInterfaceIFace()->isBareMapMode())
						engine->LightenVisibility(resident.getFOWIndex());
					else engine->DarkenVisibility(resident.getFOWIndex());
				}
				if (CvCity* city = resident.getPlotCity())
				{
					city->setupGraphical();
					city->updateVisibility();
				}
				foreach_(CvUnit* unit, resident.units()) unit->setupGraphical();
				resident.setRequireGraphicsVisible(ECvPlotGraphics::ALL, true, false);
				resident.setupGraphical();
			}
		}
	}
	if (changed)
	{
		engine->SetDirty(CultureBorders_DIRTY_BIT, true);
		CvDLLInterfaceIFaceBase* const ui = gDLL->getInterfaceIFace();
		ui->setDirty(GlobeLayer_DIRTY_BIT, true);
		ui->setDirty(CityInfo_DIRTY_BIT, true);
		ui->setDirty(ColoredPlots_DIRTY_BIT, true);
		ui->setDirty(HighlightPlot_DIRTY_BIT, true);
	}
}

bool CvViewport::isRollingTerrainDeferred(const CvPlot& plot) const
{
	if (isRollingWorldVoid(plot)) return true;
	if (!rollingTerrainFootprint() || (!m_rollingTerrainPending && !skipRollingUnrevealedTerrain())
		|| !usesRollingX() || !isInViewport(plot.getX(), plot.getY()) || m_pMap->plot(plot.getX(), plot.getY()) != &plot)
	{
		return false;
	}
	const int index = plotNum(getViewportXFromMapX(plot.getX()), getViewportYFromMapY(plot.getY()));
	return (m_rollingPlotWork[index] & ROLLING_TERRAIN) != 0 || m_rollingUnrevealedTerrain[index];
}

bool CvViewport::restoreRollingUnrevealedTerrain(CvPlot& plot)
{
	if (isRollingWorldVoid(plot) || !skipRollingUnrevealedTerrain() || !rollingTerrainFootprint() || m_rollingXInProgress || !usesRollingX()
		|| !isInViewport(plot.getX(), plot.getY()) || m_pMap->plot(plot.getX(), plot.getY()) != &plot)
	{
		return false;
	}
	const int x = getViewportXFromMapX(plot.getX());
	const int y = getViewportYFromMapY(plot.getY());
	const int index = plotNum(x, y);
	const TeamTypes team = GC.getGame().getActiveTeam();
	if (!m_rollingUnrevealedTerrain[index] || team == NO_TEAM
		|| (!plot.isRevealed(team, true) && !plot.isAdjacentRevealed(team, true)))
	{
		return false;
	}
	win32::Stopwatch timer;
	timer.Start();
	m_rollingXInProgress = true;
	m_rollingUnrevealedTerrain[index] = false;
	m_rollingPlotWork[index] |= ROLLING_TERRAIN;
	++m_rollingTerrainPending;
	int lightened = 0, darkened = 0;
	if (plot.isWater()) gDLL->getEngineIFace()->RebuildPlot(x, y, true, false);
	finishRollingTerrain(plot, x, y, lightened, darkened);
	m_rollingXInProgress = false;
	plot.showRequiredGraphics(true);
	gDLL->getEngineIFace()->MarkBridgesDirty();
	logTerrainFootprint("black-reveal", plot, m_iXOffset, m_iYOffset, 0, 0, m_rollingTerrainPending,
		0, 0, 0, timer.ElapsedMilliseconds(), 0, lightened, darkened, 0, 1);
	return true;
}

void CvViewport::restoreAdjacentRollingUnrevealedTerrain(const CvPlot& plot)
{
	if (!skipRollingUnrevealedTerrain() || m_rollingXInProgress || !usesRollingX()) return;
	foreach_(CvPlot* adjacent, plot.adjacent()) restoreRollingUnrevealedTerrain(*adjacent);
}

bool CvViewport::usesRollingNeutralTerrain() const
{
	static const bool enabled = []()
	{
		char option[2] = { 0 };
		return GetEnvironmentVariableA("C2C_ROLLING_TERRAIN_NEUTRAL", option, sizeof(option)) == 1 && option[0] == '1';
	}();
	return enabled && rollingTerrainFootprint();
}

bool CvViewport::usesRollingTerrainTreeCleanup() const
{
	static const bool enabled = []()
	{
		char option[2] = { 0 };
		return GetEnvironmentVariableA("C2C_ROLLING_TERRAIN_TREE_CLEANUP", option, sizeof(option)) != 1 || option[0] != '0';
	}();
	return enabled && rollingTerrainFootprint();
}

void CvViewport::finishRollingTerrain(CvPlot& plot, int x, int y, int& lightened, int& darkened)
{
	CvDLLEngineIFaceBase* const engine = gDLL->getEngineIFace();
	const int slot = plotNum(x, y);
	unsigned char& pending = m_rollingPlotWork[slot];
	const bool neutralTerrain = usesRollingNeutralTerrain();
	// An early look-ahead request may overtake pending background geometry.
	const int queued = m_rollingSeamCount;
	if (queued && DynamicViewportOptions::fastTerrainRedraw()) cancelRollingSeam(slot);
	const bool heights = neutralTerrain || queued != m_rollingSeamCount;
	// Expose the real visual terrain before the EXE reads it; FOW remains black until it is ready.
	if (neutralTerrain) pending &= ~ROLLING_TERRAIN;
	RollingTerrainMaterials::rebuild(engine, *this, x, y, heights, true);
	engine->RebuildRiverPlotTile(x, y, true, false);
	pending &= ~ROLLING_TERRAIN;
	engine->RebuildTileArt(x, y);
	// A rolling slot has already built its native tile art before the model queue runs.
	pending |= ECvPlotGraphics::FEATURE;
	--m_rollingTerrainPending;
	const TeamTypes team = GC.getGame().getActiveTeam();
	if (team != NO_TEAM && plot.isRevealed(team, false))
	{
		if (plot.isActiveVisible(false) || gDLL->getInterfaceIFace()->isBareMapMode())
		{
			engine->LightenVisibility(plot.getFOWIndex());
			++lightened;
		}
		else
		{
			engine->DarkenVisibility(plot.getFOWIndex());
			++darkened;
		}
	}
}

void CvViewport::refreshRollingTerrain(const CvPlot& camera, const CvPlotPaging::TerrainView& view, bool visibleOnly)
{
	if (m_rollingTerrainPending == 0) return;
	win32::Stopwatch timer;
	timer.Start();
	int visible = 0;
	int ahead = 0;
	int lightened = 0;
	int darkened = 0;
	const int lastPass = visibleOnly ? CvPlotPaging::TERRAIN_SCREEN : CvPlotPaging::TERRAIN_AHEAD;
	for (int pass = CvPlotPaging::TERRAIN_SCREEN; pass >= lastPass; --pass)
	{
		for (int index = 0; index < numPlots(); ++index)
		{
			if (!(m_rollingPlotWork[index] & ROLLING_TERRAIN)) continue;
			CvPlot& resident = *plotByIndex(index);
			if (view.priority(*m_pMap, resident.getX(), resident.getY()) != pass) continue;
			if (pass == CvPlotPaging::TERRAIN_AHEAD && (ahead >= 4 || timer.ElapsedMilliseconds() >= 12.0)) break;
			m_rollingXInProgress = true;
			finishRollingTerrain(resident, index % m_iXSize, index / m_iXSize, lightened, darkened);
			m_rollingXInProgress = false;
			resident.updateVisibility();
			resident.showRequiredGraphics(true);
			if (pass == CvPlotPaging::TERRAIN_SCREEN) ++visible;
			else ++ahead;
		}
	}
	if (visible || ahead)
	{
		gDLL->getEngineIFace()->MarkBridgesDirty();
		gDLL->getInterfaceIFace()->setDirty(HighlightPlot_DIRTY_BIT, true);
	}
	logTerrainFootprint("refresh", camera, m_iXOffset, m_iYOffset, view.screenSamples, 0, m_rollingTerrainPending,
		visible, visible, ahead, timer.ElapsedMilliseconds(), 0, lightened, darkened);
}

bool CvViewport::restoreRollingBlackPlotArt(CvPlot& plot, bool adjacentCoastRebuilt)
{
	if (!deferRollingBlackArt() || m_rollingXInProgress || !usesRollingX() || !isInViewport(plot.getX(), plot.getY()))
	{
		return false;
	}
	const int x = getViewportXFromMapX(plot.getX());
	const int y = getViewportYFromMapY(plot.getY());
	unsigned char& pending = m_rollingPlotWork[plotNum(x, y)];
	const TeamTypes team = GC.getGame().getActiveTeam();
	if (!(pending & ROLLING_BLACK_ART) || team == NO_TEAM)
	{
		return false;
	}
	const bool revealed = plot.isRevealed(team, true);
	if (!revealed && !plot.isAdjacentRevealed(team, true))
	{
		return false;
	}
	pending &= ~ROLLING_BLACK_ART;
	CvDLLEngineIFaceBase* const engine = gDLL->getEngineIFace();
	const bool rebuildCoast = !revealed && plot.isWater() && !adjacentCoastRebuilt;
	if (revealed || rebuildCoast) engine->RebuildPlot(x, y, true, true);
	engine->RebuildRiverPlotTile(x, y, true, false);
	engine->RebuildTileArt(x, y);
	if (rebuildCoast) plot.setLayoutDirty(true);
	if (FILE* trace = openRollingBlackPlotArtTrace())
	{
		logRollingBlackPlotArt(trace, "restore", plot, x, y, revealed);
		fclose(trace);
	}
	return revealed;
}

void CvViewport::restoreAdjacentRollingBlackPlotArt(const CvPlot& revealedPlot, bool adjacentCoastRebuilt)
{
	if (!deferRollingBlackArt() || m_rollingXInProgress || !usesRollingX()) return;
	foreach_(CvPlot* plot, revealedPlot.adjacent())
	{
		restoreRollingBlackPlotArt(*plot, adjacentCoastRebuilt);
	}
}

void CvViewport::updateRollingX(bool fromFrame)
{
	const RollingViewportMode mode = rollingViewportMode();
	if (mode == ROLLING_OFF || m_rollingXInProgress || !GC.viewportsEnabled()
		|| !GC.IsGraphicsInitialized() || m_mode != VIEWPORT_MODE_INITIALIZED
		|| m_transformType != VIEWPORT_TRANSFORM_TYPE_WINDOW || !usesRollingViewport() || !Win32::isRenderWindowReady())
	{
		return;
	}

	if (DynamicViewportOptions::fastTerrainRedraw()) RollingTerrainMaterials::initialize(*this, *m_pMap);

	// Finish visible seam work before admitting a strip. Background seams stay
	// queued by local slot; recycling a slot cancels its old occupant's task.
	if (m_rollingSeamCount)
	{
		const DWORD now = GetTickCount();
		if (!fromFrame && now - m_lastRollingFrame < 400) return;
		m_lastRollingFrame = now;
		CvPlotPaging::TerrainView terrainView;
		if (const CvPlot* camera = gDLL->getInterfaceIFace()->getLookAtPlot())
		{
			terrainView = CvPlotPaging::measureTerrainView(*m_pMap, *this, *camera,
				m_rollingTerrainLeadX, m_rollingTerrainLeadY, rollingTerrainAheadTiles(), rollingTerrainAheadTiles(true));
		}
		finishRollingSeam(terrainView);
	}
	if (hasPendingAction()) return;
	const CvGame& game = GC.getGame();
	const PlayerTypes player = game.getActivePlayer();
	CvDLLInterfaceIFaceBase* const ui = gDLL->getInterfaceIFace();
	const bool scripted = scriptedRollingViewportTest();
	if (player == NO_PLAYER || !GET_PLAYER(player).isHumanPlayer() || !GET_PLAYER(player).isTurnActive()
		|| GET_PLAYER(player).isEndTurn() || gDLL->GetAutorun() || game.getAIAutoPlay(player) > 0
		|| gDLL->GetWorldBuilderMode() || gDLL->getEngineIFace()->isGlobeviewUp() || ui->isCityScreenUp()
		|| (!scripted && (gDLL->getEngineIFace()->isCameraLocked() || ui->isDiploOrPopupWaiting()
			// A minimap/widget can retain focus while the native camera scrolls.
			// Frame maintenance must still replace the slots underneath that camera.
			|| (!fromFrame && (ui->isFocused() || ui->isFocusedWidget()))
			|| (ui->getInterfaceMode() != INTERFACEMODE_SELECTION && ui->getInterfaceMode() != INTERFACEMODE_AIRLIFT))))
	{
		return;
	}
	const CvPlot* const camera = ui->getLookAtPlot();
	if (!camera || !isInViewport(camera->getX(), camera->getY())) return;
	if (!fromFrame) logRollingPick(m_iXOffset, *camera);

	const DWORD now = GetTickCount();
	if (mode == ROLLING_X)
	{
		if (fromFrame) m_lastRollingFrame = now;
		else if (now - m_lastRollingFrame < 400) return;
	}
	const int distance = RollingViewport::wrap(camera->getX() - m_iXOffset, m_pMap->getGridWidth());
	const int horizontalMargin = std::min<int>(RollingViewport::HorizontalMargin, (m_iXSize - RollingViewport::HorizontalStep) / 2);
	const int delta = m_pMap->isWrapX()
		? RollingViewport::shiftForCamera(distance, RollingViewport::HorizontalStep, m_iXSize, horizontalMargin)
		: RollingViewport::shiftOnClippedAxis(camera->getX(), m_iXOffset, m_pMap->getGridWidth(), RollingViewport::HorizontalStep, horizontalMargin, m_iXSize);
	if (mode == ROLLING_X)
	{
		const int deltaY = usesRollingY()
			? RollingViewport::shiftOnClippedAxis(camera->getY(), m_iYOffset, m_pMap->getGridHeight(), RollingViewport::VerticalStep, std::min<int>(RollingViewport::VerticalMargin, (m_iYSize - RollingViewport::VerticalStep) / 2), m_iYSize) : 0;
		CvPlotPaging::TerrainView terrainView;
		const bool shiftPending = m_rollingColumns || delta || deltaY;
		const bool visibleFirst = DynamicViewportOptions::fastTerrainRedraw() || prioritizeRollingVisibleTerrain();
		const bool measureTerrain = rollingTerrainFootprint() && (m_rollingTerrainPending || shiftPending);
		if (rollingTerrainFootprint())
		{
			const int x = camera->getX();
			const int y = camera->getY();
			if (m_rollingTerrainCameraX >= 0 && (x != m_rollingTerrainCameraX || y != m_rollingTerrainCameraY))
			{
				const int width = m_pMap->getGridWidth();
				const int dx = RollingViewport::wrap(x - m_rollingTerrainCameraX + width / 2, width) - width / 2;
				const int dy = y - m_rollingTerrainCameraY;
				const bool jump = abs(dx) > RollingViewport::Step || abs(dy) > RollingViewport::Step;
				m_rollingTerrainLeadX = jump ? 0 : dx;
				m_rollingTerrainLeadY = jump ? 0 : dy;
			}
			m_rollingTerrainCameraX = x;
			m_rollingTerrainCameraY = y;
		}
		if (measureTerrain)
		{
			win32::Stopwatch projection;
			projection.Start();
			terrainView = CvPlotPaging::measureTerrainView(*m_pMap, *this, *camera,
				m_rollingTerrainLeadX, m_rollingTerrainLeadY, rollingTerrainAheadTiles(), rollingTerrainAheadTiles(true));
			logTerrainFootprint("projection", *camera, m_iXOffset, m_iYOffset, terrainView.screenSamples,
				0, m_rollingTerrainPending, 0, 0, 0, projection.ElapsedMilliseconds());
			// Keep the visible surface ready before moving the ring. Spend the look-ahead
			// budget on updates that do not already have a strip to rebuild.
			refreshRollingTerrain(*camera, terrainView, visibleFirst && shiftPending);
		}
		const int activeDelta = m_rollingVertical ? deltaY : delta;
		if (m_rollingColumns * activeDelta < 0)
		{
			const int origin = m_rollingVertical ? m_iYOffset : m_iXOffset;
			logRollingBatch(m_rollingShiftId, "cancel", origin, origin, *camera,
				abs(m_rollingColumns), 0, 0, now - m_rollingStart, m_rollingVertical);
			m_rollingColumns = 0;
		}
		if (m_rollingColumns == 0)
		{
			if (delta == 0 && deltaY == 0) return;
			m_rollingVertical = deltaY != 0 && delta == 0;
			if (visibleFirst && delta && deltaY && terrainView.valid)
			{
				const int xClearance = RollingViewport::screenClearance(delta, distance, terrainView.screen.left, terrainView.screen.right, m_iXSize);
				const int yClearance = RollingViewport::screenClearance(deltaY, camera->getY() - m_iYOffset,
					terrainView.screen.bottom, terrainView.screen.top, m_iYSize);
				// The camera is nearer to showing the edge with less clearance.
				m_rollingVertical = yClearance < xClearance;
			}
			m_rollingColumns = m_rollingVertical ? deltaY : delta;
			m_rollingStartX = m_rollingVertical ? m_iYOffset : m_iXOffset;
			m_rollingStart = now;
			m_rollingRebuilds = 0;
			++m_rollingShiftId;
		}

		const bool vertical = m_rollingVertical;
		const int previous = vertical ? m_iYOffset : m_iXOffset;
		const int batch = RollingViewport::nextBatch(m_rollingColumns, rollingColumnsPerUpdate());
		win32::Stopwatch timer;
		timer.Start();
		m_rollingXInProgress = true;
		int deferredSeams = 0;
		const bool shifted = rollAxis(vertical, batch, true, *camera, measureTerrain ? &terrainView : NULL, &deferredSeams);
		m_rollingXInProgress = false;
		if (!shifted) return;
		queueUnpagedRollingGraphics(*this, vertical, batch);
		m_rollingColumns -= batch;
		// Visit neighbouring rows together so one native terrain block can
		// serve several queued height updates in the same frame.
		if (vertical && !m_rollingColumns && m_rollingSeamCount > 1 && DynamicViewportOptions::fastTerrainRedraw())
		{
			std::sort(m_rollingSeamSlots.begin(), m_rollingSeamSlots.begin() + m_rollingSeamCount,
				[this](short a, short b) {
					const int ax = a % m_iXSize, bx = b % m_iXSize;
					return ax == bx ? a < b : ax < bx;
				});
		}
		const DWORD finished = GetTickCount();
		const int rebuilt = (abs(batch) + 2 + (usesRollingNeutralTerrain() ? abs(batch) : 0))
			* (vertical ? m_iXSize : m_iYSize) - deferredSeams;
		const int next = vertical ? m_iYOffset : m_iXOffset;
		m_rollingRebuilds += rebuilt;
		logRollingBatch(m_rollingShiftId, m_rollingColumns ? "batch" : "ready", previous, next, *camera,
			abs(m_rollingColumns), rebuilt, timer.ElapsedMilliseconds(), finished - m_rollingStart, vertical);
		if (!m_rollingColumns)
		{
			logRollingShift(vertical ? "rolling-y" : "rolling", m_rollingStartX, next, *camera, numPlots() - (vertical ? abs(next - m_rollingStartX) * m_iXSize : RollingViewport::HorizontalStep * m_iYSize),
				m_rollingRebuilds, finished - m_rollingStart);
		}
		if (measureTerrain && usesRollingNeutralTerrain()) refreshRollingTerrain(*camera, terrainView, true);
		return;
	}
	if (delta == 0) return;

	m_rollingXInProgress = true;
	if (mode == ROLLING_SYNCHRONOUS)
	{
		const DWORD start = GetTickCount();
		const int previous = m_iXOffset;
		if (rollAxis(false, delta, false, *camera))
		{
			const int rebuilt = (abs(delta) + 2) * m_iYSize;
			logRollingShift("synchronous", previous, m_iXOffset, *camera, numPlots() - rebuilt, rebuilt, GetTickCount() - start);
		}
	}
	else
	{
		const DWORD start = GetTickCount();
		const int previous = m_iXOffset;
		beforeSwitch();
		setMapOffset(RollingViewport::wrap(previous + delta, m_pMap->getGridWidth()), m_iYOffset);
		afterSwitch();
		ui->lookAt(camera->getPoint(), CAMERALOOKAT_IMMEDIATE);
		logRollingShift("control", previous, m_iXOffset, *camera, 0, numPlots(), GetTickCount() - start);
	}
	m_rollingXInProgress = false;
}

void CvViewport::queueRollingSeam(int index)
{
	const auto end = m_rollingSeamSlots.begin() + m_rollingSeamCount;
	if (std::find(m_rollingSeamSlots.begin(), end, index) == end)
	{
		FAssert(m_rollingSeamCount < static_cast<int>(m_rollingSeamSlots.size()));
		m_rollingSeamSlots[m_rollingSeamCount++] = static_cast<short>(index);
	}
}

void CvViewport::cancelRollingSeam(int index)
{
	const auto end = m_rollingSeamSlots.begin() + m_rollingSeamCount;
	m_rollingSeamCount = static_cast<int>(std::remove(m_rollingSeamSlots.begin(), end, index) - m_rollingSeamSlots.begin());
}

void CvViewport::finishRollingSeam(const CvPlotPaging::TerrainView& terrainView)
{
	if (!m_rollingSeamCount || m_rollingXInProgress) return;

	win32::Stopwatch timer;
	timer.Start();
	CvDLLEngineIFaceBase* const engine = gDLL->getEngineIFace();
	auto rebuild = [&](int index)
	{
		RollingTerrainMaterials::rebuild(engine, *this, index % m_iXSize, index / m_iXSize, true,
			!(m_rollingPlotWork[index] & ROLLING_TERRAIN) && !m_rollingUnrevealedTerrain[index]);
	};
	m_rollingXInProgress = true;
	for (int i = 0; i < m_rollingSeamCount; ++i)
	{
		const int index = m_rollingSeamSlots[i];
		const CvPlot& resident = *plotByIndex(index);
		// An incomplete projection treats all slots as visible. A fast camera move
		// can also bring a previously offscreen slot into view before its turn.
		if (terrainView.priority(*m_pMap, resident.getX(), resident.getY()) == CvPlotPaging::TERRAIN_SCREEN)
		{
			rebuild(index);
			m_rollingSeamSlots[i] = -1;
		}
	}
	// Keep distant seams pending across axis changes. Recycling a slot
	// cancels its task before the next occupant is installed.
	const bool fast = DynamicViewportOptions::fastTerrainRedraw();
	const int limit = fast ? 24 : 12;
	int offscreenRebuilt = 0;
	for (int pass = CvPlotPaging::TERRAIN_AHEAD; pass >= CvPlotPaging::TERRAIN_BACKGROUND; --pass)
	{
		if (fast && terrainView.valid && pass == CvPlotPaging::TERRAIN_BACKGROUND) break;
		for (int i = 0; i < m_rollingSeamCount && offscreenRebuilt < limit && timer.ElapsedMilliseconds() < 8.0; ++i)
		{
			const int index = m_rollingSeamSlots[i];
			if (index < 0) continue;
			// finishRollingTerrain consumes the queued height and texture
			// together under the same look-ahead budget on either axis.
			if (fast && (m_rollingPlotWork[index] & ROLLING_TERRAIN)) continue;
			const CvPlot& resident = *plotByIndex(index);
			if (terrainView.priority(*m_pMap, resident.getX(), resident.getY()) != pass) continue;
			rebuild(index);
			m_rollingSeamSlots[i] = -1;
			++offscreenRebuilt;
		}
	}
	int remaining = 0;
	for (int i = 0; i < m_rollingSeamCount; ++i)
		if (m_rollingSeamSlots[i] >= 0) m_rollingSeamSlots[remaining++] = m_rollingSeamSlots[i];
	m_rollingSeamCount = remaining;
	m_rollingXInProgress = false;
}

bool CvViewport::rollAxis(bool vertical, int delta, bool deferModels, const CvPlot& camera,
	const CvPlotPaging::TerrainView* terrainView, int* deferredSeams, const XYCoords* jump)
{
	FAssert(!jump || (!vertical && delta == m_iXSize));
	if (deferredSeams) *deferredSeams = 0;
	int& origin = vertical ? m_iYOffset : m_iXOffset;
	RollingViewport& ring = vertical ? m_rollingY : m_rollingX;
	const int previous = origin;
	const int axisSize = vertical ? m_iYSize : m_iXSize;
	const int crossSize = vertical ? m_iXSize : m_iYSize;
	const int worldSize = vertical ? m_pMap->getGridHeight() : m_pMap->getGridWidth();
	const bool wraps = vertical ? m_pMap->isWrapY() : m_pMap->isWrapX();
	const int width = abs(delta);
	const int first = delta > 0 ? 0 : axisSize - width;
	const int end = first + width;
	CvDLLEngineIFaceBase* const engine = gDLL->getEngineIFace();
	CvDLLInterfaceIFaceBase* const ui = gDLL->getInterfaceIFace();

	// A jump crosses both rings in one pass. Mark shared physical slots
	// before either origin moves, including the edges needing new blends.
	enum { KEEP = 1, SEAM = 2 };
	std::vector<unsigned char> retained(jump ? numPlots() : 0, 0);
	int changed = width * crossSize;

	// The renderer can enumerate the whole viewport while rebuilding a slot.
	// Prepare incoming city handles while the outgoing viewport is still valid.
	const int incomingStart = previous + (jump ? jump->iX : (delta > 0 ? axisSize : -width));
	int incomingCities = 0;
	std::vector<CvCity*> newCityEntities(width * crossSize, static_cast<CvCity*>(NULL));
	int newCityEntityCount = 0;
	for (int column = 0; column < width; ++column)
	{
		const int axis = wraps ? RollingViewport::wrap(incomingStart + column, worldSize) : incomingStart + column;
		for (int cross = 0; cross < crossSize; ++cross)
		{
			if (jump)
			{
				const int oldX = column + jump->iX, oldY = cross + jump->iY;
				if (oldX >= 0 && oldX < m_iXSize && oldY >= 0 && oldY < m_iYSize)
				{
					const bool seam = (jump->iX && (column == 0 || column == m_iXSize - 1 || oldX == 0 || oldX == m_iXSize - 1))
						|| (jump->iY && (cross == 0 || cross == m_iYSize - 1 || oldY == 0 || oldY == m_iYSize - 1));
					retained[plotNum(m_rollingX.slot(oldX), m_rollingY.slot(oldY))] = seam ? SEAM : KEEP;
					--changed;
					continue;
				}
			}
			const int x = vertical ? getMapXFromViewportX(cross) : axis;
			const int y = jump ? m_iYOffset + jump->iY + cross : (vertical ? axis : getMapYFromViewportY(cross));
			if (CvCity* city = m_pMap->plot(x, y)->getPlotCity())
			{
				++incomingCities;
				if (!city->getEntity())
				{
					if (!city->ensureGraphicsEntity())
					{
						for (int i = 0; i < newCityEntityCount; ++i) newCityEntities[i]->destroyEntity();
						return false;
					}
					newCityEntities[newCityEntityCount++] = city;
				}
			}
		}
	}

	const CvUnit* const selectedUnit = ui->getHeadSelectedUnit();
	const CvCity* const selectedCity = ui->getHeadSelectedCity();
	const TeamTypes team = GC.getGame().getActiveTeam();
	const bool deferBlackArt = deferModels && team != NO_TEAM && deferRollingBlackArt()
		&& !GC.getGame().isModderGameOption(MODDERGAMEOPTION_FOGWAR_DECAY);
	const int selected = selectedUnit ? (vertical ? selectedUnit->getY() : selectedUnit->getX())
		: (selectedCity ? (vertical ? selectedCity->getY() : selectedCity->getX()) : -1);
	const int selectedDistance = selected < 0 ? -1 : (wraps ? RollingViewport::wrap(selected - previous, worldSize) : selected - previous);
	// Keep automatic selection suspended while the player scrolls. Publishing
	// this before native UI callbacks also protects a departing selection.
	m_minimapBrowsingSinceTick = GetTickCount();
	if (selectedDistance >= first && selectedDistance < end)
	{
		captureBrowsingSelection();
		m_minimapBrowsing = true;
		ui->clearSelectionList();
		ui->clearSelectedCities();
	}

	char tracePath[MAX_PATH] = { 0 };
	const DWORD traceLength = GetEnvironmentVariableA("C2C_ROLLING_VIEWPORT_RESIDENCY_TRACE", tracePath, sizeof(tracePath));
	const bool trace = traceLength > 0 && traceLength < sizeof(tracePath);
	StripResidency residency;
	int departingSamples = 0;
	if (trace)
	{
		sampleStripOnScreen(*engine, vertical, previous, first, width, worldSize, wraps, departingSamples, residency.departing, retained, m_iXSize);
	}
	const size_t privateBefore = trace ? rollingPrivateBytes() : 0;
	FILE* const blackArtTrace = deferBlackArt ? openRollingBlackPlotArtTrace() : NULL;
	std::vector<unsigned char> cleanBlackSlots(numPlots(), 0);
	std::vector<unsigned char> outsideScreen(numPlots(), 0);
	std::vector<unsigned char> outgoingTreeSlots(numPlots(), 0);
	int newlyDeferred = 0;
	int newlyBlack = 0;
	int treeCleanup = 0;
	const bool neutralTerrain = terrainView && usesRollingNeutralTerrain();
	const bool skipUnrevealed = terrainView && skipRollingUnrevealedTerrain() && team != NO_TEAM;
	const bool cleanTrees = terrainView && usesRollingTerrainTreeCleanup() && team != NO_TEAM;
	const bool splitSeam = terrainView && terrainView->valid && splitRollingSeamGeometry();
	const bool fast = DynamicViewportOptions::fastTerrainRedraw();
	const bool queueHeights = fast && splitSeam && !neutralTerrain;
	// Without paging, finishing a surface also activates all its models.
	// Keep the near strip on the existing unpaged model budget.
	const bool deferAhead = queueHeights && GC.isGraphicalPaging();
	std::vector<CvCity*> departingCities(width * crossSize, static_cast<CvCity*>(NULL));
	int departingCityCount = 0;

	for (int cross = 0; cross < crossSize; ++cross)
	{
		for (int column = first; column < end; ++column)
		{
			const int slot = ring.slot(column);
			const int x = vertical ? cross : slot;
			const int y = vertical ? slot : cross;
			const int index = plotNum(x, y);
			if (jump && retained[index]) continue;
			CvPlot& departing = *plot(x, y);
			cancelRollingSeam(index);
			if (cleanTrees) outgoingTreeSlots[index] = exportsTreeTileArt(departing);
			if (terrainView)
			{
				outsideScreen[index] = jump || terrainView->priority(*m_pMap, departing.getX(), departing.getY()) != CvPlotPaging::TERRAIN_SCREEN;
			}
			if (deferBlackArt)
			{
				// A recycled slot must not retain native art from its old occupant.
				cleanBlackSlots[index] = !departing.isRevealed(team, true) && departing.getFeatureType() == NO_FEATURE
					&& !departing.isRiverMask() && !departing.isAdjacentRevealed(team, true);
			}
			if (blackArtTrace && (m_rollingPlotWork[index] & ROLLING_BLACK_ART))
			{
				logRollingBlackPlotArt(blackArtTrace, "discard", departing, x, y, departing.isRevealed(team, true));
			}
			if (m_rollingPlotWork[index] & ROLLING_TERRAIN) --m_rollingTerrainPending;
			if (m_rollingPlotWork[index] & (ECvPlotGraphics::UNIT | ECvPlotGraphics::CITY))
			{
				const auto candidate = std::find(m_rollingModelCandidates.begin(), m_rollingModelCandidates.end(), &departing);
				if (candidate != m_rollingModelCandidates.end()) m_rollingModelCandidates.erase(candidate);
			}
			m_rollingPlotWork[index] = 0;
			m_rollingUnrevealedTerrain[index] = false;
			m_rollingWorldVoid[index] = false;
			const bool wasPaged = trace && departing.isGraphicPagingEnabled();
			departing.destroyGraphics(false);
			if (wasPaged)
			{
				++residency.paged;
				if (!departing.isGraphicPagingEnabled()) ++residency.released;
			}
			departing.setRequireGraphicsVisible(ECvPlotGraphics::ALL, false, false);
			if (CvCity* city = departing.getPlotCity())
			{
				if (city->getEntity())
				{
					city->setVisible(false);
					city->removeEntity();
					departingCities[departingCityCount++] = city;
				}
			}
			foreach_(CvUnit* unit, departing.units())
			{
				if (retireRollingUnit(*unit))
				{
					++residency.units;
				}
			}
			engine->BlackenVisibility(departing.getFOWIndex());
		}
	}
	// Keep the overlapping plots in the same engine slots, including the camera target.
	const int firstSlot = ring.slot(first);
	const auto advance = [this](bool shiftY, int amount)
	{
		if (!amount) return;
		int& offset = shiftY ? m_iYOffset : m_iXOffset;
		offset += amount;
		if (shiftY ? m_pMap->isWrapY() : m_pMap->isWrapX())
			offset = RollingViewport::wrap(offset, shiftY ? m_pMap->getGridHeight() : m_pMap->getGridWidth());
		(shiftY ? m_rollingY : m_rollingX).shift(amount);
	};
	if (jump)
	{
		advance(false, jump->iX);
		advance(true, jump->iY);
	}
	else advance(vertical, delta);
	invalidatePathPreview();

	for (int i = 0; i < departingCityCount; ++i)
	{
		departingCities[i]->destroyEntity();
	}
	const size_t privateAfterRelease = trace ? rollingPrivateBytes() : 0;

	// For a jump the blending edges are already marked in the slot mask.
	const int margin = jump ? 0 : 1;
	for (int column = -margin; column < width + margin; ++column)
	{
		// After the near seam, build the newly admitted columns in camera travel order.
		const int relative = delta > 0 ? column : width - 1 - column;
		const int slot = RollingViewport::wrap(firstSlot + relative, axisSize);
		for (int cross = 0; cross < crossSize; ++cross)
		{
			const int x = vertical ? cross : slot;
			const int y = vertical ? slot : cross;
			const int index = plotNum(x, y);
			if (jump && retained[index] == KEEP) continue;
			CvPlot& incoming = *plot(x, y);
			const bool newOccupant = jump ? !retained[index] : relative >= 0 && relative < width;
			FAssert(!newOccupant || !incoming.getPlotCity() || incoming.getPlotCity()->getEntity());
			if (splitSeam && (jump ? !newOccupant : (column == width || (fast && column == -1)))
				&& terrainView->priority(*m_pMap, incoming.getX(), incoming.getY()) == CvPlotPaging::TERRAIN_BACKGROUND)
			{
				// Both seams retain their world plots and native slots.
				queueRollingSeam(index);
				if (deferredSeams) ++*deferredSeams;
				continue;
			}
			cancelRollingSeam(index);
			const bool deepBlack = newOccupant && skipUnrevealed && !incoming.isRevealed(team, true)
				&& !incoming.isAdjacentRevealed(team, true);
			const CvPlotPaging::TerrainPriority priority = newOccupant && terrainView && !deepBlack && outsideScreen[index]
				? terrainView->priority(*m_pMap, incoming.getX(), incoming.getY()) : CvPlotPaging::TERRAIN_SCREEN;
			const bool deferTerrain = (newOccupant && !deepBlack && neutralTerrain)
				|| priority == CvPlotPaging::TERRAIN_BACKGROUND || (deferAhead && priority == CvPlotPaging::TERRAIN_AHEAD);
			if (deepBlack)
			{
				m_rollingUnrevealedTerrain[index] = true;
				++newlyBlack;
			}
			if (deferTerrain)
			{
				if (neutralTerrain) engine->RebuildPlot(x, y, true, false);
				m_rollingPlotWork[index] = ROLLING_TERRAIN;
				++m_rollingTerrainPending;
				++newlyDeferred;
			}
			// Defer only offscreen terrain. Tree cleanup and ownership of
			// the native model slots change as soon as the strip moves.
			if (queueHeights && deferTerrain)
			{
				queueRollingSeam(index);
				if (deferredSeams) ++*deferredSeams;
			}
			else if (neutralTerrain && deferTerrain) engine->RebuildPlot(x, y, false, true);
			else RollingTerrainMaterials::rebuild(engine, *this, x, y, true, (m_rollingPlotWork[index] & ROLLING_TERRAIN) == 0
				&& !m_rollingUnrevealedTerrain[index]);
			if (newOccupant)
			{
				// Native tree art belongs to this local slot. Invalidate it after remapping, before fog can show the new plot.
				if (cleanTrees && outgoingTreeSlots[index] && (deferTerrain || deepBlack))
				{
					engine->RebuildTileArt(x, y);
					++treeCleanup;
				}
				if (!deferTerrain && !deepBlack && deferBlackArt && cleanBlackSlots[index] && !incoming.isRevealed(team, true)
					&& !incoming.isAdjacentRevealed(team, true))
				{
					m_rollingPlotWork[index] = ROLLING_BLACK_ART;
					if (blackArtTrace) logRollingBlackPlotArt(blackArtTrace, "defer", incoming, x, y, false);
					++residency.deferredBlackArt;
				}
				else if (!deferTerrain && !deepBlack)
				{
					engine->RebuildRiverPlotTile(x, y, true, false);
					engine->RebuildTileArt(x, y);
					// Consume this marker on the first feature request. Remapping
					// clears it together with the pending unit and city requests.
					m_rollingPlotWork[index] |= ECvPlotGraphics::FEATURE;
				}
				// Update the new occupants of these render slots without changing gameplay fog or RNG.
				if (!deferTerrain && incoming.isRevealed(team, false))
				{
					if (incoming.isActiveVisible(false) || ui->isBareMapMode())
					{
						engine->LightenVisibility(incoming.getFOWIndex());
					}
					else
					{
						engine->DarkenVisibility(incoming.getFOWIndex());
					}
				}
				incoming.updateMinimapColor();
				if (deferModels)
				{
					CvCity* const city = incoming.getPlotCity();
					const bool hasUnits = incoming.getNumUnits() != 0;
					m_rollingPlotWork[index] |= (city ? ECvPlotGraphics::CITY : 0)
						| (hasUnits ? ECvPlotGraphics::UNIT : 0);
					if (!deepBlack && team != NO_TEAM && incoming.isRevealed(team, true)
						&& ((city && city->isRevealed(team, false)) || (hasUnits && incoming.isActiveVisible(false))))
					{
						m_rollingModelCandidates.push_back(&incoming);
					}
				}
				else
				{
					if (CvCity* city = incoming.getPlotCity()) city->setupGraphical();
					foreach_(CvUnit* unit, incoming.units())
					{
						unit->setupGraphical();
					}
				}
			}
		}
	}
	if (blackArtTrace) fclose(blackArtTrace);
	if (terrainView)
	{
		logTerrainFootprint("admit", camera, m_iXOffset, m_iYOffset, terrainView->screenSamples,
			newlyDeferred, m_rollingTerrainPending, 0, 0, 0, 0.0, neutralTerrain ? newlyDeferred : 0, 0, 0, newlyBlack,
			0, treeCleanup);
	}
	engine->MarkBridgesDirty();
	engine->SetDirty(MinimapTexture_DIRTY_BIT, true);
	m_globeTexturePending = true;
	// One native culture pass per strip. Synchronous shifts finish here too.
	m_rollingBordersPending = !jump && deferModels && delta != m_rollingColumns;
	if (!m_rollingBordersPending) engine->SetDirty(CultureBorders_DIRTY_BIT, true);
	ui->setDirty(ColoredPlots_DIRTY_BIT, true);
	ui->setDirty(HighlightPlot_DIRTY_BIT, true);
	ui->setDirty(BlockadedPlots_DIRTY_BIT, true);
	if (trace)
	{
		const size_t privateAfterTerrain = rollingPrivateBytes();
		const int incomingFirst = delta > 0 ? axisSize - width : 0;
		sampleStripOnScreen(*engine, vertical, origin, incomingFirst, width, worldSize, wraps, residency.samples, residency.incoming, retained, m_iXSize);
		if (FILE* file = fopen(tracePath, "at"))
		{
			fseek(file, 0, SEEK_END);
			if (ftell(file) == 0)
			{
				fputs("axis\told_origin\tnew_origin\tcamera_x\tcamera_y\tincoming_plots\tdeparting_plots\tvalid_screen_samples\tincoming_screen_samples\tdeparting_screen_samples\tdeparting_paged_plots\tpaged_plots_released\tdeparting_city_models\tdeparting_unit_models\torigin_x\torigin_y\tutc_seconds\tprivate_before\tprivate_after_release\tprivate_after_terrain\tdeferred_black_plot_art\tincoming_cities\tprepared_city_entities\n", file);
			}
			FILETIME timestamp;
			GetSystemTimeAsFileTime(&timestamp);
			ULARGE_INTEGER ticks;
			ticks.LowPart = timestamp.dwLowDateTime;
			ticks.HighPart = timestamp.dwHighDateTime;
			const double utc = (ticks.QuadPart - 116444736000000000ULL) / 10000000.0;
			fprintf(file, "%c\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%.3f\t%Iu\t%Iu\t%Iu\t%d\t%d\t%d\n", jump ? 'J' : (vertical ? 'Y' : 'X'), previous, origin,
				camera.getX(), camera.getY(), changed, changed, std::min(departingSamples, residency.samples),
				residency.incoming, residency.departing, residency.paged, residency.released, departingCityCount, residency.units,
				m_iXOffset, m_iYOffset, utc, privateBefore, privateAfterRelease, privateAfterTerrain, residency.deferredBlackArt,
				incomingCities, newCityEntityCount);
			fclose(file);
		}
	}
	// Re-enumerate indicators after slots change world ownership.
	ui->setDirty(GlobeLayer_DIRTY_BIT, true);
	return true;
}

void CvViewport::getMapOffset(int& iX, int& iY) const
{
	iX = m_iXOffset;
	iY = m_iYOffset;
}

void CvViewport::setOffsetToShow(int iX, int iY)	//	Make this the centre or near as appropiate
{
	if (usesCameraSectors())
	{
		setMapOffset(cameraSectorOrigin(iX, m_iXSize, m_pMap->getGridWidth(), m_pMap->isWrapX()),
			cameraSectorOrigin(iY, m_iYSize, m_pMap->getGridHeight(), m_pMap->isWrapY()));
		return;
	}

	int iNewX = iX - m_iXSize/2;
	int iNewY = iY - m_iYSize/2;

	if ( !m_pMap->isWrapX() )
	{
		iNewX = range(iNewX, 0, m_pMap->getGridWidth() - m_iXSize);
	}

	if ( !m_pMap->isWrapY() )
	{
		iNewY = range(iNewY, 0, m_pMap->getGridHeight() - m_iYSize);
	}

	setMapOffset(iNewX, iNewY);
}

void CvViewport::resizeForMap()
{
	// Empty maps are constructed before the XML defines are cached. Do not
	// latch disabled callbacks for the lifetime of the process.
	if (m_pMap->getGridWidth() > 0 && GC.isENABLE_NATIVE_EXE_PATCHES())
	{
		static const bool returnInstalled = tryInstallViewportIndicatorReturn();
		(void)returnInstalled;
		static const bool pathInstalled = tryInstallOffscreenInterfacePath();
		(void)pathInstalled;
	}
	if (m_pMap->getGridWidth() > 0 && !GC.bugInitCalled())
	{
		//	Force-load the main interface BUG module so we can get at the viewport BUG settings
		Cy::call("CvAppInterface", "initBUG");
	}

	configureStartupOptions();
	const int previousWidth = m_iXSize, previousHeight = m_iYSize;
	m_iXSize = GC.getENABLE_VIEWPORTS() ? GC.getVIEWPORT_SIZE_X() : m_pMap->getGridWidth();
	m_iYSize = GC.getENABLE_VIEWPORTS() ? GC.getVIEWPORT_SIZE_Y() : m_pMap->getGridHeight();

	//	For now we don't allow maps smaller than the viewport size
	if (m_iXSize > m_pMap->getGridWidth())
	{
		m_iXSize = m_pMap->getGridWidth();
	}

	if (m_iYSize > m_pMap->getGridHeight())
	{
		m_iYSize = m_pMap->getGridHeight();
	}
    if (m_iXSize != previousWidth || m_iYSize != previousHeight)
    {
        m_rollingX.resize(m_iXSize);
        m_rollingY.resize(m_iYSize);
        clearRollingWork();
    }

}

void CvViewport::bringIntoView(int iX, int iY, const CvUnit* pSelectionUnit, bool bForceCenter, bool bDisplayCityScreen, bool bSelectCity, bool bAddSelectedCity)
{
	CvPlot* destination = m_pMap->plot(iX, iY);
	if (!destination)
	{
		return;
	}
	m_autoplayCameraPlayer = NO_PLAYER;
	m_sectorSwitch = false;
	m_sectorPreload = false;
	m_minimapNavigation = false;
	stopMinimapBrowsing();
	m_minimapSelectedCity.reset();
	m_pLookatPlot = destination;
	//OutputDebugString(CvString::format("bringIntoView: x=%d, y=%d\n", iX, iY).c_str());

	if (pSelectionUnit != NULL && !pSelectionUnit->isDead())
	{
		m_preservedHeadSelectedUnitId = pSelectionUnit->getIDInfo();
	}

	m_bDisplayCityScreen = bDisplayCityScreen;
	m_bSelectCity = bSelectCity;
	m_bAddSelectedCity = bAddSelectedCity;
	if ( m_transformType != VIEWPORT_TRANSFORM_TYPE_WINDOW || !isInViewport(iX, iY, GC.getVIEWPORT_FOCUS_BORDER()) || bForceCenter)
	{
		gDLL->getInterfaceIFace()->clearSelectionList();
		gDLL->getInterfaceIFace()->clearSelectedCities();
		m_inhibitSelection = true;

		setActionState(VIEWPORT_ACTION_STATE_BRING_INTO_VIEW);
	}
	else
	{
		setActionState(VIEWPORT_ACTION_STATE_SET_LOOKAT);
	}
}

void CvViewport::bringIntoViewForEvent(int x, int y, const CvUnit* selectionUnit, bool forceCenter)
{
	const CvGame& game = GC.getGame();
	const PlayerTypes player = game.getActivePlayer();
	if (player != NO_PLAYER && game.isFinalInitialized() && !game.isGameMultiPlayer()
		&& (SceneRedraw::state.active || GC.minimizeAITurnSlices()) && GC.viewportsEnabled() && GC.IsGraphicsInitialized()
		&& m_mode == VIEWPORT_MODE_INITIALIZED && m_transformType == VIEWPORT_TRANSFORM_TYPE_WINDOW
		&& (game.getAIAutoPlay(player) > 0 || gDLL->GetAutorun()) && m_pMap->isPlot(x, y))
	{
		m_autoplayCameraPlayer = player;
		m_autoplayCameraX = x;
		m_autoplayCameraY = y;
		m_autoplayCameraUnit = selectionUnit ? selectionUnit->getIDInfo() : IDInfo();
		m_autoplayCameraForceCenter = forceCenter;
		logAutoplayCamera("queued", x, y);
		return;
	}
	bringIntoView(x, y, selectionUnit, forceCenter);
}

bool CvViewport::restoreAutoplayCamera()
{
	if (m_autoplayCameraPlayer == NO_PLAYER) return false;
	const CvGame& game = GC.getGame();
	const PlayerTypes player = game.getActivePlayer();
	if (player != m_autoplayCameraPlayer || !GET_PLAYER(player).isAlive())
	{
		m_autoplayCameraPlayer = NO_PLAYER;
		return false;
	}
	const CvPlayer& active = GET_PLAYER(player);
	if (game.getAIAutoPlay(player) > 0 || gDLL->GetAutorun() || !active.isHumanPlayer()
		|| !active.isTurnActive() || active.isEndTurn() || gDLL->GetWorldBuilderMode()
		|| gDLL->getEngineIFace()->isGlobeviewUp() || gDLL->getInterfaceIFace()->isCityScreenUp())
	{
		return false;
	}
	const CvUnit* selectionUnit = ::getUnit(m_autoplayCameraUnit);
	logAutoplayCamera("restored", m_autoplayCameraX, m_autoplayCameraY);
	bringIntoView(m_autoplayCameraX, m_autoplayCameraY, selectionUnit, m_autoplayCameraForceCenter);
	return true;
}

bool CvViewport::canQueueUnitCycle() const
{
	if (!GC.viewportsEnabled() || m_mode != VIEWPORT_MODE_INITIALIZED
		|| m_transformType != VIEWPORT_TRANSFORM_TYPE_WINDOW || m_bSelectCity || m_bDisplayCityScreen
		|| WorldTurn::pending())
		return false;

	return m_state == VIEWPORT_ACTION_STATE_BRING_INTO_VIEW || m_state == VIEWPORT_ACTION_STATE_BRING_INTO_VIEW_COMPLETE
		|| m_state == VIEWPORT_ACTION_STATE_SET_SELECTION || m_state == VIEWPORT_ACTION_STATE_SET_LOOKAT
		|| (m_state == VIEWPORT_ACTION_STATE_NONE && (m_rollingXInProgress || m_pendingUnitCycle));
}

void CvViewport::queueUnitCycle()
{
	// A held key requests just one next group. Never retain a unit pointer
	// across a scene change, or run selection callbacks while slots move.
	m_pendingMinimapX = m_pendingMinimapY = -1;
	m_pendingUnitCycle = true;
}

// The widget can outlive its unit. Match its address against the current
// map's live units before reading anything from a non-selection indicator.
static bool isVisibleIndicatorThreat(const CvUnit* indicated)
{
	const TeamTypes team = GC.getGame().getActiveTeam();
	if (team == NO_TEAM) return false;
	for (int i = 0; i < MAX_PLAYERS; ++i)
	{
		const CvPlayer& player = GET_PLAYER(static_cast<PlayerTypes>(i));
		if (!player.isAlive() || player.getTeam() == team) continue;
		for (const CvUnit* unit : player.units())
		{
			if (unit != indicated) continue;
			return !unit->isDead() && unit->plot() && unit->plot()->isActiveVisible(false)
				&& !unit->isInvisible(team, false) && (unit->shouldShowEnemyGlow(team) || unit->isEnemy(team));
		}
	}
	return false;
}

bool CvViewport::queueUnitIndicator(const CvUnit* unit)
{
	if (!unit || !GC.IsGraphicsInitialized() || !GC.viewportsEnabled()
		|| !GC.getGame().isFinalInitialized() || m_mode != VIEWPORT_MODE_INITIALIZED
		|| m_transformType != VIEWPORT_TRANSFORM_TYPE_WINDOW || gDLL->GetWorldBuilderMode()
		|| gDLL->getEngineIFace()->isGlobeviewUp() || gDLL->getInterfaceIFace()->isCityScreenUp()) return false;

	// Browsing can temporarily remove the selected unit from the native UI.
	// A threat moves the camera only and must never replace that selection.
	if (unit != gDLL->getInterfaceIFace()->getHeadSelectedUnit()
		&& (!usesRollingX() || (unit != getBrowsingHead() && !isVisibleIndicatorThreat(unit)))) return false;
	if (unit->isDead() || !unit->plot() || m_pMap->plot(unit->getX(), unit->getY()) != unit->plot()) return false;

	// Capture world coordinates at the click. Native m_Target is a cached local
	// scene point and can belong to a render slot now occupied by another plot.
	// The existing navigation queue performs the rebase after the click returns.
	m_pendingUnitCycle = false;
	m_pendingMinimapX = unit->getX();
	m_pendingMinimapY = unit->getY();
	char path[MAX_PATH];
	const DWORD length = GetEnvironmentVariableA("C2C_UNIT_RETURN_TRACE",path,sizeof(path));
	if (length && length<sizeof(path))
		if (FILE* file=fopen(path,"at")) {fprintf(file,"queued\t%d\t%d\t%d\t%d\t%d\n",unit->getID(),m_pendingMinimapX,m_pendingMinimapY,m_iXOffset,m_iYOffset);fclose(file);}
	return true;
}

// The translated camera keeps zoom and pitch. Pad the previous footprint
// by a tile for changes in elevation. Missing samples force synchronous work.
CvPlotPaging::TerrainView CvViewport::estimateJumpView(const CvPlot& destination) const
{
	CvPlotPaging::TerrainView view;
	if (rollingTerrainFootprint() && !usesRollingNeutralTerrain())
	{
		if (const CvPlot* camera = gDLL->getInterfaceIFace()->getLookAtPlot())
		{
			view = CvPlotPaging::measureTerrainView(*m_pMap, *this, *camera, 0, 0, 0);
			view.x = destination.getX();
			view.y = destination.getY();
			--view.screen.left;
			++view.screen.right;
			--view.screen.bottom;
			++view.screen.top;
		}
	}
	return view;
}

bool CvViewport::isRollingJumpTarget() const
{
	if (m_minimapNavigation) return true;
	if (!m_pLookatPlot || m_bDisplayCityScreen || m_bSelectCity || m_bAddSelectedCity) return false;

	// Only follow the active player's unit to its own plot. Other events can
	// preserve a selection while centering on an unrelated destination.
	const CvUnit* const unit = ::getUnit(m_preservedHeadSelectedUnitId);
	return unit && !unit->isDead() && unit->getOwner() == GC.getGame().getActivePlayer()
		&& unit->plot() == m_pLookatPlot;
}

bool CvViewport::tryRollJump()
{
	if (rollingViewportMode() != ROLLING_X || !usesRollingX() || !m_pLookatPlot
		|| m_rollingXInProgress || m_rollingColumns || WorldTurn::pending() || SceneRedraw::state.active
		|| gDLL->GetWorldBuilderMode() || m_pMap->isWrapY() || GC.getGame().getActiveTeam() == NO_TEAM
		|| GC.getGame().isModderGameOption(MODDERGAMEOPTION_FOGWAR_DECAY))
		return false;

	const int width = m_pMap->getGridWidth(), height = m_pMap->getGridHeight();
	const int left = m_pLookatPlot->getX() - m_iXSize / 2;
	const int bottom = m_pLookatPlot->getY() - m_iYSize / 2;
	const int targetX = m_pMap->isWrapX() ? RollingViewport::wrap(left, width) : range(left, 0, width - m_iXSize);
	const int dx = GraphicsPagingWindow::signedOffset(m_iXOffset, targetX, width, m_pMap->isWrapX());
	const int dy = range(bottom, 0, height - m_iYSize) - m_iYOffset;
	// Disjoint windows recycle every slot. Only overlapping rows can
	// intersect twice on a narrow wrapped map and need a full switch.
	if ((!dx && !dy) || (dy && !usesRollingY())
		|| (abs(dy) < m_iYSize && m_pMap->isWrapX() && abs(dx) > width - m_iXSize))
		return false;

	const CvPlotPaging::TerrainView screen = estimateJumpView(*m_pLookatPlot);
	const XYCoords shift(dx, dy);
	m_rollingXInProgress = true;
	const bool shifted = rollAxis(false, m_iXSize, true, *m_pLookatPlot, &screen, NULL, &shift);
	m_rollingXInProgress = false;
	if (!shifted) return false;

	// A previously deferred plot can now be at the center of the screen.
	finishRollingSeam(screen);
	refreshRollingTerrain(*m_pLookatPlot, screen, true);
	m_rollingTerrainCameraX = m_rollingTerrainCameraY = -1;
	m_rollingTerrainLeadX = m_rollingTerrainLeadY = 0;
	m_edgeCameraActive = false;
	const NiPoint3 target = m_pLookatPlot->getPoint();
	Cy::call("CvAppInterface", "centerViewportCamera", Cy::Args() << target.x << target.y << target.z);

	const bool paging = GC.isGraphicalPaging();
	for (int y = 0; y < m_iYSize; ++y)
	{
		for (int x = 0; x < m_iXSize; ++x)
		{
			if (!paging && x + dx >= 0 && x + dx < m_iXSize && y + dy >= 0 && y + dy < m_iYSize) continue;
			CvPlot* resident = plot(m_rollingX.slot(x), m_rollingY.slot(y));
			if (!paging || screen.priority(*m_pMap, resident->getX(), resident->getY()) == CvPlotPaging::TERRAIN_SCREEN)
				resident->setRequireGraphicsVisible(ECvPlotGraphics::ALL, true);
		}
	}
	return true;
}

bool CvViewport::navigateFromMinimap(int x, int y)
{
	if (!GC.IsGraphicsInitialized() || !GC.viewportsEnabled() || m_mode != VIEWPORT_MODE_INITIALIZED
		|| m_transformType != VIEWPORT_TRANSFORM_TYPE_WINDOW || !m_pMap->isPlot(x, y)
		|| gDLL->GetWorldBuilderMode() || gDLL->getEngineIFace()->isGlobeviewUp()
		|| gDLL->getInterfaceIFace()->isCityScreenUp())
	{
		return false;
	}
	m_autoplayCameraPlayer = NO_PLAYER;
	m_pendingUnitCycle = false;
	if (hasPendingAction())
	{
		m_pendingMinimapX = x;
		m_pendingMinimapY = y;
		return true;
	}
	m_pendingMinimapX = m_pendingMinimapY = -1;
	CvDLLInterfaceIFaceBase* ui = gDLL->getInterfaceIFace();
	const bool resident = isInViewport(x, y);
	const bool cameraFits = resident && (!usesRollingX()
		|| (RollingWorldEdge::cameraFits(m_rollingX.distance(getViewportXFromMapX(x)), m_iXSize,
			m_pMap->getGridWidth() > m_iXSize ? RollingWorldEdge::cameraGuard(m_iXSize, RollingViewport::HorizontalMargin, RollingViewport::HorizontalStep) : -1,
			RollingWorldEdge::side(m_pMap->isWrapX(), m_iXOffset, m_iXSize, m_pMap->getGridWidth()))
		&& (!usesRollingY() || RollingWorldEdge::cameraFits(m_rollingY.distance(getViewportYFromMapY(y)), m_iYSize,
			RollingWorldEdge::cameraGuard(m_iYSize, RollingViewport::VerticalMargin, RollingViewport::VerticalStep),
			RollingWorldEdge::side(m_pMap->isWrapY(), m_iYOffset, m_iYSize, m_pMap->getGridHeight())))));
	if (cameraFits)
	{
		// Reuse the scene only when its margins can contain the destination.
		// A jump into a trailing buffer edge must be centered on fresh residency.
		CvPlot& destination = *m_pMap->plot(x, y);
		// A minimap jump can cross terrain that a gradual camera move would have warmed.
		CvPlotPaging::TerrainView screen;
		if ((m_rollingSeamCount || m_rollingTerrainPending) && DynamicViewportOptions::fastTerrainRedraw())
			screen = estimateJumpView(destination);
		finishRollingSeam(screen);
		if (m_rollingTerrainPending) refreshRollingTerrain(destination, screen, true);
		const CvUnit* const selected = ui->getHeadSelectedUnit();
		m_minimapBrowsing = !ui->getHeadSelectedCity() && (!selected || !selected->plot() || !selected->plot()->isInViewport());
		if (m_minimapBrowsing) m_minimapBrowsingSinceTick = GetTickCount();
		ui->lookAt(destination.getPoint(), CAMERALOOKAT_NORMAL);
		return true;
	}
	browseToPlot(x, y);
	return true;
}

void CvViewport::clearBrowsingSelection()
{
	if (browsingSelection.viewport == this)
	{
		browsingSelection.viewport = NULL;
		browsingSelection.units.clear();
		browsingSelection.turn = -1;
		browsingSelection.resumeAirlift = false;
		browsingSelection.airlift = false;
	}
}

void CvViewport::captureBrowsingSelection()
{
	CvDLLInterfaceIFaceBase* const ui = gDLL->getInterfaceIFace();
	const CvUnit* const head = ui->getHeadSelectedUnit();
	if (!head)
	{
		// A second jump can start before the next selection update after cancel.
		if (browsingSelection.viewport == this)
		{
			if (ui->getInterfaceMode() != INTERFACEMODE_AIRLIFT) browsingSelection.airlift = false;
			browsingSelection.resumeAirlift = browsingSelection.airlift;
		}
		return;
	}
	const CvGame& game = GC.getGame();
	const PlayerTypes player = game.getActivePlayer();
	if (player == NO_PLAYER || head->getOwner() != player || head->isDead()
		|| !GET_PLAYER(player).isHumanPlayer() || !GET_PLAYER(player).isTurnActive()
		|| game.getAIAutoPlay(player) > 0 || !head->plot()
		|| m_pMap->plot(head->getX(), head->getY()) != head->plot())
	{
		clearBrowsingSelection();
		return;
	}
	browsingSelection.viewport = this;
	browsingSelection.airlift = ui->getInterfaceMode() == INTERFACEMODE_AIRLIFT;
	browsingSelection.resumeAirlift = browsingSelection.airlift;
	browsingSelection.turn = GC.getGame().getGameTurn();
	browsingSelection.units.clear();
	browsingSelection.units.push_back(head->getIDInfo());
	for (CLLNode<IDInfo>* node = ui->headSelectionListNode(); node; node = ui->nextSelectionListNode(node))
	{
		const CvUnit* unit = ::getUnit(node->m_data);
		if (unit && !unit->isDead() && unit->getOwner() == player
			&& std::find(browsingSelection.units.begin(), browsingSelection.units.end(), node->m_data) == browsingSelection.units.end())
		{
			browsingSelection.units.push_back(node->m_data);
		}
	}
}

CvUnit* CvViewport::getBrowsingHead() const
{
	if (browsingSelection.viewport != this || browsingSelection.units.empty()) return NULL;
	CvDLLInterfaceIFaceBase* const ui = gDLL->getInterfaceIFace();
	const CvGame& game = GC.getGame();
	const PlayerTypes player = game.getActivePlayer();
	CvUnit* const head = ::getUnit(browsingSelection.units.front());
	if (GC.getCurrentViewport() != this || player == NO_PLAYER || !head || head->isDead()
		|| head->getOwner() != player || !GET_PLAYER(player).isHumanPlayer()
		|| !GET_PLAYER(player).isTurnActive() || game.getAIAutoPlay(player) > 0
		|| browsingSelection.turn != GC.getGame().getGameTurn() || ui->getHeadSelectedUnit() || ui->getHeadSelectedCity())
	{
		return NULL;
	}
	return head;
}

CvUnit* CvViewport::getBrowsingAirliftUnit() const
{
	return browsingSelection.airlift && m_minimapBrowsing && !m_rollingXInProgress && !m_inhibitSelection
		&& m_state == VIEWPORT_ACTION_STATE_NONE ? getBrowsingHead() : NULL;
}

void CvViewport::sendBrowsingAirlift(const CvPlot* target, int flags, bool shift)
{
	CvUnit* const head = getBrowsingAirliftUnit();
	if (!head || !target || !head->canAirliftAt(head->plot(), target->getX(), target->getY())) return;

	// Match the normal UI mission path, including selections that span groups.
	const std::vector<IDInfo> units = browsingSelection.units;
	bool regroup = head->getGroup()->getNumUnits() != (int)units.size();
	for (const IDInfo& id : units)
	{
		const CvUnit* unit = ::getUnit(id);
		if (!unit || unit->isDead() || unit->plot() != head->plot()) return;
		if (unit->getGroup() != head->getGroup()) regroup = true;
	}
	clearBrowsingSelection();
	stopMinimapBrowsing();
	CvMessageControl& messages = CvMessageControl::getInstance();
	if (regroup)
	{
		for (const IDInfo& id : units)
		{
			messages.sendJoinGroup(id.iID, id == units.front() ? FFreeList::INVALID_INDEX : head->getID());
		}
	}
	messages.sendPushMission(head->getID(), MISSION_AIRLIFT, target->getX(), target->getY(), flags, shift);
}

void CvViewport::restoreBrowsingSelection()
{
	if (browsingSelection.viewport != this || m_rollingXInProgress
		|| m_inhibitSelection || m_state != VIEWPORT_ACTION_STATE_NONE) return;
	CvDLLInterfaceIFaceBase* const ui = gDLL->getInterfaceIFace();
	CvUnit* const head = getBrowsingHead();
	if (!head)
	{
		// Never revive a dead selection, another player's unit, or a selection
		// superseded by a deliberate unit/city click during the transition.
		clearBrowsingSelection();
		return;
	}
	// Both rolling strips and full jumps can clear native selection. Resume
	// targeting once per capture so a later cancel is respected.
	const bool resume = browsingSelection.resumeAirlift;
	browsingSelection.resumeAirlift = false;
	if (!resume && ui->getInterfaceMode() != INTERFACEMODE_AIRLIFT)
		browsingSelection.airlift = false;
	const bool airlift = browsingSelection.airlift && m_minimapBrowsing;
	// Native selection can query a missing viewport plot. Restore only the
	// targeting mode while the source remains outside the rendered area.
	if (!head->isInViewport())
	{
		if (airlift && resume)
		{
			ui->setInterfaceMode(INTERFACEMODE_AIRLIFT);
			ui->setDirty(ColoredPlots_DIRTY_BIT, true);
			ui->setDirty(HighlightPlot_DIRTY_BIT, true);
		}
		return;
	}
	const PlayerTypes player = head->getOwner();
	const std::vector<IDInfo> units = browsingSelection.units;
	clearBrowsingSelection(); // Consume before callbacks into the native UI.
	if (!CvUnit::isRealEntity(head->getEntity())) head->reloadEntity(true, true);
	if (!CvUnit::isRealEntity(head->getEntity())) return;
	const bool inhibited = m_inhibitSelection;
	m_inhibitSelection = true;
	ui->selectionListPreChange();
	for (const IDInfo& id : units)
	{
		CvUnit* unit = ::getUnit(id);
		if (!unit || unit->isDead() || unit->getOwner() != player) continue;
		if (!CvUnit::isRealEntity(unit->getEntity())) unit->reloadEntity(true, true);
		if (CvUnit::isRealEntity(unit->getEntity()))
		{
			// A returning selection can be on a deferred tile when W is queued.
			// An entity handle alone cannot provide the indicator position.
			if (rollingModelRequests(*unit->plot(), ECvPlotGraphics::UNIT))
			{
				unit->setupGraphical();
			}
			// Restore the exact UI list, not its whole gameplay group. Calling
			// selectUnit would bring an offscreen source back into view.
			ui->insertIntoSelectionList(unit, false, false, false, false, true);
		}
	}
	ui->selectionListPostChange();
	for (const IDInfo& id : units)
	{
		CvUnit* unit = ::getUnit(id);
		if (unit && CvUnit::isRealEntity(unit->getEntity()) && !isInViewport(unit->getX(), unit->getY()))
		{
			// Native selection can make its empty scene handle visible again.
			// Keep offscreen selection graphics out of recycled render slots.
			unit->setVisible(false);
		}
	}
	m_inhibitSelection = inhibited;
	m_minimapBrowsing = !isInViewport(head->getX(), head->getY());
	// This can re-assert m_minimapBrowsing after isMinimapBrowsingStale() force-cleared it
	// mid-transition; refresh the timestamp here too, or the stale check fires again next tick.
	if (m_minimapBrowsing) m_minimapBrowsingSinceTick = GetTickCount();
	if (airlift) ui->setInterfaceMode(INTERFACEMODE_AIRLIFT);
	ui->makeSelectionListDirty();
	ui->setDirty(ColoredPlots_DIRTY_BIT, true);
	ui->setDirty(HighlightPlot_DIRTY_BIT, true);
}

void CvViewport::browseToPlot(int x, int y)
{
	if (browsingSelection.viewport == this && browsingSelection.airlift && hasPendingAction())
	{
		navigateFromMinimap(x, y);
		return;
	}
	CvDLLInterfaceIFaceBase* const ui = gDLL->getInterfaceIFace();
	captureBrowsingSelection();
	const CvCity* selectedCity = ui->getHeadSelectedCity();
	const IDInfo selectedCityId = selectedCity ? selectedCity->getIDInfo() : IDInfo();
	m_preservedHeadSelectedUnitId.reset();
	bringIntoView(x, y, ui->getHeadSelectedUnit(), true);
	m_minimapSelectedCity = selectedCityId;
	m_minimapNavigation = true;
	m_minimapBrowsing = true;
	m_minimapBrowsingSinceTick = GetTickCount();
}

bool CvViewport::usesCameraSectors() const
{
	const int size = 3 * CAMERA_SECTOR_SIZE;
	return GC.viewportsEnabled() && !usesRollingViewport()
		&& GC.getVIEWPORT_SIZE_X() == size && GC.getVIEWPORT_SIZE_Y() == size;
}

void CvViewport::switchForCameraSector()
{
	if (!usesCameraSectors() || !GC.IsGraphicsInitialized() || m_mode != VIEWPORT_MODE_INITIALIZED
		|| m_transformType != VIEWPORT_TRANSFORM_TYPE_WINDOW || !gDLL->getPythonIFace()->isInitialized())
	{
		return;
	}
	const CvGame& game = GC.getGame();
	const PlayerTypes player = game.getActivePlayer();
	CvDLLInterfaceIFaceBase* const ui = gDLL->getInterfaceIFace();
	if (player == NO_PLAYER || !GET_PLAYER(player).isHumanPlayer() || !GET_PLAYER(player).isTurnActive()
		|| GET_PLAYER(player).isEndTurn() || gDLL->GetAutorun() || game.getAIAutoPlay(player) > 0
		|| gDLL->GetWorldBuilderMode() || gDLL->getEngineIFace()->isGlobeviewUp() || gDLL->getEngineIFace()->isCameraLocked()
		|| ui->isCityScreenUp() || ui->isDiploOrPopupWaiting() || ui->isFocused() || ui->isFocusedWidget()
		|| (ui->getInterfaceMode() != INTERFACEMODE_SELECTION && ui->getInterfaceMode() != INTERFACEMODE_AIRLIFT))
	{
		return;
	}
	const CvPlot* const camera = ui->getLookAtPlot();
	if (!camera || !isInViewport(camera->getX(), camera->getY()))
	{
		return;
	}
	const int x = viewportOffsetNearEdge(getViewportXFromMapX(camera->getX()), m_iXOffset,
		m_iXSize, m_pMap->getGridWidth(), m_pMap->isWrapX());
	const int y = viewportOffsetNearEdge(getViewportYFromMapY(camera->getY()), m_iYOffset,
		m_iYSize, m_pMap->getGridHeight(), m_pMap->isWrapY());
	if (x != m_iXOffset || y != m_iYOffset)
	{
		browseToPlot(camera->getX(), camera->getY());
		m_sectorOffsetX = x;
		m_sectorOffsetY = y;
		m_sectorSwitch = true;
	}
}

void CvViewport::centerOnSelection()
{
	const CvUnit* pUnit = gDLL->getInterfaceIFace()->getHeadSelectedUnit();

	if ( pUnit != NULL )
	{
		bringIntoView( pUnit->getX(), pUnit->getY(), pUnit, true);
	}
}

void CvViewport::panLeft()
{
	int iNewCenterX = m_iXOffset - m_iXSize/2;

	if ( iNewCenterX < 0 )
	{
		if ( !m_pMap->isWrapX() )
		{
			iNewCenterX = 0;
		}
		else
		{
			iNewCenterX += m_pMap->getGridWidth();
		}
	}

	browseToPlot(iNewCenterX, m_iYOffset + m_iYSize/2);
}

void CvViewport::panRight()
{
	int iNewCenterX = m_iXOffset + (3*m_iXSize)/2;

	if ( iNewCenterX >= m_pMap->getGridWidth() )
	{
		if ( !m_pMap->isWrapX() )
		{
			iNewCenterX = m_pMap->getGridWidth() - 1;
		}
		else
		{
			iNewCenterX -= m_pMap->getGridWidth();
		}
	}

	browseToPlot(iNewCenterX, m_iYOffset + m_iYSize/2);
}

void CvViewport::panDown()
{
	int iNewCenterY = m_iYOffset - m_iYSize/2;

	if ( iNewCenterY < 0 )
	{
		if ( !m_pMap->isWrapY() )
		{
			iNewCenterY = 0;
		}
		else
		{
			iNewCenterY += m_pMap->getGridHeight();
		}
	}

	browseToPlot(m_iXOffset + m_iXSize/2, iNewCenterY);
}

void CvViewport::panUp()
{
	int iNewCenterY = m_iYOffset + (3*m_iYSize)/2;

	if ( iNewCenterY >= m_pMap->getGridHeight() )
	{
		if ( !m_pMap->isWrapY() )
		{
			iNewCenterY = m_pMap->getGridHeight() - 1;
		}
		else
		{
			iNewCenterY -= m_pMap->getGridHeight();
		}
	}

	browseToPlot(m_iXOffset + m_iXSize/2, iNewCenterY);
}


void CvViewport::init(CvMapInitData* pInitData)
{
	m_pMap->init(pInitData);
}

void CvViewport::setupGraphical()
{
	m_mode = VIEWPORT_MODE_INITIALIZED;

	m_pMap->setupGraphical();
}

void CvViewport::reset(CvMapInitData* pInitData)
{
	RollingTerrainMaterials::release(*this);
	clearBrowsingSelection();
	clearCameraPaging();
	m_rollingX.reset();
	m_rollingY.reset();
	clearRollingWork();
	m_autoplayCameraPlayer = NO_PLAYER;
	m_globeTexturePending = false;
	m_pendingUnitCycle = false;
	m_pendingMinimapX = m_pendingMinimapY = -1;
	m_sectorSwitch = false;
	m_sectorPreload = false;
	m_minimapNavigation = false;
	stopMinimapBrowsing();
	m_minimapSelectedCity.reset();
	OutputDebugString("Reseting Viewport: Start\n");
	m_pMap->reset(pInitData);
	OutputDebugString("Reseting Viewport: End\n");
}

void CvViewport::beforeSwitch()
{
	clearRollingWork();
	m_pMap->beforeSwitch();
}

void CvViewport::collectSectorTreeSlots(std::vector<int>& slots) const
{
	if (GC.getGame().getActiveTeam() == NO_TEAM)
	{
		return;
	}
	for (int y = 0; y < m_iYSize; ++y)
	{
		for (int x = 0; x < m_iXSize; ++x)
		{
			// Full jumps can skip the first tile-art request on empty fields.
			// Include tiled ice as well as trees when clearing outgoing slots.
			const CvPlot& oldPlot = *plot(x, y);
			const FeatureTypes feature = oldPlot.getFeatureType();
			if (m_sectorPreload ? exportsTreeTileArt(oldPlot) :
				feature != NO_FEATURE && GC.getFeatureInfo(feature).getArtInfo()->getTileArtType() != TILE_ART_TYPE_NONE)
			{
				slots.push_back(y * m_iXSize + x);
			}
		}
	}
}

void CvViewport::rebuildVacatedTreeSlots(const std::vector<int>& slots) const
{
	// The landscape reuses local cells after an offset change. Tile art can
	// outlive the world plot that used to occupy the cell.
	for (const int slot : slots)
	{
		const int x = slot % m_iXSize;
		const int y = slot / m_iXSize;
		if (!exportsTreeTileArt(*plot(x, y)))
		{
			gDLL->getEngineIFace()->RebuildTileArt(x, y);
		}
	}
}

void CvViewport::afterSwitch(const std::vector<int>* previousTreeSlots, bool preserveCamera, bool refreshCameraBounds)
{
	setupInterfacePathFinder();
	setSpoofHiddenGraphics(m_sectorSwitch ? VIEWPORT_SPOOF_NOT_ADJACENT_TO_REVEALED : VIEWPORT_SPOOF_ALL_UNREVEALED);

	// Rebuild the viewport scene without InitGraphics resetting the live camera.
	// Full jumps still use the normal complete graphics setup (no sector preload).
	// As with rolling strips, rebuild the globe texture only when it is opened.
	// Its render pass temporarily repositions the native camera.
	if (m_sectorSwitch || preserveCamera) m_globeTexturePending = true;

	// The camera was translated to the target before this full window rebase.
	// Keep normal synchronous setup when a complete projection is unavailable.
	if (preserveCamera && !m_sectorSwitch && !refreshCameraBounds && m_pLookatPlot
		&& rollingViewportMode() == ROLLING_X && usesRollingX())
	{
		m_jumpBuilderView = CvPlotPaging::measureTerrainView(*m_pMap, *this, *m_pLookatPlot, 0, 0, 0);
		if (m_jumpBuilderView.valid) m_jumpBuilders.assign(numPlots(), -1);
	}
	m_pMap->afterSwitch(m_sectorSwitch || preserveCamera, previousTreeSlots, refreshCameraBounds);
	if (m_jumpBuilderView.valid)
	{
		m_jumpBuilderView.valid = false;
		m_jumpBuilders.erase(std::remove(m_jumpBuilders.begin(), m_jumpBuilders.end(), -1), m_jumpBuilders.end());
	}
}

bool CvViewport::deferJumpBuilder(CvPlot& plot)
{
	if (!m_jumpBuilderView.valid || m_jumpBuilderView.priority(*m_pMap, plot.getX(), plot.getY()) == CvPlotPaging::TERRAIN_SCREEN)
	{
		return false;
	}
	const int slot = plotNum(plot.getViewportX(), plot.getViewportY());
	if (slot < 0 || slot >= (int)m_jumpBuilders.size() || plotByIndex(slot) != &plot) return false;
	m_jumpBuilders[slot] = m_pMap->plotNum(plot.getX(), plot.getY());
	return true;
}

void CvViewport::updateJumpBuilders()
{
	if (m_jumpBuilderView.valid || CvPlotPaging::landmarksOnly() || CvPlotPaging::deferPageIns()) return;
	const CvPlot* camera = gDLL->getInterfaceIFace()->getLookAtPlot();
	if (!camera) return;
	const CvPlotPaging::TerrainView view = CvPlotPaging::measureTerrainView(*m_pMap, *this, *camera, 0, 0, 0);
	int background = 0;
	for (size_t i = 0; i < m_jumpBuilders.size();)
	{
		CvPlot* const plot = m_pMap->plotByIndex(m_jumpBuilders[i]);
		if (plot && plot->isGraphicsVisible(ECvPlotGraphics::FEATURE))
		{
			// The EXE updates the new entities later, outside setLayoutDirty.
			// Limit the number submitted, always admitting newly visible plots.
			if (view.priority(*m_pMap, plot->getX(), plot->getY()) != CvPlotPaging::TERRAIN_SCREEN && ++background > 12)
			{
				++i;
				continue;
			}
			plot->setLayoutDirty(true);
		}
		m_jumpBuilders[i] = m_jumpBuilders.back();
		m_jumpBuilders.pop_back();
	}
}

void CvViewport::closeAdvisor(int advisorWidth, int iMinimapLeft, int iMinimapRight, int iMinimapTop, int iMinimapBottom)
{
	if ( m_transformType != VIEWPORT_TRANSFORM_TYPE_WINDOW )
	{
		//	Minimap clicks (in the advisor) don't tell us where in the minmap the click occured, so this
		//	routine takes the minimap coordinates (within the advisor screen) and figures out where the mouse
		//	is from first principals
		if ( iMinimapLeft != -1 )
		{
			CURSORINFO cursorInfo;

			cursorInfo.cbSize = sizeof(cursorInfo);
			GetCursorInfo(&cursorInfo);

			HWND hWnd = GetActiveWindow();

			WINDOWINFO windowInfo;

			windowInfo.cbSize = sizeof(windowInfo);
			GetWindowInfo(hWnd, &windowInfo);

			int iAdvisorScreenLeft = ((windowInfo.rcClient.right - windowInfo.rcClient.left) - advisorWidth)/2 + windowInfo.rcClient.left;
			int iAdvisorScreenTop = ((windowInfo.rcClient.bottom - windowInfo.rcClient.top) - 768)/2 + windowInfo.rcClient.top;

			iMinimapTop += iAdvisorScreenTop;
			iMinimapBottom += iAdvisorScreenTop;
			iMinimapLeft += iAdvisorScreenLeft;
			iMinimapRight += iAdvisorScreenLeft;

			//	Calculate what plot was clicked on
			int iMapX = range(((cursorInfo.ptScreenPos.x - iMinimapLeft)*m_pMap->getGridWidth())/(iMinimapRight - iMinimapLeft), 0, m_pMap->getGridWidth()-1);
			int iMapY = range(((iMinimapBottom - cursorInfo.ptScreenPos.y)*m_pMap->getGridHeight())/(iMinimapBottom - iMinimapTop), 0, m_pMap->getGridHeight()-1);

			//	Save the lookatPlot for after the viewport switch so it can be set in the new view
			m_pLookatPlot = m_pMap->plot(iMapX, iMapY);
		}

		bringIntoView(m_pLookatPlot->getX(), m_pLookatPlot->getY(), ::getUnit(m_preservedHeadSelectedUnitId));
	}
}

void CvViewport::refreshGlobeTexture()
{
	if (!m_globeTexturePending) return;
	m_globeTexturePending = false;
	gDLL->getEngineIFace()->SetDirty(GlobeTexture_DIRTY_BIT, true);
}

//	Process the current action state (which may include transitioning to another state)
void CvViewport::processActionState()
{
	// Never mutate the native scene while the render window is resetting.
	if (GC.IsGraphicsInitialized() && GC.getGame().isFinalInitialized() && !Win32::isRenderWindowReady()) return;
	PROFILE_EXTRA_FUNC();
	// The isInViewport() checks below resolve visibility against GC.getCurrentViewport(), not 'this',
	// so this must only run on the current viewport. The sole caller (CvGame) already guarantees it;
	// enforce the invariant rather than leaving it implicit (same class as the CvMap current-map default bug).
	FAssertMsg(this == GC.getCurrentViewport(), "processActionState run on a non-current viewport - isInViewport() checks would resolve against the wrong one");
	// Keep transitions, saves and city selection available while waiting.
	if (SceneRedraw::state.active && m_mode == VIEWPORT_MODE_INITIALIZED
		&& (m_state == VIEWPORT_ACTION_STATE_NONE
			|| (m_state == VIEWPORT_ACTION_STATE_BRING_INTO_VIEW && !m_bDisplayCityScreen && !m_bSelectCity))) return;
	if (m_globeTexturePending && gDLL->getEngineIFace()->isGlobeviewUp()) refreshGlobeTexture();
	/*
	if (m_countdown > 0)
	{
		m_countdown--;
		return;
	}
	*/
	if (m_spoofTransitionStartTickCount > 0 && GetTickCount() - m_spoofTransitionStartTickCount > 5000)
	{
		setSpoofHiddenGraphics(VIEWPORT_SPOOF_NOT_ADJACENT_TO_REVEALED);

		for (int iI = numPlots() - 1; iI > -1; iI--)
		{
			CvPlot*	pPlot = plotByIndex(iI);

			if (pPlot != NULL && pPlot->isRiverMask()
			&& !pPlot->isRevealed(GC.getGame().getActiveTeam(), true)
			&&  pPlot->isAdjacentRevealed(GC.getGame().getActiveTeam(), true))
			{
				pPlot->updateRiverSymbol(true, false);
			}
		}
	}

	switch(m_state)
	{
	case VIEWPORT_ACTION_STATE_NONE:
		if (m_pendingMinimapX >= 0)
		{
			if (!Win32::isRenderWindowReady()) break;
			const int x = m_pendingMinimapX;
			const int y = m_pendingMinimapY;
			m_pendingMinimapX = m_pendingMinimapY = -1;
			navigateFromMinimap(x, y);
		}
		else if (m_pendingUnitCycle)
		{
			if (m_rollingXInProgress) break;
			m_pendingUnitCycle = false;
			// Recheck the UI at dispatch. A dialog may have opened during the jump.
			if (!WorldTurn::pending() && !gDLL->getInterfaceIFace()->isPopupUp())
				GC.getGame().doControl(CONTROL_CYCLEUNIT_ALT);
		}
		else if (!restoreAutoplayCamera())
		{
			if (usesRollingViewport()) updateRollingX();
			else switchForCameraSector();
		}
		break;
	case VIEWPORT_ACTION_STATE_LAUNCH_MILITARY_ADVISOR:
		gDLL->getInterfaceIFace()->clearSelectionList();
		gDLL->getInterfaceIFace()->clearSelectedCities();

		m_pLookatPlot = gDLL->getInterfaceIFace()->getLookAtPlot();

		m_inhibitSelection = true;

		setActionState(VIEWPORT_ACTION_STATE_MILITARY_ADVISOR_LAUNCHING);
		break;
	case VIEWPORT_ACTION_STATE_MILITARY_ADVISOR_LAUNCHING:
		if ( gDLL->getInterfaceIFace()->getHeadSelectedUnit() != NULL )
		{
			m_preservedHeadSelectedUnitId = gDLL->getInterfaceIFace()->getHeadSelectedUnit()->getIDInfo();
		}
		else
		{
			m_preservedHeadSelectedUnitId.reset();
		}

		beforeSwitch();
		m_transformType = VIEWPORT_TRANSFORM_TYPE_SCALE;
		m_inhibitSelection = true;

		afterSwitch();
		gDLL->getPythonIFace()->callFunction(PYScreensModule, "showMilitaryAdvisor");

		setActionState(VIEWPORT_ACTION_STATE_MILITARY_ADVISOR_LAUNCHED);
		break;
	case VIEWPORT_ACTION_STATE_MILITARY_ADVISOR_LAUNCHED:
		break;
	case VIEWPORT_ACTION_STATE_BRING_INTO_VIEW:
	{
		if (!m_pLookatPlot)
		{
			setActionState(VIEWPORT_ACTION_STATE_BRING_INTO_VIEW_COMPLETE);
			break;
		}
		std::vector<int> previousTreeSlots;
		const bool previousWrapY = isWrapY();
		const bool preserveCamera = GC.viewportsEnabled() && GC.IsGraphicsInitialized() && m_mode == VIEWPORT_MODE_INITIALIZED
			&& m_transformType == VIEWPORT_TRANSFORM_TYPE_WINDOW;
		m_sectorPreload = m_sectorSwitch && m_mode == VIEWPORT_MODE_INITIALIZED && GC.isGraphicalPaging();
		if (preserveCamera && !m_sectorSwitch && isRollingJumpTarget() && tryRollJump())
		{
			m_sectorSwitch = true; // Camera translated, as for a full rebase.
			m_inhibitSelection = true;
			setActionState(VIEWPORT_ACTION_STATE_BRING_INTO_VIEW_COMPLETE);
			break;
		}
		if ((m_sectorSwitch || preserveCamera) && m_mode == VIEWPORT_MODE_INITIALIZED)
		{
			collectSectorTreeSlots(previousTreeSlots);
			if (m_sectorSwitch) pagedCameraViewport = m_sectorPreload ? this : NULL;
		}
		if ( m_mode == VIEWPORT_MODE_INITIALIZED )
		{
			beforeSwitch();
		}

		m_transformType = VIEWPORT_TRANSFORM_TYPE_WINDOW;

		if (m_sectorSwitch)
		{
			const float oldX = m_pLookatPlot->getPointX();
			const float oldY = m_pLookatPlot->getPointY();
			float periodX, periodY;
			gDLL->getEngineIFace()->GetLandscapeGameDimensions(periodX, periodY);
			// Capture the old scene's wrap flags before resetting its rolling slots.
			if (!isWrapX()) periodX = 0.0f;
			if (!isWrapY()) periodY = 0.0f;
			setMapOffset(m_sectorOffsetX, m_sectorOffsetY);
			// Rebase the actual camera offset, including unwrapped ring coordinates.
			Cy::call("CvAppInterface", "translateViewportCamera",
				Cy::Args() << oldX << oldY << m_pLookatPlot->getPointX() << m_pLookatPlot->getPointY()
					<< periodX << periodY);
		}
		else if (usesCameraSectors())
		{
			setOffsetToShow(m_pLookatPlot->getX(), m_pLookatPlot->getY());
		}
		else
		{
			setMapOffset(range((m_pLookatPlot->getX() - m_iXSize/2 + (m_pMap->isWrapX() ? m_pMap->getGridWidth() : 0))%m_pMap->getGridWidth(), 0, m_pMap->getGridWidth() - (m_pMap->isWrapX() ? 1 : m_iXSize)),
				range((m_pLookatPlot->getY() - m_iYSize/2 + (m_pMap->isWrapY() ? m_pMap->getGridHeight() : 0))%m_pMap->getGridHeight(), 0, m_pMap->getGridHeight() - (m_pMap->isWrapY() ? 1 : m_iYSize)));
		}

		if ( m_mode == VIEWPORT_MODE_INITIALIZED )
		{
			if (preserveCamera && !m_sectorSwitch)
			{
				const NiPoint3 target = m_pLookatPlot->getPoint();
				Cy::call("CvAppInterface", "centerViewportCamera", Cy::Args() << target.x << target.y << target.z);
			}
			afterSwitch(&previousTreeSlots, preserveCamera, preserveCamera && previousWrapY != isWrapY());
			if (preserveCamera && !m_sectorSwitch)
			{
				// RebuildAllPlots has now supplied the new terrain height. Translate
				// once more instead of asking the EXE to animate another lookAt.
				const NiPoint3 target = m_pLookatPlot->getPoint();
				Cy::call("CvAppInterface", "centerViewportCamera", Cy::Args() << target.x << target.y << target.z);
				m_sectorSwitch = true; // The camera completion is already translated.
			}
		}

		m_inhibitSelection = true;
		setActionState(VIEWPORT_ACTION_STATE_BRING_INTO_VIEW_COMPLETE);
		break;
	}
	case VIEWPORT_ACTION_STATE_BRING_INTO_VIEW_COMPLETE:
		{
			// The renderer can still report the old projection in the frame
			// that moved the camera. Check the actual destination next.
			if (m_sectorSwitch && m_rollingTerrainPending && m_pLookatPlot && isRollingJumpTarget())
			{
				const CvPlotPaging::TerrainView view = CvPlotPaging::measureTerrainView(*m_pMap, *this, *m_pLookatPlot, 0, 0, 0);
				finishRollingSeam(view);
				refreshRollingTerrain(*m_pLookatPlot, view, true);
			}
			CvUnit* pUnit = ::getUnit(m_preservedHeadSelectedUnitId);
			if (!m_minimapNavigation && !(m_bSelectCity && WorldTurn::playerControl())
				&& pUnit != NULL && !pUnit->isDead() && pUnit->plot()->isInViewport())
			{
				gDLL->getInterfaceIFace()->selectUnit(pUnit, true, true);
			}
			if (m_minimapNavigation)
			{
				CvCity* city = ::getCity(m_minimapSelectedCity);
				if (city && city->getOwner() == GC.getGame().getActivePlayer() && city->isInViewport())
				{
					gDLL->getInterfaceIFace()->addSelectedCity(city, false);
				}
			}

			if (m_minimapNavigation)
			{
				CvCity* city = ::getCity(m_minimapSelectedCity);
				if (city && city->getOwner() == GC.getGame().getActivePlayer() && city->isInViewport())
					gDLL->getInterfaceIFace()->addSelectedCity(city, false);
			}

			m_pMap->updateFlagSymbolsInternal(true);

			//m_countdown = 20;
			setActionState(VIEWPORT_ACTION_STATE_SET_SELECTION);
		}
		break;
	case VIEWPORT_ACTION_STATE_SET_LOOKAT:
		// Let the native renderer settle after the centered plots have been requested.
		if (m_sectorPreload && m_pLookatPlot && GetTickCount() - cameraPreloadStart < 5000
			&& !cameraAreaReady(*this, m_pLookatPlot->getX(), m_pLookatPlot->getY()))
		{
			break;
		}
		if (!m_minimapNavigation && ::getUnit(m_preservedHeadSelectedUnitId) == NULL && !m_bDisplayCityScreen && !m_bSelectCity)
		{
			GC.getGame().cycleSelectionGroups(true, true, false, false, false);
		}
		m_preservedHeadSelectedUnitId.reset();
		if ( m_pLookatPlot != NULL && m_pLookatPlot->isInViewport() )
		{
			if ( (m_bDisplayCityScreen || m_bSelectCity) && m_pLookatPlot->getPlotCity() != NULL )
			{
				if ( m_bAddSelectedCity )
				{
					gDLL->getInterfaceIFace()->addSelectedCity(m_pLookatPlot->getPlotCity());
				}
				else
				{
					gDLL->getInterfaceIFace()->selectCity(m_pLookatPlot->getPlotCity(), true);
				}
			}

			if (!m_sectorSwitch && !m_bDisplayCityScreen)
			{
				gDLL->getInterfaceIFace()->lookAt(m_pLookatPlot->getPoint(), CAMERALOOKAT_IMMEDIATE);
			}
		}

		m_bDisplayCityScreen = false;
		m_bSelectCity = false;
		m_bAddSelectedCity = false;
		m_inhibitSelection = false;
		m_minimapNavigation = false;

		setActionState(VIEWPORT_ACTION_STATE_NONE);
		if (m_minimapBrowsing)
		{
			gDLL->getInterfaceIFace()->updateCursorType();
		}
		break;
	case VIEWPORT_ACTION_STATE_SET_SELECTION:
		// The production panel owns this transition. Keep selection inhibited
		// until SET_LOOKAT restores the city, including the intervening EXE frame.
		if (m_bSelectCity && WorldTurn::playerControl())
		{
			setActionState(VIEWPORT_ACTION_STATE_SET_LOOKAT);
			break;
		}
		m_inhibitSelection = false;

		if (!m_minimapNavigation)
		{
			GC.getGame().updateSelectionListInternal(0, false, false, true);
		}

		//m_countdown = 20;
		setActionState(VIEWPORT_ACTION_STATE_SET_LOOKAT);
		break;
	case VIEWPORT_ACTION_STATE_LOADING:
		{
			CvUnit* pSelectedUnit = gDLL->getInterfaceIFace()->getHeadSelectedUnit();

			setActionState(VIEWPORT_ACTION_STATE_NONE);

			//	At load tim we need to scroll the viewport to look at the selected unit, or if there is
			//	none get one selected
			if ( pSelectedUnit == NULL )
			{
				GC.getGame().updateSelectionListInternal();
				pSelectedUnit = gDLL->getInterfaceIFace()->getHeadSelectedUnit();
			}

			if ( pSelectedUnit != NULL )
			{
				bringIntoView(pSelectedUnit->getX(), pSelectedUnit->getY(), pSelectedUnit, true);
			}

//#if 0
//			//	The above should have set of a new sequence of state transitions,
//			//	but in case no unit was found to select default to a middle-of-map
//			//	viewport
//			if ( m_state == VIEWPORT_ACTION_STATE_NONE && m_state == VIEWPORT_MODE_UNINITIALIZED)
//			{
//				bringIntoView(m_pMap->getGridWidth()/2, m_pMap->getGridHeight()/2, NULL, true);
//			}
//#endif
		}
		break;
	case VIEWPORT_ACTION_STATE_SAVING:
		GC.getGame().processGreatWall(true);

		setActionState(VIEWPORT_ACTION_STATE_NONE);
		break;
	case VIEWPORT_ACTION_STATE_AFTER_SWITCH:
		gDLL->getEngineIFace()->SetDirty(MinimapTexture_DIRTY_BIT, true);
		gDLL->getInterfaceIFace()->setDirty(MinimapSection_DIRTY_BIT, true);
		gDLL->getInterfaceIFace()->setDirty(Fog_DIRTY_BIT, true);
		Cy::call("CvAppInterface", "resetCameraZoom");
		setActionState(VIEWPORT_ACTION_STATE_NONE);
		break;
	}
	if (pendingLoadedViewport == this && m_state == VIEWPORT_ACTION_STATE_NONE
		&& GC.IsGraphicsInitialized() && GC.getGame().getActiveTeam() != NO_TEAM
		&& !CvPlotPaging::deferPageIns() && !CvPlotPaging::landmarksOnly())
	{
		// Loading can finish without a camera transition when the selection is
		// already in view. Consume before entering native graphics callbacks.
		pendingLoadedViewport = NULL;
		preloadLoadedViewport(*this);
	}
	restoreBrowsingSelection();
	refreshPathPreview();
}

//	Transition to a new action state
void CvViewport::setActionState(ViewportDeferredActionState newState, bool bProcessImmediately)
{
	if (newState == VIEWPORT_ACTION_STATE_LOADING)
	{
		m_pendingUnitCycle = false;
		resetLoadedViewportGraphics();
		pendingLoadedViewport = this;
	}
	m_state = newState;
	if (newState == VIEWPORT_ACTION_STATE_NONE)
	{
		m_sectorSwitch = false;
		m_sectorPreload = false;
		m_minimapNavigation = false;
		m_minimapSelectedCity.reset();
	}
	if ( bProcessImmediately )
	{
		processActionState();
	}
}

void CvViewport::erasePlots()
{
	m_pMap->erasePlots();
}

void CvViewport::updateFlagSymbols()
{
	m_pMap->updateFlagSymbols();
}

void CvViewport::updateFog(const bool bApplyDecay)
{
	m_pMap->updateFog(bApplyDecay);
}

void CvViewport::updateSymbolVisibility()
{
	m_pMap->updateSymbolVisibility();
}

void CvViewport::updateMinimapColor()
{
	m_pMap->updateMinimapColor();
}

void CvViewport::updateCenterUnit()
{
	m_pMap->updateCenterUnit();
}

CvCity* CvViewport::findCity(int iX, int iY, PlayerTypes eOwner, TeamTypes eTeam, bool bSameArea, bool bCoastalOnly, TeamTypes eTeamAtWarWith, DirectionTypes eDirection, const CvCity* pSkipCity) const
{
	return m_pMap->findCity(iX, iY, eOwner, eTeam, bSameArea, bCoastalOnly, eTeamAtWarWith, eDirection, pSkipCity);
}

bool CvViewport::isPlot(int iX, int iY) const
{
	return m_pMap->isPlot(getMapXFromViewportX(iX), getMapYFromViewportY(iY));
}

int CvViewport::numPlots() const
{
	return m_iXSize * m_iYSize;
}

int CvViewport::plotNum(int iX, int iY) const
{
	return iY*m_iXSize + iX;
}
/*
int CvViewport::plotX(int iIndex) const
{
	return iIndex % m_iXSize;
}

int CvViewport::plotY(int iIndex) const
{
	return iIndex/m_iXSize;
}
*/

int CvViewport::pointXToPlotX(float fX) const
{
	float fWidth, fHeight;
	gDLL->getEngineIFace()->GetLandscapeGameDimensions(fWidth, fHeight);

	const float fNormalizedX = fX + (fWidth/2.0f);
	if (usesRollingX() && isWrapX())
	{
		if (fWidth <= 0.0f) return INVALID_PLOT_COORD;
		return RollingViewport::wrap(static_cast<int>(std::floor(fNormalizedX * getGridWidth() / fWidth)), getGridWidth());
	}
	return fNormalizedX >= 0 ? (int)((fNormalizedX / fWidth) * getGridWidth()) : INVALID_PLOT_COORD;
}

float CvViewport::plotXToPointX(int iX) const
{
	float fWidth, fHeight;
	gDLL->getEngineIFace()->GetLandscapeGameDimensions(fWidth, fHeight);
	return ((iX * fWidth) / ((float)getGridWidth())) - (fWidth / 2.0f) + (GC.getPLOT_SIZE() / 2.0f);
}

int CvViewport::pointYToPlotY(float fY) const
{
	float fWidth, fHeight;
	gDLL->getEngineIFace()->GetLandscapeGameDimensions(fWidth, fHeight);

	const float fNormalizedY = fY + (fHeight/2.0f);
	if (usesRollingY())
	{
		if (fHeight <= 0.0f) return INVALID_PLOT_COORD;
		return RollingViewport::wrap(static_cast<int>(std::floor(fNormalizedY * getGridHeight() / fHeight)), getGridHeight());
	}
	return fNormalizedY >= 0 ? (int)((fNormalizedY / fHeight) * getGridHeight()) : INVALID_PLOT_COORD;
}

float CvViewport::plotYToPointY(int iY) const
{
	float fWidth, fHeight;
	gDLL->getEngineIFace()->GetLandscapeGameDimensions(fWidth, fHeight);
	return ((iY * fHeight) / ((float)getGridHeight())) - (fHeight / 2.0f) + (GC.getPLOT_SIZE() / 2.0f);
}
/*
float CvViewport::getWidthCoords() const
{
	return (GC.getPLOT_SIZE() * ((float)getGridWidth()));
}

float CvViewport::getHeightCoords() const
{
	return (GC.getPLOT_SIZE() * ((float)getGridHeight()));
}
*/
int CvViewport::getGridWidth() const
{
	return m_iXSize;
}

int CvViewport::getGridHeight() const
{
	return m_iYSize;
}

bool CvViewport::isWrapX() const
{
	if (usesRollingX()) return m_pMap->isWrapX() || m_pMap->getGridWidth() > m_iXSize;
	//	Viewports never map unles they cover the entire map and the map wraps
	return (getGridWidth() == m_pMap->getGridWidth() ? m_pMap->isWrapX() : false);
}

bool CvViewport::isWrapY() const
{
	// Keep the render ring's topology stable at both world poles. World-space
	// scrolling remains clipped by shiftOnClippedAxis, without a scene rebase.
	if (usesRollingY()) return true;
	//	Viewports never map unles they cover the entire map and the map wraps
	return (getGridHeight() == m_pMap->getGridHeight() ? m_pMap->isWrapY() : false);
}

bool CvViewport::isWrap() const
{
	return isWrapX() || isWrapY();
}

CvPlot* CvViewport::plotByIndex(int iIndex) const
{
	return plot(iIndex % m_iXSize, iIndex/m_iXSize);
}

CvPlot* CvViewport::plot(int iX, int iY) const
{
	if ((!isWrapX() && (iX < 0 || iX >= m_iXSize))
		|| (!isWrapY() && (iY < 0 || iY >= m_iYSize)))
	{
		return NULL;
	}
	return m_pMap->plot(getMapXFromViewportX(iX), getMapYFromViewportY(iY));
}

CvPlot* CvViewport::pointToPlot(float fX, float fY) const
{
	CvPlot* const result = plot(pointXToPlotX(fX), pointYToPlotY(fY));
	return result && isRollingWorldVoid(*result) ? NULL : result;
}

void CvViewport::setSpoofHiddenGraphics(ViewportGraphicalSpoofingState eValue)
{
	m_eSpoofHiddenGraphics = eValue;

	if (eValue == VIEWPORT_SPOOF_ALL_UNREVEALED)
	{
		m_spoofTransitionStartTickCount = GetTickCount();
	}
	else m_spoofTransitionStartTickCount = 0;
}
