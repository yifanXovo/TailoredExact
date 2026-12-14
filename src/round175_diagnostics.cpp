// Stage II only. Every query begins with the VD-P writer and an empty environment.
#include "CanonicalCompactModel.hpp"
#include "FileSha256.hpp"
#include "PaperK1AmSf.hpp"
#include "Parser.hpp"
#include "Round127Research.hpp"
#include "Round175Cuts.hpp"
#include <gurobi_c.h>
#include <iostream>
#include <sstream>

namespace {
using namespace ebrp;
using namespace ebrp::r175;
using Point = std::map<std::string,double>;
using Path = std::filesystem::path;
using Clock = std::chrono::steady_clock;

void require(bool ok,const std::string& reason) { if (!ok) throw std::runtime_error(reason); }
void check(int code) { require(!code,"Gurobi API code "+std::to_string(code)); }

struct Native {
    GRBenv* env=nullptr;
    GRBmodel* model=nullptr;
    ~Native() { if (model) GRBfreemodel(model); if (env) GRBfreeenv(env); }
    int integer(const char* key) const {
        int v=-1;
        check(GRBgetintattr(model,key,&v));
        return v;
    }
    double real(const char* key) const {
        double v=0;
        check(GRBgetdblattr(model,key,&v));
        return v;
    }
    std::string name(int i) const {
        char* s=nullptr;
        check(GRBgetstrattrelement(model,"VarName",i,&s));
        return s;
    }
    void open(const Path& path,const Point* fix,bool resolve_ambiguity) {
        check(GRBemptyenv(&env));
        check(GRBsetintparam(env,"OutputFlag",0));
        check(GRBstartenv(env));
        check(GRBsetintparam(env,"Threads",1));
        check(GRBreadmodel(env,path.string().c_str(),&model));
        GRBenv* e=GRBgetenv(model);
        check(GRBsetintparam(e,"LogToConsole",0));
        check(GRBsetstrparam(e,"LogFile",(path.string()+".log").c_str()));
        check(GRBsetintparam(e,"OutputFlag",1));
        for (const auto& [k,v]:std::map<std::string,int>{{"Seed",0},{"Threads",1},{"Presolve",-1},
                  {"MIPFocus",0},{"Cuts",-1},{"DualReductions",resolve_ambiguity ? 0 : 1},{"Method",-1}}) {
            check(GRBsetintparam(e,k.c_str(),v));
            int actual=0;
            check(GRBgetintparam(e,k.c_str(),&actual));
            require(actual==v,"parameter "+k);
        }
        for (const auto& [k,v]:std::map<std::string,double>{{"MIPGap",0},{"MIPGapAbs",0},
                  {"IntFeasTol",1e-5},{"FeasibilityTol",1e-6},{"OptimalityTol",1e-6}}) {
            check(GRBsetdblparam(e,k.c_str(),v));
            double actual=0;
            check(GRBgetdblparam(e,k.c_str(),&actual));
            require(actual==v,"parameter "+k);
        }
        const int n=integer("NumVars");
        std::vector<char> types(n,GRB_CONTINUOUS);
        check(GRBsetcharattrarray(model,"VType",0,n,types.data()));
        if (fix) {
            require(fix->size()==static_cast<std::size_t>(n),"fixed point size");
            for (int j=0;j<n;++j) {
                const std::string col=name(j);
                if (col.rfind("h_",0)==0) continue;
                double unit=1;
                check(GRBaddconstr(model,1,&j,&unit,GRB_EQUAL,fix->at(col),nullptr));
            }
        }
        check(GRBupdatemodel(model));
        require(integer("IsMIP")==0 && integer("NumStart")==0,"LP isolation");
    }
    Point vector(const Path& path) const {
        Point p;
        const int n=integer("NumVars");
        std::vector<double> x(n);
        check(GRBgetdblattrarray(model,"X",0,n,x.data()));
        std::ofstream out(path);
        out<<"name,value\n"<<std::setprecision(17);
        for (int i=0;i<n;++i) {
            const auto s=name(i);
            require(p.emplace(s,x[i]).second && std::isfinite(x[i]),"invalid primal");
            out<<s<<','<<x[i]<<'\n';
        }
        out.close();
        require(out.good(),"vector persistence");
        return p;
    }
};

struct Query {
    std::string id,sha;
    double lo=0,hi=0,c=0;
};
struct Result {
    int status=0;
    double value=0;
    Point x;
    bool verify=false;
};
struct Batch {
    Clock::time_point tick;
    Path output;
    Instance instance;
    SolveOptions opt;
    double deadline;
    bool dry;
    std::ofstream log;
    int calls=0;
    bool room() const { return dry || elapsed(tick)<deadline-.25; }
    Result run(const Query& q,const std::string& policy,const Result* base,
               bool repeat=false,bool ambiguity=false) {
        const bool fix=policy=="fixG";
        const auto key=q.id+"_"+policy+(repeat?"_check":"");
        const auto file=output/(key+".lp");
        cuts()={policy.find('G')!=std::string::npos,policy.find('Q')!=std::string::npos,
                policy.find('J')!=std::string::npos,policy=="trim",policy=="Jfull"};
        CanonicalCompactModelSpec spec;
        spec.strengthened=spec.interval_restricted=spec.add_verified_incumbent_row=true;
        spec.gamma_L=q.lo;
        spec.gamma_U=q.hi;
        spec.verified_incumbent=q.c;
        spec.station_state_formulation="vd-p";
        spec.round51_subset_duration_big_m="off";
        auto t=Clock::now();
        const auto a=writeCanonicalCompactModel(instance,opt,file,spec);
        const double build=elapsed(t);
        require(a.written && a.row_signature==a.sha256,"writer "+a.failure_reason);
        if (policy=="C" && q.sha!="-") require(a.sha256==q.sha,"mother hash "+q.id+" "+a.sha256);
        if (dry) {
            Native validator;
            validator.open(file,nullptr,false);
            log<<key<<','<<a.sha256<<','<<a.rows<<','<<a.columns<<','<<a.nonzeros<<','<<build<<std::endl;
            return {};
        }
        Native api;
        t=Clock::now();
        api.open(file,fix ? &base->x : nullptr,ambiguity);
        const double loading=elapsed(t);
        const double remain=deadline-elapsed(tick);
        if (remain<.05) return {};
        auto* e=GRBgetenv(api.model);
        check(GRBsetdblparam(e,"TimeLimit",remain));
        double limit=0;
        check(GRBgetdblparam(e,"TimeLimit",&limit));
        require(limit==remain,"time limit");
        const int fp=api.integer("Fingerprint");
        const double at=elapsed(tick);
        std::cout<<"Optimize "<<++calls<<' '<<key<<" t="<<at<<" limit="<<limit<<std::endl;
        const int rc=GRBoptimize(api.model);
        const double stop=elapsed(tick);
        Result result;
        auto& r=result;
        r.status=api.integer("Status");
        log<<calls<<','<<key<<','<<q.id<<','<<policy<<','<<repeat<<','<<q.lo<<','<<q.hi<<','<<q.c
           <<','<<a.sha256<<','<<fp<<','<<api.integer("NumVars")<<','<<api.integer("NumConstrs")
           <<','<<api.integer("NumNZs")<<','<<build<<','<<loading<<','<<at<<','<<limit<<','<<stop
           <<','<<rc<<','<<r.status<<','<<api.integer("SolCount")<<','<<api.real("Work")
           <<','<<api.real("Runtime")<<','<<api.real("IterCount")<<','<<api.real("NodeCount")
           <<','<<!ambiguity<<",1,0,-1,-1,0,-1,0,0,1e-6,1e-6,1e-5,0,0";
        if (!rc && r.status==GRB_OPTIMAL) {
            const auto path=output/(key+".csv");
            r.x=api.vector(path);
            r.value=api.real("ObjVal");
            log<<','<<fileSha256(path)<<','<<r.value;
            for (const auto* attr:{"ConstrVio","BoundVio","DualVio","ComplVio"}) {
                const double v=api.real(attr);
                log<<','<<v;
                if (v>=5e-7) r.verify=true;
            }
            if (base && std::abs(r.value-base->value)>1e-7*std::max(1.,std::abs(base->value))) r.verify=true;
        } else {
            log<<",,,,,,";
            r.verify=true;
        }
        log<<std::endl;
        require(log.good() && rc==0,"Optimize or persistence failure");
        return result;
    }
};

std::string arg(int argc,char** argv,const std::string& key) {
    for (int i=1;i+1<argc;i+=2) if (key==argv[i]) return argv[i+1];
    throw std::invalid_argument("missing argument "+key);
}
}

int main(int argc,char** argv) try {
    const auto tick=Clock::now();
    auto value=[&](const std::string& name){return arg(argc,argv,"--"+name);};
    const bool dry=value("export-only")=="yes";
    const double deadline=std::stod(value("time-limit"));
    require(deadline+6==std::stod(value("process-wall-time-limit")) &&
            value("process-shutdown-margin")=="6","deadline");
    const Path dest=value("directory");
    std::filesystem::create_directories(dest);
    require(!std::filesystem::exists(dest/"queries.csv"),"existing run");
    auto in=parseInstanceFile(value("input"),std::stod(value("T")),60,60);
    SolveOptions opt;
    configurePaperK1AmSfOverrides(opt);
    opt.round98_state_service="m-binary";
    round127().mode="ms2";
    opt.lambda=std::stod(value("lambda"));
    round137Apply(opt,"ms2");
    Batch batch{tick,dest,std::move(in),opt,deadline,dry,std::ofstream(dest/"queries.csv")};
    batch.log<<std::setprecision(17);
    if (dry) batch.log<<"key,sha,rows,columns,nonzeros,build_s\n";
    else batch.log<<"call,key,snapshot,policy,recheck,lo,hi,c,model_sha,fingerprint,columns,rows,nnz,"
        "build_s,read_relax_fix_s,start_s,limit,stop_s,rc,status,solutions,Work,Runtime,iterations,nodes,"
        "DualReductions,Threads,Seed,Presolve,Method,MIPFocus,Cuts,MIPGap,MIPGapAbs,FeasibilityTol,"
        "OptimalityTol,IntFeasTol,NumStart,IsMIP,vector_sha,objective,ConstrVio,BoundVio,DualVio,ComplVio\n";
    std::ifstream plan(value("plan"));
    require(plan.good(),"plan");
    int finished=0;
    std::string line;
    while (std::getline(plan,line) && batch.room()) {
        std::istringstream row(line);
        Query q;
        std::string name;
        require(static_cast<bool>(row>>q.id>>q.lo>>q.hi>>q.c>>q.sha>>name) && name=="C","scope");
        Result base=batch.run(q,name,nullptr);
        if (base.verify && batch.room()) {
            const auto chk=batch.run(q,name,nullptr,true,base.status==GRB_INF_OR_UNBD);
            if (base.status==GRB_INF_OR_UNBD) base=chk;
        }
        if (dry || base.status==GRB_OPTIMAL) {
            while (batch.room() && row>>name) {
                Result r=batch.run(q,name,&base);
                if (r.verify && batch.room()) batch.run(q,name,&base,true,r.status==GRB_INF_OR_UNBD);
            }
        }
        if (batch.room()) ++finished;
    }
    int major=0,minor=0,t=0;
    GRBversion(&major,&minor,&t);
    std::ofstream summary(dest/"result.json");
    summary<<"{\"Optimize\":"<<batch.calls<<",\"complete_scopes\":"<<finished<<",\"elapsed\":"
           <<std::setprecision(17)<<elapsed(tick)<<",\"exhausted\":"<<(!batch.room())
           <<",\"gurobi\":["<<major<<','<<minor<<','<<t<<"]}\n";
    summary.close();
    require(summary.good(),"summary");
    return 0;
} catch(const std::exception& e) {
    std::cerr<<e.what()<<std::endl;
    return 1;
}
