#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <string>

namespace ebrp {

// A paid LP observation is bound to one actual request in this solve.
// Both its returned restricted objective and its qualified floor survive.
struct PaidIntervalLp {
    long long call = 0, epoch = -1, generation = -1;
    std::string leaf, model_sha;
    double lower = 0, upper = 0, cutoff = 0;
    double raw = 0, qualified = 0;
    bool valid = false;
};

inline bool currentPaidLp(const PaidIntervalLp& proof, const std::string& leaf,
                          double lower, double upper, double cutoff, long long epoch,
                          long long generation, const std::string& model_sha) {
    return proof.valid && proof.call > 0 && proof.epoch == epoch &&
        proof.generation == generation && !model_sha.empty() && proof.model_sha == model_sha &&
        proof.leaf == leaf && proof.lower == lower && proof.upper == upper &&
        proof.cutoff == cutoff && std::isfinite(cutoff) && std::isfinite(proof.raw) &&
        std::isfinite(proof.qualified) && proof.qualified <= std::min(cutoff, proof.raw);
}

// Check the closed intervals exactly. A tolerance-sized hole is still a hole.
inline bool paidCoverFloor(const PaidIntervalLp& parent, const PaidIntervalLp& left,
                           const PaidIntervalLp& right, double previous, double& updated) {
    if (!parent.valid || !left.valid || !right.valid || !std::isfinite(previous) ||
        left.call == right.call || left.call == parent.call || right.call == parent.call ||
        left.leaf != parent.leaf + ".0" || right.leaf != parent.leaf + ".1" ||
        left.lower != parent.lower || left.upper != right.lower || right.upper != parent.upper ||
        !(left.lower < left.upper && right.lower < right.upper) ||
        left.cutoff != parent.cutoff || right.cutoff != parent.cutoff ||
        left.epoch != parent.epoch || right.epoch != parent.epoch) return false;
    updated = std::max(previous, std::min({parent.cutoff, left.qualified, right.qualified}));
    return true;
}

} // namespace ebrp
