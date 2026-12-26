// Only the simulation owner submits work. A packet owns all storage until
// join; workers never call Python, GC, the random generator or DLL interfaces.
#include <process.h>
namespace Multitask
{
    struct Batch
    {
        virtual void run(int index, int slot) = 0;
        virtual ~Batch() {}
    };

    class Pool
    {
        struct Worker
        {
            Pool* pool;
            HANDLE thread, wake, done;
        };
    public:
        enum { LIMIT = 6 };
    private:
        Worker workers[LIMIT];
        int count, used, size;
        volatile LONG next, failed;
        Batch* batch;
        bool initialized;

        volatile LONG workerJobs, ownerJobs;
        void drain(int slot)
        {
            try
            {
                for (;;)
                {
                    const int id = InterlockedIncrement(&next);
                    if (id >= size) break;
                    batch->run(id, slot);
#ifdef C2C_PERFORMANCE_PORT_TEST
                    if (logPath) InterlockedIncrement(slot == LIMIT ? &ownerJobs : &workerJobs);
#endif
                }
            }
            catch (...) { InterlockedExchange(&failed, 1); }
        }

        static unsigned __stdcall entry(void* context)
        {
            Worker& w = *static_cast<Worker*>(context);
            while (WaitForSingleObject(w.wake, INFINITE) == WAIT_OBJECT_0)
            {
                if (!w.pool->batch) break;
                w.pool->drain((int)(&w - w.pool->workers));
                SetEvent(w.done);
            }
            return 0;
        }

        void initialize()
        {
            initialized = true;
            DWORD_PTR available = 1, system = 0;
            GetProcessAffinityMask(GetCurrentProcess(), &available, &system);
            int slots = 0;
            for (; available; available &= available-1) ++slots;
            while (count < LIMIT && count + 1 < slots)
            {
                Worker& w = workers[count];
                w.pool = this;
                w.wake = CreateEvent(NULL, FALSE, FALSE, NULL);
                w.done = CreateEvent(NULL, FALSE, FALSE, NULL);
                w.thread = w.wake && w.done ? reinterpret_cast<HANDLE>(
                    _beginthreadex(NULL, 0, entry, &w, 0, NULL)) : NULL;
                if (!w.thread)
                {
                    if (w.wake) CloseHandle(w.wake);
                    if (w.done) CloseHandle(w.done);
                    break;
                }
                ++count;
            }
        }
    public:
        Pool() : count(0), used(0), size(0), next(-1), failed(0), batch(NULL), initialized(false) {}
        int completed(bool owner) { return InterlockedExchange(owner ? &ownerJobs : &workerJobs, 0); }
        bool busy() const { return batch != NULL; }
        bool submit(Batch& packet, int jobs)
        {
            if (busy() || !jobs) return false;
            if (!initialized) initialize();
            size = jobs;
            next = -1;
            failed = 0;
            batch = &packet;
            used = std::min(count, jobs);
            for (int i = 0; i < used; ++i) SetEvent(workers[i].wake);
            return true;
        }
        bool join()
        {
            if (!busy()) return false;
            drain(LIMIT);
            for (int i = 0; i < used; ++i) WaitForSingleObject(workers[i].done, INFINITE);
            batch = NULL;
            return failed == 0;
        }
        void shutdown()
        {
            join();
            for (int i = 0; i < count; ++i)
            {
                Worker& w = workers[i];
                SetEvent(w.wake);
                WaitForSingleObject(w.thread, INFINITE);
                CloseHandle(w.thread);
                CloseHandle(w.done);
                CloseHandle(w.wake);
            }
            count = 0;
            initialized = false;
        }
    };
    static Pool pool;
}
