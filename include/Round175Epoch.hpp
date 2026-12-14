#pragma once
#include "FileSha256.hpp"
#include "Round174ParentCredit.hpp"

#include <cctype>
#include <filesystem>
#include <fstream>
#include <map>
#include <sstream>
#include <stdexcept>
#include <unordered_map>

namespace ebrp::r175 {

// This check is a scheduling guard. It cannot publish LP evidence or close
// a node. Unsupported syntax, a missing member or a residual disables it.
struct FeasiblePoint {
    bool ok=false;
    double residual=0, objective=0;
    std::size_t columns=0, rows=0;
};
inline std::filesystem::path vectorPath(const std::filesystem::path& file) {
    return file.string()+".r175x.csv";
}

inline FeasiblePoint replay(const std::filesystem::path& model,
                            const std::filesystem::path& csv,
                            const std::string& digest,double reference,double eps) {
    try {
        if (digest.empty() || fileSha256(csv)!=digest) return {};
        std::ifstream point(csv), input(model);
        std::unordered_map<std::string,double> value;
        std::string line;
        if (!std::getline(point,line) || line!="name,value") return {};
        auto number=[](const std::string& token) {
            std::size_t consumed=0;
            const double v=std::stod(token,&consumed);
            if (consumed!=token.size() || !std::isfinite(v)) throw std::runtime_error("bad number");
            return v;
        };
        while (std::getline(point,line)) {
            const auto sep=line.find(',');
            if (sep==std::string::npos || !value.emplace(line.substr(0,sep),number(line.substr(sep+1))).second) return {};
        }
        FeasiblePoint check;
        bool objective=false, constraints=false, bounds=false, types=false, end=false;
        std::unordered_map<std::string,bool> checked;
        while (std::getline(input,line)) {
            if (line.empty() || line.front()=='\\') continue;
            if (line=="Minimize") continue;
            if (line=="Subject To") { constraints=true; continue; }
            if (line=="Bounds") { bounds=true; continue; }
            if (line=="Generals" || line=="Binaries") { types=true; continue; }
            if (line=="End") { end=true; break; }
            std::istringstream tokens(line);
            std::string k,op;
            if (types) {
                while (tokens>>k) if (!value.count(k)) return {};
                continue; // all types relaxed
            }
            if (bounds) {
                std::string low,up,op2,extra;
                if (!(tokens>>low>>op>>k>>op2>>up) || op!="<=" || op2!="<=" ||
                    tokens>>extra || !checked.emplace(k,true).second) return {};
                const double v=value.at(k);
                check.residual=std::max({check.residual,number(low)-v,v-number(up)});
                ++check.columns;
                continue;
            }
            if (!(tokens>>k) || k.back()!=':' || (!constraints && (objective || k!="obj:"))) return {};
            double sign=1;
            long double activity=0;
            bool any=false;
            std::string relation;
            while (tokens>>k) {
                if (k=="+" || k=="-") { sign=k=="+" ? 1 : -1; continue; }
                if (k=="<=" || k==">=" || k=="=") { relation=k; break; }
                double coefficient=1;
                if (!value.count(k)) {
                    coefficient=number(k);
                    if (!(tokens>>k)) return {};
                }
                activity+=static_cast<long double>(sign*coefficient)*value.at(k);
                sign=1;
                any=true;
            }
            if (!any || !std::isfinite(activity)) return {};
            if (!constraints) {
                if (!relation.empty()) return {};
                objective=true;
                check.objective=static_cast<double>(activity);
                continue;
            }
            std::string rhs,extra;
            if (relation.empty() || !(tokens>>rhs) || tokens>>extra) return {};
            const double e=static_cast<double>(activity-number(rhs));
            check.residual=std::max(check.residual,relation=="<=" ? e : relation==">=" ? -e : std::abs(e));
            ++check.rows;
        }
        check.ok=objective && constraints && bounds && types && end && check.rows &&
            check.columns==value.size() && std::abs(check.objective-reference)<=eps && check.residual<=eps;
        return check;
    } catch (const std::exception&) { return {}; }
}

inline bool noGain(const std::array<FeasiblePoint,3>& p,double floor,double eps) {
    // Two feasible sides rule out an empty child. A weak-side primal below b
    // rules out a strict improvement. The parent must also be non-controlling.
    return p[0].ok && p[1].ok && p[2].ok &&
        std::max(p[0].objective,std::min(p[1].objective,p[2].objective)) + 10*eps < floor;
}

} // namespace ebrp::r175
