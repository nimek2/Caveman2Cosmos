#pragma once
namespace Diagnostics {
// Unsigned differences survive the 49.7-day GetTickCount rollover.
// Limit dump creation to one incident (three stacks) per session.
struct Watch {
    unsigned attempts,last;
    bool due(unsigned now,bool active,unsigned heartbeat){
        // The simulator can publish a newer timestamp between our two reads.
        if(!active || attempts==3 || now-heartbeat<30000U || now-heartbeat>0x7fffffffU)return false;
        if(attempts && now-last<5000U)return false;
        last=now;
        ++attempts;
        return true;
    }
};
}
