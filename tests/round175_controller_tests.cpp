#include "Round175Frontier.hpp"
#include "PaperExternalGiniTree.hpp"
#include <iostream>
#include <sstream>
#include <stdexcept>

using namespace ebrp;

int main() {
    auto test = [](bool ok, const char* name) {
        std::cout << name << ',' << (ok ? "PASS" : "FAIL") << '\n';
        if (!ok) throw std::runtime_error(name);
    };
    constexpr double eps = 1e-7;
    ControllingLeafScheduler q(eps);
    auto add = [&](const char* id, double a, double b, double bound) {
        ControllingLeaf l;
        l.id = id; l.gamma_L = a; l.gamma_U = b; l.lower_bound = bound; l.cutoff = .7;
        if (!q.addLeaf(l)) throw std::runtime_error("add");
    };
    add("I",0,.15,.20); add("J",.15,.30,.20);
    auto f = observeFrontier(q,"I",.70,false);
    test(f.active==.20 && f.other==.20 && std::isinf(f.higher) && std::isinf(f.next) &&
         !evaluateC6FrontierDecision(.2,{.2},eps,false).run_native_target,"tie without higher");
    test(q.selectNextByBoundOnly().selected_leaf_id=="I" && q.selectNextByBoundOnly().selected_leaf_id=="J" &&
         q.selectNextByBoundOnly().selected_leaf_id=="I","endpoint tie rotation and reentry");
    add("K",.30,.70,.38);
    f = observeFrontier(q,"I",.70,false);
    test(f.other==.20 && f.next==.38 && evaluateC6FrontierDecision(.20,{.20,.38},eps,false).native_bound_target==.38,
         "third leaf supplies strict NEXT");
    test(q.mergeValidLowerBound("I",.24,"synthetic_pair"),"earned registration");
    f = observeFrontier(q,"I",.70,false);
    test(f.active==.24 && f.complete==.20 && f.higher==.38 && std::isinf(f.next) &&
         evaluateC6FrontierDecision(.24,{.20,.38},eps,true).requeue_without_native,
         "weaker precedes spent and unspent NEXT");
    test(q.selectNextByBoundOnly().selected_leaf_id=="J" && observeFrontier(q,"J",.70,false).next==.24,
         "switch to J with nearer competitor");
    test(q.tightenVerifiedCutoff(.35) && std::isinf(observeFrontier(q,"J",.35,true).next) &&
         std::isinf(observeFrontier(q,"I",.35,false).higher),"tighter cutoff excludes K and preserves spent bit");
    test(!q.setStatus("I",ControllingLeafStatus::Fathomed,"unearned"),
         "fathom rejected before reaching cutoff");
    test(q.mergeValidLowerBound("I",.35,"synthetic_cutoff_reached") &&
         q.setStatus("I",ControllingLeafStatus::Fathomed,"synthetic_proof") &&
         std::isinf(observeFrontier(q,"J",.35,false).other),"pruned sibling excluded");
    std::ostringstream log;
    writeFrontier(log,observeFrontier(q,"J",.35,false));
    test(log.str().find("\"other_min\":null")!=std::string::npos &&
         log.str().find("\"eligible_next\":null")!=std::string::npos,"nullable trace");
    test(!ControllingLeafScheduler::planLaunch(10,0,6).launch_allowed && q.globalLowerBound()==.20,
         "deadline preserves unresolved parent");
    // Feed the production callback gate a synthetic stream spanning several node counts.
    int crossed=-1;
    for (int node : {0,1,7,12}) {
        if (qualifiedCrossing(true,node!=1,node==0?.212:node==7?.239:.24,eps,.24)) {
            crossed=node;
            break;
        }
    }
    test(crossed==12 && !qualifiedCrossing(false,true,.25,eps,.24),
         "crossing after nodes and rejected observation");
    PaperLpResult l,r;
    l.terminal_valid=l.optimal=l.bound_available=true;
    l.lower_bound=.20; r=l; r.lower_bound=.52;
    test(evaluateC6AdaptiveMassSplitDecision(.20,.70,l,r,.08,eps,false).launch_exact_closure,
         "no strict gain");
    l.lower_bound=.49;
    test(evaluateC6AdaptiveMassSplitDecision(.20,.70,l,r,.08,eps,false).split_immediately,
         "two finite AM split");
    r.optimal=r.bound_available=false; r.infeasible=true;
    test(evaluateC6AdaptiveMassSplitDecision(.20,.70,l,r,.08,eps,false).child_infeasibility_trigger,
         "logical split");
}
