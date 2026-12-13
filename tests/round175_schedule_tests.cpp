#include "Round175Schedule.hpp"
#include "Round175Epoch.hpp"
#include "PaperExternalGiniTree.hpp"
#include <iostream>
#include <chrono>
#include <stdexcept>

using namespace ebrp;
using namespace ebrp::r175;

int main() {
    auto test=[](bool ok,const char* message) {
        std::cout<<message<<','<<(ok ? "PASS" : "FAIL")<<'\n';
        if (!ok) throw std::runtime_error(message);
    };
    const double eps=1e-7;
    test(rootOnly(schedule("flat")) && rootOnly(schedule("root")) &&
        !rootOnly(schedule("off")) && !rootOnly(schedule("n")),
        "the matched and historical root arms suppress interval growth");
    ControllingLeafScheduler q(eps);
    auto add=[&](const char* id,double a,double b,double floor) {
        ControllingLeaf l;
        l.id=id; l.gamma_L=a; l.gamma_U=b; l.lower_bound=floor; l.cutoff=.70;
        if (!q.addLeaf(l)) throw std::runtime_error("add");
    };
    add("L0.0.0",0,.1,.42);
    add("L0.0.1",.1,.2,.20);
    add("L0.1",.2,.3,.30);
    research().mode=Schedule::recursive;
    BuildPhase phase(research().mode);
    test(phase.building && phase.next(q)=="L0.0.0","DFS left branch precedes weaker sibling during construction");
    phase.terminal.insert("L0.0.0");
    test(phase.next(q)=="L0.0.1","DFS right child precedes right subtree");
    test(q.leaves().size()==3 && q.globalLowerBound()==.20 && !q.everyRelevantLeafClosed(),
        "partial construction still has the full open proof cover");
    phase.terminal.insert("L0.0.1");
    phase.terminal.insert("L0.1");
    test(phase.next(q).empty() && q.globalLowerBound()==.20,"all terminal pieces stay in the authoritative cover");
    phase.building=false;
    test(phase.frozen() && q.selectNextByBoundOnly().selected_leaf_id=="L0.0.1","frozen leaves use weakest selection");
    test(q.tightenVerifiedCutoff(.39) && phase.frozen(),"cutoff change cannot regrow D");
    BuildPhase interrupted(Schedule::recursive);
    test(interrupted.next(q)=="L0.0.1" && !interrupted.frozen(),
        "construction skips the now prunable piece without dropping proof coverage");
    Milestones m;
    test(!permitNext(Schedule::without_next,true,m,.30,eps),"N declines strict NEXT");
    const auto ordinary=evaluateC6FrontierDecision(.2,{.3},eps,false);
    test(ordinary.run_native_target && !permitNext(Schedule::am_first,true,m,.3,eps) &&
        permitNext(Schedule::am_first,false,m,.3,eps),"A defers only with eligible split");
    test(retainAm(4,4,0,0,true) && !retainAm(4,5,0,0,true) &&
        !retainAm(4,4,0,1,true) && !retainAm(4,4,0,0,false) && !retainAm(-1,-1,0,0,true),
        "A retention requires a current model, cutoff epoch and geometry");
    const bool may_probe=!retainAm(4,4,0,0,true);
    test(permitNext(Schedule::am_first,may_probe,m,.30,eps) &&
         !evaluateC6FrontierDecision(.30,{.40},eps,true).run_native_target,
         "A retires the tried pair, allows deferred NEXT once and then closes");
    test(evaluateC6FrontierDecision(.31,{.3},eps,true).requeue_without_native,
        "weaker sibling takes precedence after registration");
    test(permitNext(Schedule::repeat,false,m,.3,eps),"R initial target");
    m.earned(.3,.2,.3);
    test(!m.newTarget(.3,eps) && !m.newTarget(.3+.5*eps,eps) && m.newTarget(.35,eps),
        "R guards old plateau and permits strict progress");
    m.earned(.35,.3,.36);
    test(m.count==2 && m.newTarget(.4,eps) && !m.newTarget(.34,eps),
        "progress supports a third and never a lower target");
    m.earned(.4,.36,.36);
    test(!m.newTarget(.5,eps),"R no-progress return forces fallback");
    test(!evaluateC6FrontierDecision(.3,{.3},eps,false).run_native_target,
         "R no target on singleton plateau");
    std::array<FeasiblePoint,3> v={{{true,0,.2},{true,0,.24},{true,0,.44}}};
    test(noGain(v,.25,eps) && !noGain(v,.24,eps),"strict witness margin");
    v[2].ok=false;
    test(!noGain(v,.25,eps),"stale or missing second witness forces reoptimization");
    const auto dir=std::filesystem::current_path()/("r175_schedule_"+
        std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
    if (!std::filesystem::create_directory(dir)) throw std::runtime_error("unique test directory");
    const auto model=dir/"unit.lp",point=dir/"unit.csv";
    {std::ofstream f(model); f<<"Minimize\n obj: G + 0.5 x\nSubject To\n c1: - G + x <= 0.25\n"
        "Bounds\n 0 <= G <= 1\n 0 <= x <= 1\nBinaries\n x\nEnd\n";}
    {std::ofstream f(point); f<<"name,value\nG,0.25\nx,0.5\n";}
    auto sha=fileSha256(point);
    test(replay(model,point,sha,.5,eps).ok && !replay(model,point,sha,.51,eps).ok,
        "known primal and changed objective");
    {std::ofstream f(point); f<<"name,value\nG,0.25\nx,0.6\n";}
    test(!replay(model,point,sha,.55,eps).ok && !replay(model,point,fileSha256(point),.55,eps).ok,
        "hash mismatch and invalid inequality disable reuse");
}
