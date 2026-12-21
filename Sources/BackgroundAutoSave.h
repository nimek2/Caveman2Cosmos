#pragma once
namespace BackgroundAutoSave {
    bool useV5Format();
    void noteFormat(int version);
    void request(bool initial=false);
    void requestFile(const char* filename);
    void poll();
    void shutdown();
}
