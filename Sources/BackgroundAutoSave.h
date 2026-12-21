#pragma once
namespace BackgroundAutoSave {
    bool useV5Format();
    void request(bool initial=false);
    void requestFile(const char* filename);
    void poll();
    void shutdown();
}
