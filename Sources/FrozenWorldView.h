#pragma once
#include <windows.h>
#include <vector>
#include <cstdlib>
#include <set>
// Main-thread input ownership only. No game objects, Python or world lookups.
namespace WorldTurnView
{
struct Input
{
	HWND window;
	UINT message;
	WPARAM w;
	LPARAM l;
	BYTE modifiers;
	WPARAM token;
};
class FrozenView
{
	static __int64 now()
	{
		LARGE_INTEGER q;
		QueryPerformanceCounter(&q);
		return q.QuadPart;
	}
	HWND window, knownWindow;
	ATOM knownClass;
	HCURSOR clientCursor;
	bool frozen, replaying;
	BYTE modifiers;
	std::vector<Input> inputs;
	static const char *windowProperty()
	{
		return "C2C.WorldView.WindowIdentity.v1";
	}
	static bool ownWindow(HWND h)
	{
		DWORD process = 0;
		return IsWindow(h) && GetWindowThreadProcessId(h, &process) == GetCurrentThreadId() &&
		       process == GetCurrentProcessId() && !GetWindow(h, GW_OWNER);
	}
	void forgetWindow()
	{
		if (knownWindow && IsWindow(knownWindow) &&
		    GetPropA(knownWindow, windowProperty()) == reinterpret_cast<HANDLE>(this))
			RemovePropA(knownWindow, windowProperty());
		knownWindow = NULL;
	}
	static FrozenView *&instance()
	{
		static FrozenView *p = NULL;
		return p;
	}
	struct ReplayState
	{
		bool active;
		BYTE modifiers;
		ReplayState() : active(false), modifiers(0)
		{
		}
	};
	static ReplayState &replayState()
	{
		static ReplayState state;
		return state;
	}
	static std::set<Input *> &packets()
	{
		static std::set<Input *> p;
		return p;
	}
	static WPARAM nextToken()
	{
		static WPARAM value = 0;
		if (++value == 0)
			++value;
		return value;
	}
	static BOOL CALLBACK find(HWND h, LPARAM p)
	{
		FrozenView *self = reinterpret_cast<FrozenView *>(p);
		if (!ownWindow(h))
			return TRUE;
		const ATOM type = static_cast<ATOM>(GetClassLongPtr(h, GCW_ATOM));
		if (self->knownClass && type != self->knownClass)
			return TRUE;
		RECT r = {0};
		if (!GetClientRect(h, &r))
			return TRUE;
		// Geometry selects the initial game window, not whether an already known
		// game window remains valid while minimized or temporarily resized.
		if (!self->knownClass && (r.right < 200 || r.bottom < 150))
			return TRUE;
		RECT old = {0};
		if (self->window)
			GetClientRect(self->window, &old);
		if (!self->window || r.right * r.bottom > old.right * old.bottom)
			self->window = h;
		return TRUE;
	}
	static bool input(UINT m)
	{
		return (m >= WM_KEYFIRST && m <= WM_KEYLAST) || (m >= WM_MOUSEFIRST && m <= WM_MOUSELAST) || m == WM_CLOSE ||
		       m == WM_SYSCOMMAND;
	}
	static bool previewable(const Input &e)
	{
		// Load/quit/menu shortcuts wait for publication, outside the update stack.
		if (e.message >= WM_MOUSEFIRST && e.message <= WM_MOUSELAST)
		{
			if ((e.message == WM_LBUTTONDOWN || e.message == WM_LBUTTONUP) && LOWORD(e.l) < 80 && HIWORD(e.l) < 100)
				return false;
			return true;
		}
		return (e.message == WM_KEYDOWN || e.message == WM_KEYUP || e.message == WM_SYSKEYDOWN ||
		        e.message == WM_SYSKEYUP) &&
		       (e.w == VK_SHIFT || e.w == VK_CONTROL || e.w == VK_MENU);
	}
	void save(HWND h, UINT m, WPARAM w, LPARAM l)
	{
		if (!firstInputQpc)
			firstInputQpc = now();
		if (m == WM_KEYDOWN || m == WM_SYSKEYDOWN)
		{
			if (w == VK_SHIFT)
				modifiers |= 1;
			if (w == VK_CONTROL)
				modifiers |= 2;
			if (w == VK_MENU)
				modifiers |= 4;
		}
		if (m == WM_KEYUP || m == WM_SYSKEYUP)
		{
			if (w == VK_SHIFT)
				modifiers &= ~1;
			if (w == VK_CONTROL)
				modifiers &= ~2;
			if (w == VK_MENU)
				modifiers &= ~4;
		}
		if (m >= WM_MOUSEFIRST && m <= WM_MOUSELAST)
		{
			modifiers = (modifiers & 4) | ((w & MK_SHIFT) ? 1 : 0) | ((w & MK_CONTROL) ? 2 : 0);
		}
		Input e = {h, m, w, l, modifiers, 0};
		if (m == WM_MOUSEMOVE && !inputs.empty() && inputs.back().message == m && inputs.back().window == h)
			inputs.back() = e;
		else
			inputs.push_back(e);
	}

  public:
	unsigned captured, delivered, paintBlocked, begins, ends, cursorRestores;
	bool windowFound;
	mutable UINT blockedMessage;
	__int64 firstCollectQpc, firstInputQpc, releasedQpc;
	FrozenView()
	    : window(NULL), knownWindow(NULL), knownClass(0), clientCursor(NULL), frozen(false), replaying(false),
	      modifiers(0), captured(0), delivered(0), paintBlocked(0), begins(0), ends(0), cursorRestores(0),
	      windowFound(false), blockedMessage(0), firstCollectQpc(0), firstInputQpc(0), releasedQpc(0)
	{
	}
	~FrozenView()
	{
		if (instance() == this)
			instance() = NULL;
		forgetWindow();
	}
	void begin()
	{
		window = NULL;
		if (ownWindow(knownWindow) && static_cast<ATOM>(GetClassLongPtr(knownWindow, GCW_ATOM)) == knownClass &&
		    GetPropA(knownWindow, windowProperty()) == reinterpret_cast<HANDLE>(this))
			window = knownWindow;
		else
		{
			forgetWindow();
			EnumThreadWindows(GetCurrentThreadId(), find, reinterpret_cast<LPARAM>(this));
			if (window && SetPropA(window, windowProperty(), reinterpret_cast<HANDLE>(this)))
			{
				knownWindow = window;
				knownClass = static_cast<ATOM>(GetClassLongPtr(window, GCW_ATOM));
			}
		}
		inputs.clear();
		captured = delivered = paintBlocked = cursorRestores = 0;
		begins = ends = 0;
		blockedMessage = 0;
		clientCursor = GetCursor(); // NULL is intentional when the engine draws its own cursor.
		firstCollectQpc = firstInputQpc = releasedQpc = 0;
		modifiers = (GetKeyState(VK_SHIFT) < 0 ? 1 : 0) | (GetKeyState(VK_CONTROL) < 0 ? 2 : 0) |
		            (GetKeyState(VK_MENU) < 0 ? 4 : 0);
		++begins;
		windowFound = window != NULL;
		frozen = windowFound;
		instance() = frozen ? this : NULL;
#ifdef C2C_WORKER120_DIAGNOSTICS
		const char *probe = getenv("C2C_WORLD_VIEW_PROBE");
		if (window && probe && atoi(probe) != 0)
			PostMessage(window, WM_MOUSEMOVE, 0, MAKELPARAM(1, 1));
#endif
	}
	void collect()
	{
		if (!frozen)
			return;
		if (!firstCollectQpc)
			firstCollectQpc = now();
		MSG m;
		// Do not dispatch ordinary EXE messages while the worker owns the world.
		while (PeekMessage(&m, NULL, WM_KEYFIRST, WM_MOUSELAST, PM_REMOVE))
		{
			if (m.hwnd && m.message != WM_TIMER)
			{
				save(m.hwnd, m.message, m.wParam, m.lParam);
				++captured;
			}
		}
		while (PeekMessage(&m, NULL, WM_PAINT, WM_PAINT, PM_REMOVE))
		{
			if (m.hwnd)
			{
				ValidateRect(m.hwnd, NULL);
				++paintBlocked;
			}
		}
		// Expired UI timers are superseded by their next ordinary timer delivery.
		while (PeekMessage(&m, NULL, WM_CLOSE, WM_CLOSE, PM_REMOVE))
		{
			if (m.hwnd)
			{
				save(m.hwnd, m.message, m.wParam, m.lParam);
				++captured;
			}
		}
	}
	bool hasPreviewInput() const
	{
		if (!frozen)
			return false;
		for (unsigned i = 0; i < inputs.size(); ++i)
		{
			const Input &e = inputs[i];
			if (!previewable(e))
			{
				blockedMessage = e.message;
				return false;
			}
			if (e.message >= WM_MOUSEFIRST && e.message <= WM_MOUSELAST &&
			    (e.message != WM_MOUSEMOVE || (e.w & (MK_LBUTTON | MK_RBUTTON))))
				return true;
		}
		return false;
	}
	void previewBegin()
	{
		replaying = true;
	}
	void previewEnd()
	{
		replaying = false;
	}
	void redrawPreview()
	{
		if (window && IsWindow(window))
			RedrawWindow(window, NULL, NULL, RDW_INVALIDATE | RDW_ALLCHILDREN | RDW_UPDATENOW);
	}
	void dispatchPreviewInput()
	{
		std::vector<Input> events;
		events.swap(inputs);
		for (unsigned i = 0; i < events.size(); ++i)
		{
			const Input &e = events[i];
			if (!previewable(e))
			{
				inputs.insert(inputs.end(), events.begin() + i, events.end());
				break;
			}
			if (IsWindow(e.window))
			{
				ReplayScope scope(e.modifiers);
				SendMessage(e.window, e.message, e.w, e.l);
				++delivered;
			}
		}
	}
	static bool filter(HWND h, UINT m, WPARAM w, LPARAM l, bool engineRpc, LRESULT &result)
	{
		FrozenView *p = instance();
		if (!p || !p->frozen)
			return false;
		if (p->replaying && engineRpc)
		{
			// Even an updater's nested message pump must not load/quit the game while
			// the worker callback still owns its continuation and object identities.
			if (input(m))
			{
				Input e = {h, m, w, l, 0, 0};
				if (!previewable(e))
				{
					p->save(h, m, w, l);
					++p->captured;
					result = 0;
					return true;
				}
			}
			return false;
		}
		if (input(m))
		{
			if (replayState().active)
				p->modifiers = replayState().modifiers;
			p->save(h, m, w, l);
			++p->captured;
			result = 0;
			return true;
		}
		if (m == WM_PAINT)
		{
			ValidateRect(h, NULL);
			++p->paintBlocked;
			result = 0;
			return true;
		}
		if (m == WM_ERASEBKGND)
		{
			result = 1;
			return true;
		}
		if (m == WM_TIMER)
		{
			result = 0;
			return true;
		}
		// DefWindowProc would restore the window-class/system cursor here, notably
		// in exclusive fullscreen. Preserve the engine's cursor (or its intentional
		// NULL software-cursor handle) without calling the EXE on a changing world.
		// Safe engine-owned input frames still use the normal engine cursor handler.
		if (!engineRpc && m == WM_SETCURSOR && h == p->window && LOWORD(l) == HTCLIENT)
		{
			SetCursor(p->clientCursor);
			++p->cursorRestores;
			result = TRUE;
			return true;
		}
		if (!engineRpc)
		{
			result = DefWindowProc(h, m, w, l);
			return true;
		}
		return false; // Synchronous engine RPC owns the world, so engine callbacks are safe.
	}
	void end(bool replay)
	{
		collect();
		frozen = false;
		HWND target = window;
		window = NULL;
		// Let the EXE process input AFTER CvGame::update has unwound. A synchronous
		// load/quit handler here could destroy the world/runtime on this call stack.
		if (replay)
		{
			for (unsigned i = 0; i < inputs.size(); ++i)
			{
				const Input &e = inputs[i];
				if (IsWindow(e.window))
				{
					Input *p = new Input(e);
					p->token = nextToken();
					packets().insert(p);
					if (PostMessage(e.window, replayMessageId(), p->token, reinterpret_cast<LPARAM>(p)))
						++delivered;
					else
					{
						packets().erase(p);
						delete p;
					}
				}
			}
		}
		inputs.clear();
		++ends;
		instance() = NULL;
		if (target && IsWindow(target))
			RedrawWindow(target, NULL, NULL, RDW_INVALIDATE | RDW_ALLCHILDREN);
		releasedQpc = now();
	}
	static UINT replayMessageId()
	{
		static UINT id = RegisterWindowMessageA("C2C.WorldView.InputPublication.v1");
		return id;
	}
	static bool takeReplay(HWND window, WPARAM token, LPARAM pointer, Input &output)
	{
		Input *p = reinterpret_cast<Input *>(pointer);
		std::set<Input *>::iterator i = packets().find(p);
		if (i == packets().end() || p->token != token)
			return false;
		output = *p;
		packets().erase(i);
		delete p;
		return output.window == window;
	}
	class ReplayScope
	{
		ReplayState old;

	  public:
		explicit ReplayScope(BYTE modifiers) : old(replayState())
		{
			replayState().active = true;
			replayState().modifiers = modifiers;
		}
		~ReplayScope()
		{
			replayState() = old;
		}
	};
	static int replayModifier(int key)
	{
		const ReplayState &p = replayState();
		if (!p.active)
			return -1;
		return (p.modifiers & (key == VK_SHIFT ? 1 : key == VK_CONTROL ? 2 : 4)) ? 1 : 0;
	}
	static void cancelPending()
	{
		for (std::set<Input *>::iterator i = packets().begin(); i != packets().end(); ++i)
			delete *i;
		packets().clear();
	}
};
} // namespace WorldTurnView
