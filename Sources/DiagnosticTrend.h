#pragma once
namespace Diagnostics {
struct Trend {
    int history[32],count,next,median,remaining;
    bool observe(int elapsed){
        int sorted[32];
        for(int i=0;i<count;++i){
            int j=i;
            while(j && sorted[j-1]>history[i]){sorted[j]=sorted[j-1];--j;}
            sorted[j]=history[i];
        }
        median=count ? sorted[count/2] : 0;
        if(count && !(count%2))median=sorted[count/2-1]+(median-sorted[count/2-1])/2;
        bool slow=count>=4 && elapsed>2LL*median && elapsed>median+500LL;
        history[next]=elapsed;
        next=(next+1)%32;
        if(count<32)++count;
        if(remaining)--remaining;
        else if(slow)remaining=3;
        return slow;
    }
};
}
