#pragma once

#include "ControllingLeafScheduler.hpp"
#include <algorithm>
#include <cmath>
#include <limits>
#include <ostream>

namespace ebrp {

// Mirrors the active controller's filter; excluded units still enter proof coverage.
inline bool liveCompetitor(const ControllingLeaf& leaf, double eps) {
    return !leaf.parent_replaced &&
        (leaf.status == ControllingLeafStatus::Open || leaf.status == ControllingLeafStatus::Invalid) &&
        leaf.gamma_L < leaf.cutoff - eps && leaf.lower_bound < leaf.cutoff - eps;
}

struct Round175Frontier {
    double active = INFINITY, other = INFINITY, higher = INFINITY, next = INFINITY;
    double complete = 0;
};

inline Round175Frontier observeFrontier(const ControllingLeafScheduler& s,
                                       const std::string& id, double ub, bool spent) {
    Round175Frontier view;
    const auto* selected = s.findLeaf(id);
    const double eps = s.certificateTolerance();
    view.complete = ub; // includes the analytic tail
    for (const auto& leaf : s.leaves()) {
        if (leaf.parent_replaced || leaf.status == ControllingLeafStatus::Replaced ||
            leaf.status == ControllingLeafStatus::Coalesced) continue;
        view.complete = std::min({view.complete, leaf.cutoff, leaf.lower_bound});
        if (leaf.id == id) view.active = leaf.lower_bound;
        else if (liveCompetitor(leaf, eps)) {
            view.other = std::min(view.other, leaf.lower_bound);
            if (selected && leaf.lower_bound > selected->lower_bound + eps)
                view.higher = std::min(view.higher, leaf.lower_bound);
        }
    }
    if (selected && liveCompetitor(*selected, eps) && !spent && view.other + eps >= view.active)
        view.next = view.higher;
    return view;
}

inline void writeFrontier(std::ostream& out, const Round175Frontier& view) {
    auto number = [&](double value) {
        if (std::isfinite(value)) out << value;
        else out << "null";
    };
    out << ",\"selected_b\":"; number(view.active);
    out << ",\"other_min\":"; number(view.other);
    out << ",\"strict_higher\":"; number(view.higher);
    out << ",\"eligible_next\":"; number(view.next);
    out << ",\"complete_L\":"; number(view.complete);
}

inline bool qualifiedCrossing(bool enabled, bool qualified, double bound,
                              double tolerance, double target) {
    return enabled && qualified && bound + tolerance >= target;
}
} // namespace ebrp
