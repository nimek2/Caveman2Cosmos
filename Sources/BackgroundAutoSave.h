#pragma once
namespace BackgroundAutoSave {
    bool request(bool initial=false);
    void requestFile(const char* filename);
    void poll();
    void shutdown();
}
