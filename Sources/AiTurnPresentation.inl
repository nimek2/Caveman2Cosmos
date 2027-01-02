// Included once by CvGame.cpp.
namespace AiTurnPresentation
{
    __declspec(thread) bool MoveSelection::empty = false;

    MoveSelection::MoveSelection(bool sample) : previous(empty)
    {
        empty = false;
        if (!sample) return;

        // Retain no EXE pointers. A live selection can move or be removed,
        // so keep the normal lookups whenever there is one.
        CvDLLInterfaceIFaceBase* ui = gDLL->getInterfaceIFace();
        empty = !ui->getSelectionPlot() && !ui->getLengthSelectionList();
    }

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
