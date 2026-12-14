#pragma once
#include "Instance.hpp"
#include "PhysicalDurationTolerance.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <limits>
#include <map>
#include <stdexcept>
#include <tuple>

namespace ebrp::r175 {

struct Policy {
    bool g1 = false, q1 = false, j2 = false, trim = false;
    bool full_pairs = false; // diagnostic only
    bool active() const { return g1 || q1 || j2 || trim; }
    std::string signature() const {
        std::string s;
        if (g1) s += "G1";
        if (q1) s += "Q1";
        if (j2) s += full_pairs ? "J2full" : "J2";
        if (trim) s += "trim";
        return s.empty() ? "off" : s;
    }
    bool removes(const std::string& family) const {
        return trim && (family == "gini_pairwise_spread" ||
                        family == "low_gini_centering_band" ||
                        family == "variable_s_low_gini_centering");
    }
};
inline Policy& cuts() { static Policy state; return state; }

inline bool toggle(const std::string& value) {
    if (value == "off") return false;
    if (value == "on") return true;
    throw std::invalid_argument("Round175 switches require on or off");
}

using Terms = std::map<std::string,double>;
struct Inequality {
    std::string family;
    int first, second = -1, truck = -1;
    Terms terms{};
    double rhs = 0;  // <=
};

struct Report {
    int generated = 0, written = 0, removed = 0;
    std::size_t nnz = 0;
    double seconds = 0;
};
using Reports = std::map<std::string,Report>;
using Time = std::chrono::steady_clock;
inline double elapsed(Time::time_point start) {
    return std::chrono::duration<double>(Time::now()-start).count();
}

inline std::string column(const char* s,int i,int j) {
    return s + std::to_string(i) + "_" + std::to_string(j);
}
inline std::int64_t product(std::int64_t a, std::int64_t b) {
    // Keep both factors and the exact integer numerator representable in binary64.
    if (a < 0 || b < 0 || (b && a > (INT64_C(1)<<53)/b))
        throw std::overflow_error("Round175 hinge outside exact conversion range");
    return a*b;
}

inline std::vector<Inequality> generate(const Instance& x, const std::vector<int>& lo,
        const std::vector<int>& hi, const Policy& policy, Reports& reports) {
    const int n=x.V;
    const auto& b=x.initial;
    const auto& d=x.target;
    std::vector<Inequality> rows;
    auto emit = [&](Inequality r) {
        auto& t=reports[r.family];
        t.nnz+=r.terms.size();
        ++t.written;
        rows.push_back(std::move(r));
    };
    if (policy.g1) {
        auto start=Time::now();
        auto& report=reports["G1"];
        std::int64_t B=0, D=0;
        for (int i=1;i<=n;++i) {
            if (d[i]<=0 || b[i]<0) throw std::invalid_argument("Round175 stock/target");
            B+=b[i];
            D+=d[i];
        }
        for (int i=1;i<=n;++i) {
            ++report.generated;
            const auto fold=product(B,d[i]);
            if (product(D,lo[i])>=fold || product(D,hi[i])<=fold) continue;
            Inequality r{"G1",i};
            r.rhs=static_cast<double>(B);
            for (int j=1;j<=n;++j) {
                r.terms["Y_"+std::to_string(j)]=1;
                if (j!=i) r.terms[column("h_",std::min(i,j),std::max(i,j))]=-d[j];
            }
            for (int y=lo[i];y<=hi[i];++y) {
                const auto num=std::abs(product(D,y)-fold);
                if (!num) continue;
                const double a=static_cast<double>(num)/d[i];
                // Downward for an inexact positive coefficient on a nonnegative selector.
                r.terms[column("state_",i,y)]=(num%d[i]) ? std::nextafter(a,0.) : a;
            }
            emit(std::move(r));
        }
        report.seconds=elapsed(start);
    }
    if (!(policy.q1 || policy.j2)) return rows;
    const double h=x.pickup_time+x.drop_time;
    if (h<0 || x.Q.empty()) throw std::invalid_argument("Round175 handling or fleet");
    auto pickup = [&](int k,int i) { return x.Q[k]>0 && lo[i]<b[i]; };
    auto reaches = [&](int i,int j,int q) {
        // Include physical equality and the outward P5 slack, including near the boundary.
        return i!=j && x.dist[0][i]+x.dist[i][j]+x.dist[j][0]+h*q
                <= x.total_time_limit + kPhysicalDurationTolerance + 1e-9;
    };
    if (policy.q1) {
        auto start=Time::now();
        auto& report=reports["Q1"];
        const int maximum=*std::max_element(x.Q.begin(),x.Q.end());
        for (int j=1;j<=n;++j) {
            const int limit=hi[j]-b[j];
            if (limit>maximum) throw std::runtime_error("Over-capacity VD-P state");
            if (limit<2) continue;
            std::vector<std::pair<int,int>> prev;
            for (int q=1;q<=limit;++q) {
                std::vector<std::pair<int,int>> current;
                for (int k=0;k<x.M;++k) if (x.Q[k]>=q)
                    for (int i=1;i<=n;++i) if (pickup(k,i) && reaches(i,j,q))
                        current.emplace_back(k,i);
                if (q>1) {
                    ++report.generated;
                    if (current==prev) continue;
                    Inequality r{"Q1",j,q};
                    for (int y=b[j]+q;y<=hi[j];++y)
                        r.terms[column("state_",j,y)]=y-b[j];
                    for (const auto& [k,i]:current) r.terms[column("p_",k,i)]=-1;
                    emit(std::move(r));
                }
                prev.swap(current);
            }
        }
        report.seconds=elapsed(start);
    }
    if (policy.j2) {
        auto start=Time::now();
        auto& report=reports["J2"];
        for (int k=0;k<x.M;++k) {
            std::vector<int> sources, receivers;
            for (int i=1;i<=n;++i) {
                if (pickup(k,i)) sources.push_back(i);
                if (x.Q[k]>0 && hi[i]>b[i]) receivers.push_back(i);
            }
            std::vector<std::vector<bool>> ok(n+1,std::vector<bool>(n+1));
            for (int i:sources) for (int j:receivers) ok[i][j]=reaches(i,j,1);
            using Pair=std::tuple<std::int64_t,int,int,int>;
            std::vector<Pair> ranked;
            for (int a:receivers) for (int j:receivers) if (a<j) {
                ++report.generated;
                int common=0,together=0;
                for (int i:sources) {
                    common+=ok[i][a] && ok[i][j];
                    together+=ok[i][a] || ok[i][j];
                }
                const int outside=static_cast<int>(sources.size())-together;
                if (common && outside)
                    ranked.emplace_back(-static_cast<std::int64_t>(common)*outside,together,a,j);
            }
            std::sort(ranked.begin(),ranked.end());
            if (!policy.full_pairs && ranked.size()>2u*n) ranked.resize(2u*n);
            for (const auto& item:ranked) {
                const int a=std::get<2>(item), j=std::get<3>(item);
                Inequality r{"J2",a,j,k};
                r.terms[column("d_",k,a)]=r.terms[column("d_",k,j)]=1;
                for (int i:sources) if (ok[i][a] || ok[i][j])
                    r.terms[column("p_",k,i)]=-1;
                emit(std::move(r));
            }
        }
        report.seconds=elapsed(start);
    }
    return rows;
}

inline void record(const std::filesystem::path& model,int first_row,
                   const Reports& reports,double wall) {
    std::ofstream out(model.string()+".r175.csv");
    out<<"policy,family,first_added_row,candidates,rows,nonzeros,removed,generation_s,block_s\n"
       <<std::setprecision(17);
    for (const auto& [family,t]:reports)
        out<<cuts().signature()<<','<<family<<','<<first_row<<','<<t.generated<<','<<t.written
           <<','<<t.nnz<<','<<t.removed<<','<<t.seconds<<','<<wall<<'\n';
    out.close();
    if (!out) throw std::runtime_error("Round175 static trace failed");
}
} // namespace ebrp::r175
