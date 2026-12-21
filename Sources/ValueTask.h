#pragma once
#include <windows.h>
#include <process.h>
#include <cstdio>
#include <cstdlib>
#include <cassert>
// Owner submits stable, privately owned values; wait precedes publication/reuse.
class ValueTask
{
  public:
	struct Continuation
	{
		void (*run)(void *);
		void (*cancel)(void *);
		void *context;
		volatile LONG *accepted;
		Continuation() : run(NULL), cancel(NULL), context(NULL), accepted(NULL)
		{
		}
	};

  private:
	// Main builds one ordered value-only tail; NPC prefix completion retains
	// its independent fence. Seven cache clients can share the same worker.
	struct ContinuationChain
	{
		enum
		{
			CAPACITY = 8
		};
		Continuation items[CAPACITY];
		unsigned count;
		ContinuationChain() : count(0)
		{
		}
		void clear()
		{
			count = 0;
		}
	};
	HANDLE thread, wake, done;
	HANDLE tailDone;
	ContinuationChain tail;
	volatile LONG stopping;
	bool busy, persistent;
	void (*callback)(void *);
	void *context;
	ValueTask *next;
	unsigned created, submitted;
	static ValueTask *&first()
	{
		static ValueTask *head = NULL;
		return head;
	}
	static ContinuationChain &nextTail()
	{
		static ContinuationChain value;
		return value;
	}
	void joinTail()
	{
		if (tail.count)
		{
			for (unsigned i = 0; i < tail.count; ++i)
				if (tail.items[i].cancel)
					tail.items[i].cancel(tail.items[i].context);
			WaitForSingleObject(tailDone, INFINITE);
			tail.clear();
		}
	}
	static unsigned __stdcall entry(void *p)
	{
		ValueTask &t = *static_cast<ValueTask *>(p);
		if (t.persistent)
		{
			while (WaitForSingleObject(t.wake, INFINITE) == WAIT_OBJECT_0)
			{
				if (InterlockedCompareExchange(&t.stopping, 0, 0))
					break;
				t.callback(t.context);
				const ContinuationChain continuation = t.tail;
				// Original client can publish/reuse its own packet now. The
				// continuation owns DIFFERENT inputs and an independent fence.
				SetEvent(t.done);
				if (continuation.count)
				{
					for (unsigned i = 0; i < continuation.count; ++i)
						continuation.items[i].run(continuation.items[i].context);
					SetEvent(t.tailDone);
				}
			}
		}
		else
			t.callback(t.context);
		return 0;
	}
	ValueTask(const ValueTask &);
	ValueTask &operator=(const ValueTask &);

  public:
	ValueTask()
	    : thread(NULL), wake(NULL), done(NULL), tailDone(NULL), stopping(0), busy(false), persistent(false),
	      callback(NULL), context(NULL), next(first()), created(0), submitted(0)
	{
		first() = this;
	}
	// Game teardown explicitly joins before the DLL can unload. No waiting in
	// a static destructor under the Windows loader lock.
	~ValueTask()
	{
		assert(!thread && !busy);
		ValueTask **p = &first();
		while (*p && *p != this)
			p = &(*p)->next;
		if (*p)
			*p = next;
	}
	unsigned creations() const
	{
		return created;
	}
	unsigned submissions() const
	{
		return submitted;
	}
	bool complete() const
	{
		return !busy || (thread && WaitForSingleObject(persistent ? done : thread, 0) == WAIT_OBJECT_0);
	}
	bool idle() const
	{
		return !busy;
	}
	bool start(void (*f)(void *), void *p, bool inlineOnFailure = true, bool forcePersistent = false)
	{
		wait();
		joinTail();
		const char *option = getenv("C2C_MULTITASK_PERSISTENT");
		const bool keep = forcePersistent || !option || atoi(option) != 0;
		if (thread && keep != persistent)
			shutdown();
		ContinuationChain continuation = nextTail();
		nextTail().clear();
		callback = f;
		context = p;
		++submitted;
		if (!thread)
		{
			persistent = keep;
			if (persistent)
			{
				wake = CreateEvent(NULL, FALSE, FALSE, NULL);
				done = CreateEvent(NULL, TRUE, TRUE, NULL);
			}
			if (!persistent || (wake && done))
			{
				stopping = 0;
				thread = reinterpret_cast<HANDLE>(_beginthreadex(NULL, 0, entry, this, 0, NULL));
				if (thread)
					++created;
			}
			if (!thread)
			{
				if (wake)
					CloseHandle(wake);
				if (done)
					CloseHandle(done);
				wake = done = NULL;
				if (inlineOnFailure)
					callback(context);
				callback = NULL;
				context = NULL;
				return false;
			}
		}
		if (keep && continuation.count)
		{
			if (!tailDone)
				tailDone = CreateEvent(NULL, TRUE, TRUE, NULL);
			if (tailDone)
			{
				tail = continuation;
				ResetEvent(tailDone);
				for (unsigned i = 0; i < tail.count; ++i)
					if (tail.items[i].accepted)
						InterlockedExchange(tail.items[i].accepted, 1);
			}
		}
		busy = true;
		if (persistent)
		{
			ResetEvent(done);
			SetEvent(wake);
		}
		return true;
	}
	void wait()
	{
		if (!busy)
			return;
		WaitForSingleObject(persistent ? done : thread, INFINITE);
		busy = false;
		if (!persistent)
		{
			CloseHandle(thread);
			thread = NULL;
		}
		callback = NULL;
		context = NULL;
	}
	void shutdown()
	{
		wait();
		joinTail();
		if (thread)
		{
			InterlockedExchange(&stopping, 1);
			SetEvent(wake);
			WaitForSingleObject(thread, INFINITE);
			CloseHandle(thread);
			thread = NULL;
		}
		if (wake)
			CloseHandle(wake);
		if (done)
			CloseHandle(done);
		wake = done = NULL;
		stopping = 0;
		if (tailDone)
			CloseHandle(tailDone);
		tailDone = NULL;
	}
	static void armNextContinuation(const Continuation &value)
	{
		assert(value.run && nextTail().count < ContinuationChain::CAPACITY);
		if (value.run && nextTail().count < ContinuationChain::CAPACITY)
			nextTail().items[nextTail().count++] = value;
	}
	static void disarmNextContinuation()
	{
		nextTail().clear();
	}
	static void finishContinuations()
	{
		for (ValueTask *p = first(); p; p = p->next)
			p->joinTail();
	}
	static bool allIdle()
	{
		for (ValueTask *p = first(); p; p = p->next)
			if (!p->idle())
				return false;
		return true;
	}
	static void shutdownAll()
	{
		for (ValueTask *p = first(); p; p = p->next)
			p->shutdown();
	}
};
namespace ValueTaskMetrics
{
inline __int64 now()
{
	LARGE_INTEGER q;
	QueryPerformanceCounter(&q);
	return q.QuadPart;
}
inline int setting(const char *name)
{
	const char *p = getenv(name);
	return p ? atoi(p) : 0;
}
// Called on the main thread only, outside all timed worker callbacks.
inline void record(const char *domain, int mode, unsigned count, __int64 capture, __int64 compute, __int64 publish,
                   bool launched)
{
	const char *path = getenv("C2C_VALUE_TASK_LOG");
	if (!path || !*path)
		return;
	FILE *f = fopen(path, "a");
	if (!f)
		return;
	LARGE_INTEGER hz;
	QueryPerformanceFrequency(&hz);
	fprintf(f, "%s\t%d\t%u\t%.6f\t%.6f\t%.6f\t%d\n", domain, mode, count, 1000.0 * capture / hz.QuadPart,
	        1000.0 * compute / hz.QuadPart, 1000.0 * publish / hz.QuadPart, launched ? 1 : 0);
	fclose(f);
}
} // namespace ValueTaskMetrics
