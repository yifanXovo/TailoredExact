#pragma once
#include "Round175Frontier.hpp"
#include <set>
#include <stdexcept>
#include <string>

namespace ebrp::r175 {

enum class Schedule { original, root, flat, without_next, am_first, recursive, repeat };
struct Research {
    Schedule mode = Schedule::original;
    bool epoch_reuse = false;
};
inline Research& research() { static Research flags; return flags; }
inline Schedule schedule(const std::string& s) {
    if (s=="off") return Schedule::original;
    if (s=="root") return Schedule::root;
    if (s=="flat") return Schedule::flat;
    if (s=="n") return Schedule::without_next;
    if (s=="a") return Schedule::am_first;
    if (s=="d") return Schedule::recursive;
    if (s=="r") return Schedule::repeat;
    throw std::invalid_argument("Round175 schedule off|root|flat|n|a|d|r required");
}

inline bool rootOnly(Schedule mode) {
    return mode==Schedule::root || mode==Schedule::flat;
}
inline bool retainAm(long long decision,long long generation,long long epoch,
                     long long current,bool sameEndpoints) {
    return decision>=0 && decision==generation && epoch==current && sameEndpoints;
}

// Successful returns belong to the physical leaf across cutoff generations.
struct Milestones {
    int count = 0;
    double last = -INFINITY, progress = 0;
    void earned(double target,double before,double after) {
        last=target;
        progress=after-before;
        ++count;
    }
    bool newTarget(double value,double eps) const {
        return !count || (progress>0 && value>last+eps);
    }
};
inline bool permitNext(Schedule schedule,bool can_probe,const Milestones& history,
                       double target,double eps) {
    switch (schedule) {
    case Schedule::without_next: return false;
    case Schedule::am_first: return !can_probe;
    case Schedule::repeat: return history.newTarget(target,eps);
    default: return true;
    }
}

// Left-to-right depth first over unreplaced leaves. The partition has dyadic
// identifiers L0, L0.0, L0.1 etc. Skip only dead or already finalized pieces.
struct BuildPhase {
    bool building = false;
    std::set<std::string> terminal;
    explicit BuildPhase(Schedule m) : building(m==Schedule::recursive) {}
    std::string next(const ControllingLeafScheduler& q) const {
        std::string best;
        for (const auto& l:q.leaves()) {
            if (!liveCompetitor(l,q.certificateTolerance()) || terminal.count(l.id)) continue;
            if (best.empty() || l.id<best) best=l.id;
        }
        return best;
    }
    bool frozen() const {
        return research().mode==Schedule::recursive && !building;
    }
};

} // namespace ebrp::r175
