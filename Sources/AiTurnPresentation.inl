// Included once by CvGame.cpp.
namespace AiTurnPresentation
{
    // The engine owns the messages. Only batch the opportunity to present them.
    static bool majorEventPending = false;
    static DWORD firstEventTick = 0;

    void beginMessageBatch()
    {
        // A natural return to the EXE also presents a partial batch.
        majorEventPending = false;
    }

    void noteMajorEvent()
    {
        if (!majorEventPending)
        {
            firstEventTick = GetTickCount();
            majorEventPending = true;
        }
    }

    bool messageFrameDue()
    {
        const DWORD batchMs = 2000;
        return majorEventPending && GetTickCount() - firstEventTick >= batchMs;
    }
}
