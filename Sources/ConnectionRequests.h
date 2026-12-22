#pragma once
#include <vector>
class CvPlot;
class CvUnitAI;
struct PathWorkBudget;
namespace ConnectionRequests {
    struct Request {
        int source,target;
        Request(int a,int b):source(a),target(b){}
    };
    struct ResourceJob {
        int resource, work, builds;
        ResourceJob(int r, int w, int b) : resource(r), work(w), builds(b) {}
        bool operator<(const ResourceJob& other) const {
            return builds != other.builds ? builds < other.builds : resource > other.resource;
        }
    };
    const std::vector<ResourceJob>& resourceJobs(int owner);
    bool resourceClaimed(int owner, int resource);
    void claimResource(int owner, const ResourceJob& job, int group);
    void reset();
    void invalidate();
    void publishForts(int owner);
    void fortSiteChanged(int oldOwner, const CvPlot* site);
    void fortRoadChanged(const CvPlot* road);
    struct FortSiteChange {
        const CvPlot* plot;
        int owner;
        bool wasSite;
        explicit FortSiteChange(const CvPlot* site);
        ~FortSiteChange();
    private:
        FortSiteChange(const FortSiteChange&);
        FortSiteChange& operator=(const FortSiteChange&);
    };
    // One persistent request per producer. Publication can refresh without
    // choosing its target or running the native road search again.
    std::vector<Request> candidates(const CvUnitAI& worker);
    bool needed(int owner,const CvPlot* source,const CvPlot* target);
    bool active(int owner,const CvPlot* source,const CvPlot* target);
    bool canWork(CvUnitAI& worker,const CvPlot* source,const CvPlot* target,int flags, PathWorkBudget* budget = NULL);
    bool probeWorker(CvUnitAI& worker, const CvPlot* source, const CvPlot* target, int flags, PathWorkBudget& budget, int* gap = NULL);
    void claim(CvUnitAI& worker,const CvPlot* source,const CvPlot* target, int gap = -1);
    void routeMissionEnded(int owner,int map,int group,int x,int y);
    bool cityJobFinished(int owner,int map,int group,int x,int y);
#ifdef C2C_PERFORMANCE_PORT_TEST
    bool exerciseForBenchmark();
#endif
    void trace(const char* event,int owner,int unit,const Request& request);
}
