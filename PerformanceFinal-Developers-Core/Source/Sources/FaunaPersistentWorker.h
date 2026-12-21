#pragma once
#include <windows.h>
#include <process.h>

// Single producer/main thread, single sleeping worker, one in-flight packet.
// Kernel inputs/outputs are published by Win32 events, never by polling bools.
// Call shutdown on the main thread before game teardown; never join in DllMain.
class FaunaPersistentWorker
{
public:
    typedef unsigned (__stdcall *Task)(void*);
    FaunaPersistentWorker() : thread_(NULL), work_(NULL), done_(NULL), stop_(NULL),
        task_(NULL), context_(NULL), pending_(false) {}
    bool submit(Task task, void* context, bool& created)
    {
        created = false;
        if (pending_ || !task) return false;
        if (!thread_)
        {
            work_ = CreateEvent(NULL, FALSE, FALSE, NULL);
            done_ = CreateEvent(NULL, TRUE, TRUE, NULL);
            stop_ = CreateEvent(NULL, TRUE, FALSE, NULL);
            if (!work_ || !done_ || !stop_) { close(); return false; }
            thread_ = reinterpret_cast<HANDLE>(_beginthreadex(NULL, 0, loop, this, 0, NULL));
            if (!thread_) { close(); return false; }
            created = true;
        }
        task_ = task; context_ = context;
        ResetEvent(done_);
        pending_ = true;
        if (SetEvent(work_)) return true;
        pending_ = false;
        SetEvent(done_);
        return false;
    }
    bool ready() const { return !pending_ || WaitForSingleObject(done_, 0) == WAIT_OBJECT_0; }
    void wait()
    {
        if (pending_) { WaitForSingleObject(done_, INFINITE); pending_ = false; }
    }
    void shutdown()
    {
        if (thread_)
        {
            wait();
            SetEvent(stop_);
            WaitForSingleObject(thread_, INFINITE);
        }
        close(); task_ = NULL; context_ = NULL;
    }
private:
    HANDLE thread_, work_, done_, stop_;
    Task task_;
    void* context_;
    bool pending_; // Main-thread only; the worker reads no main-thread flag.
    static unsigned __stdcall loop(void* context)
    {
        FaunaPersistentWorker& self = *static_cast<FaunaPersistentWorker*>(context);
        HANDLE signals[2] = { self.stop_, self.work_ };
        while (WaitForMultipleObjects(2, signals, FALSE, INFINITE) == WAIT_OBJECT_0 + 1)
        {
            self.task_(self.context_);
            SetEvent(self.done_);
        }
        return 0;
    }
    void close()
    {
        if (thread_) CloseHandle(thread_);
        if (work_) CloseHandle(work_);
        if (done_) CloseHandle(done_);
        if (stop_) CloseHandle(stop_);
        thread_ = work_ = done_ = stop_ = NULL;
        pending_ = false;
    }
    FaunaPersistentWorker(const FaunaPersistentWorker&);
    FaunaPersistentWorker& operator=(const FaunaPersistentWorker&);
};
