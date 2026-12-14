// Standalone supplementary measurement. Inputs contain only clean model paths and labels.
#include <gurobi_c.h>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using Clock=std::chrono::steady_clock;
using Path=std::filesystem::path;
void guard(bool ok,const std::string& text) { if (!ok) throw std::runtime_error(text); }
void ok(int code) { guard(code==0,"API code "+std::to_string(code)); }

struct LP {
    GRBenv* env=nullptr;
    GRBmodel* m=nullptr;
    ~LP() {
        if (m) GRBfreemodel(m);
        if (env) GRBfreeenv(env);
    }
    int integer(const char* s) {
        int i=0;
        ok(GRBgetintattr(m,s,&i));
        return i;
    }
    double real(const char* s) {
        double d=0;
        ok(GRBgetdblattr(m,s,&d));
        return d;
    }
    void read(const std::string& file,const Path& log) {
        ok(GRBemptyenv(&env));
        ok(GRBsetintparam(env,"OutputFlag",0));
        ok(GRBstartenv(env));
        ok(GRBreadmodel(env,file.c_str(),&m));
        auto* e=GRBgetenv(m);
        ok(GRBsetintparam(e,"LogToConsole",0));
        ok(GRBsetstrparam(e,"LogFile",log.string().c_str()));
        ok(GRBsetintparam(e,"OutputFlag",1));
        const std::map<std::string,int> integers={{"Threads",1},{"Presolve",-1},{"Seed",0},{"Method",-1},
            {"Cuts",-1},{"MIPFocus",0},{"DualReductions",1}};
        for (const auto& [k,v]:integers) {
            int actual=-99;
            ok(GRBsetintparam(e,k.c_str(),v));
            ok(GRBgetintparam(e,k.c_str(),&actual));
            guard(actual==v,k);
        }
        const std::map<std::string,double> doubles={{"MIPGap",0},{"MIPGapAbs",0},
            {"IntFeasTol",1e-5},{"OptimalityTol",1e-6},{"FeasibilityTol",1e-6}};
        for (const auto& [k,v]:doubles) {
            double actual=-1;
            ok(GRBsetdblparam(e,k.c_str(),v));
            ok(GRBgetdblparam(e,k.c_str(),&actual));
            guard(actual==v,k);
        }
        const int n=integer("NumVars");
        std::vector<char> continuous(n,GRB_CONTINUOUS);
        ok(GRBsetcharattrarray(m,"VType",0,n,continuous.data()));
        ok(GRBupdatemodel(m));
        guard(integer("ModelSense")==1 && real("ObjCon")==0.0,"nonstandard objective");
        guard(integer("NumStart")==0 && !integer("IsMIP"),"expected unstarted LP");
    }
    void store(const Path& path,const char* key,const char* name,int n) {
        std::vector<double> values(n);
        ok(GRBgetdblattrarray(m,key,0,n,values.data()));
        std::ofstream file(path);
        file<<"name,value\n"<<std::setprecision(17);
        for (int j=0;j<n;++j) {
            char* s=nullptr;
            ok(GRBgetstrattrelement(m,name,j,&s));
            file<<s<<','<<values[j]<<'\n';
        }
        file.close();
        guard(file.good(),"vector write");
    }
};
}

int main(int argc,char** argv) try {
    const auto start=Clock::now();
    auto now=[&](){return std::chrono::duration<double>(Clock::now()-start).count();};
    std::map<std::string,std::string> args;
    for (int j=1;j+1<argc;j+=2) args[argv[j]]=argv[j+1];
    const Path d=args.at("--directory");
    const double stop=std::stod(args.at("--time-limit"));
    guard(stop+6==std::stod(args.at("--process-wall-time-limit")) &&
          args.at("--process-shutdown-margin")=="6","cap mismatch");
    std::ifstream plan(args.at("--plan"));
    guard(bool(plan) && !std::filesystem::exists(d/"queries.csv"),"batch plan");
    int count=0;
    std::ofstream f(d/"queries.csv");
    f<<std::setprecision(17)<<"call,key,fingerprint,columns,rows,nnz,read_s,start_s,limit,stop_s,rc,status,"
       "Work,Runtime,objective,ConstrVio,BoundVio,DualVio,ComplVio\n";
    std::string key,path;
    while (now()+.5<stop && plan>>key>>std::quoted(path)) {
        const auto begin=now();
        LP job;
        job.read(path,d/(key+".log"));
        const int n=job.integer("NumVars"),r=job.integer("NumConstrs");
        const auto read=now()-begin;
        auto* e=GRBgetenv(job.m);
        const double remain=stop-now();
        if (remain<.1)break;
        ok(GRBsetdblparam(e,"TimeLimit",remain));
        double limit=0;
        ok(GRBgetdblparam(e,"TimeLimit",&limit));
        guard(limit==remain,"time readback");
        std::cout<<"Optimize "<<++count<<' '<<key<<' '<<limit<<std::endl;
        const auto t=now();
        const int rc=GRBoptimize(job.m);
        const auto end=now();
        const int status=job.integer("Status");
        f<<count<<','<<key<<','<<job.integer("Fingerprint")<<','<<n<<','<<r<<','<<job.integer("NumNZs")
         <<','<<read<<','<<t<<','<<limit<<','<<end<<','<<rc<<','<<status<<','<<job.real("Work")<<','<<job.real("Runtime");
        ok(rc);
        if (status==GRB_OPTIMAL) {
            job.store(d/(key+".pi.csv"),"Pi","ConstrName",r);
            job.store(d/(key+".x.csv"),"X","VarName",n);
            for (const char* s:{"ObjVal","ConstrVio","BoundVio","DualVio","ComplVio"}) f<<','<<job.real(s);
        } else f<<",,,,,";
        f<<std::endl;
        guard(f.good(),"receipt");
    }
    int major=0,minor=0,patch=0;
    GRBversion(&major,&minor,&patch);
    std::ofstream out(d/"result.json");
    out<<"{\"Optimize\":"<<count<<",\"elapsed\":"<<std::setprecision(17)<<now()
       <<",\"gurobi\":["<<major<<','<<minor<<','<<patch<<"]}\n";
    out.close();
    guard(out.good(),"summary");
    return 0;
} catch (const std::exception& e) { std::cerr<<e.what()<<'\n'; return 1; }
