#include "ControllingLeafScheduler.hpp"
#include "NativeEvidenceJournal.hpp"
#include "PaperExternalGiniTree.hpp"
#include "Round174ParentCredit.hpp"
#include <iostream>
#include <limits>
#include <stdexcept>

using namespace ebrp;

namespace {
void check(bool condition, const char* name) {
    std::cout << name << ',' << (condition ? "PASS" : "FAIL") << '\n';
    if (!condition) throw std::runtime_error(name);
}
PaidIntervalLp proof(std::string id, long long call, double lo, double hi, double raw, double c=.70) {
    return {call, 0, call, id, "sha_" + id, lo, hi, c, raw, std::min(c,raw), true};
}
ControllingLeaf leaf(std::string id, double lo, double hi, double bound) {
    ControllingLeaf l;
    l.id=id; l.gamma_L=lo; l.gamma_U=hi; l.cutoff=.70; l.lower_bound=bound;
    return l;
}
}

int main() {
    constexpr double eps=1e-7;
    auto p=proof("I",1,0,.30,.20);
    auto l=proof("I.0",2,0,.15,.24);
    auto r=proof("I.1",3,.15,.30,.44);
    PaperLpResult a,b;
    a.terminal_valid=a.optimal=a.bound_available=true; a.lower_bound=.24;
    b=a; b.lower_bound=.44;
    const auto am=evaluateC6AdaptiveMassSplitDecision(.20,.70,a,b,.08,eps,false);
    check(am.valid && am.run_child_bound_target && std::fabs(am.adaptive_mass_score-.0224)<1e-12,
          "paid pair AM retains at .0224");
    double credit=0;
    check(paidCoverFloor(p,l,r,.20,credit) && credit==.24,"closed cover credits .24");
    for (int scenario=0;scenario<3;++scenario) {
        ControllingLeafScheduler s(eps);
        if (!s.addLeaf(leaf("I",0,.30,.20))) return 1;
        if (scenario && !s.addLeaf(leaf("J",.30,.55,scenario==1?.20:.30))) return 1;
        if (s.selectNextByBoundOnly().selected_leaf_id!="I") return 1;
        if (!s.mergeValidLowerBound("I",credit,"paid_complete_child_LP_cover")) return 1;
        const auto next=s.selectNextByBoundOnly().selected_leaf_id;
        const auto f=evaluateC6FrontierDecision(s.findLeaf(next)->lower_bound,
            scenario==0?std::vector<double>{}:std::vector<double>{s.findLeaf(next=="I"?"J":"I")->lower_bound},
            eps,scenario==2);
        if (scenario==0) check(next=="I" && !f.run_native_target && f.allow_child_lookahead &&
            s.globalLowerBound()==.24,"single retained I selects terminal at .24");
        if (scenario==1) check(next=="J" && f.run_native_target && f.native_bound_target==.24 &&
            s.globalLowerBound()==.20,"tied J goes first and gets NEXT=.24");
        if (scenario==2) check(next=="I" && !f.run_native_target && f.allow_child_lookahead &&
            s.globalLowerBound()==.24,"I remains weakest and used NEXT stays used");
    }
    auto c0=proof("I",4,0,.30,.20,.22);
    auto c1=proof("I.0",5,0,.15,.24,.22);
    auto c2=proof("I.1",6,.15,.30,.44,.22);
    check(paidCoverFloor(c0,c1,c2,.20,credit) && credit==.22,"cutoff complement caps both sides");
    check(paidCoverFloor(c0,c1,c2,.25,credit) && credit==.25,"preexisting regional proof survives smaller cutoff");
    check(l.upper==r.lower && l.lower<=.15 && .15<=l.upper && r.lower<=.15 && .15<=r.upper,
          "true G on divider is covered by both closed children");
    auto changed=r; changed.lower=std::nextafter(r.lower,1.);
    check(!paidCoverFloor(p,l,changed,.20,credit),"one ULP gap rejects the pair");
    changed=r; changed.valid=false;
    check(!paidCoverFloor(p,l,changed,.20,credit),"missing timeout or UNKNOWN side leaves parent authoritative");
    changed=r; changed.call=l.call;
    check(!paidCoverFloor(p,l,changed,.20,credit),"one return cannot support two sides");
    check(currentPaidLp(l,l.leaf,l.lower,l.upper,.70,0,l.generation,l.model_sha) &&
          !currentPaidLp(l,l.leaf,l.lower,l.upper,.69,1,l.generation,l.model_sha) &&
          !currentPaidLp(l,l.leaf,l.lower,l.upper,.70,0,l.generation,"different_model"),
          "epoch cutoff or model changes invalidate cached pair");
    ControllingLeafScheduler revoked(eps);
    if (!revoked.addLeaf(leaf("I",0,.70,.24)) || !revoked.abandonNativeSources(.90,.70)) return 1;
    check(revoked.globalLowerBound()==0 && !revoked.everyRelevantLeafClosed() &&
          revoked.selectNextByBoundOnly().selected_leaf_id=="R133_FULL_DOMAIN_OPEN",
          "source rejection restores full open zero-floor obligation");
    ControllingLeafScheduler closed(eps);
    closed.addLeaf(leaf("empty",0,.30,.20));
    closed.addLeaf(leaf("open",.30,.70,.24));
    closed.setStatus("empty",ControllingLeafStatus::Empty,"qualified_infeasible");
    const auto pieces=nativeEvidenceCover(closed.leaves());
    check(pieces.size()==2 && pieces.front().lower==.70 && closed.globalLowerBound()==.24,
          "empty sibling contributes cutoff complement and is unschedulable");
}
