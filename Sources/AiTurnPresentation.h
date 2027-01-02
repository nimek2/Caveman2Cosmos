#pragma once
namespace AiTurnPresentation
{
    // Only for HUD invalidation during one synchronous AI movement pass.
    class MoveSelection
    {
    public:
        explicit MoveSelection(bool sample);
        ~MoveSelection() { empty = previous; }
        static bool knownEmpty() { return empty; }
    private:
        const bool previous;
        static __declspec(thread) bool empty;
    };

    void beginMessageBatch();
    void noteMajorEvent();
    bool messageFrameDue();
}
