#include "PaperExternalGiniTree.hpp"
#include "IndependentObjectiveProof.hpp"
#include "Round127Research.hpp"
#include "Round139Research.hpp"
#include "Round98StateService.hpp"

#include "CanonicalCompactModel.hpp"
#include "ConnectivityFlow.hpp"
#include "ControllingLeafScheduler.hpp"
#include "Round174Trace.hpp"
#include "Round175Frontier.hpp"
#include "Round175Schedule.hpp"
#include "Round175Epoch.hpp"
#include "Evaluator.hpp"
#include "FileSha256.hpp"
#include "GiniFrontierGeometry.hpp"
#include "GiniEnvelopeRefinement.hpp"
#include "GiniEnvelopeTailRepair.hpp"
#include "GiniAdaptiveParametric.hpp"
#include "ProcessPhaseLedger.hpp"
#include "NativeEvidenceJournal.hpp"
#include "Round50IntervalMip.hpp"
#include "Round48K1AMF.hpp"
#include "Round49K1RC.hpp"
#include "StaticSegmentedGini.hpp"
#include "Round61Candidates.hpp"
#include "Round97NativeClosure.hpp"
#include "Round62Passive.hpp"
#include "Round65Proof.hpp"
#include "Round92HandlingActivation.hpp"
#include "Round119ProofContraction.hpp"
#include "Round120NativeProof.hpp"
#include "Round141Research.hpp"
#include "Round144Research.hpp"
#include "Round145Research.hpp"
#include "Round146Research.hpp"
#include "Round148Research.hpp"
#include "Round151Research.hpp"
#include "Round153Research.hpp"
#include "Round154Research.hpp"
#include "Round162PhysicalCompletion.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iomanip>
#include <limits>
#include <memory>
#include <set>
#include <sstream>
#include <unordered_map>
#include <vector>

namespace ebrp {
namespace {

using PaperClock = std::chrono::steady_clock;

const std::vector<std::string> kPaperGlobalFamilies = {
    "inventory_conservation",
    "movement_reachability_domains",
    "visit_inventory_linking",
    "global_handling_capacity",
    "support_duration",
    "transfer_compat"
};

const std::vector<std::string> kPaperIntervalFamilies = {
    "direct_gini_cap_floor",
    "interval_tight_mccormick",
    "objective_estimator_cutoff",
    "penalty_lb_closure",
    "gini_spread",
    "required_movement",
    "low_gini_centering",
    "variable_s_centering",
    "sp_product_estimator"
};

std::string join(const std::vector<std::string>& values) {
    std::ostringstream out;
    for (std::size_t index = 0; index < values.size(); ++index) {
        if (index) out << ';';
        out << values[index];
    }
    return out.str();
}

std::string joinDoubles(const std::vector<double>& values) {
    std::ostringstream out;
    out << std::setprecision(17);
    for (std::size_t index = 0; index < values.size(); ++index) {
        if (index) out << ';';
        out << values[index];
    }
    return out.str();
}

std::string joinLongLongs(const std::vector<long long>& values) {
    std::ostringstream out;
    for (std::size_t index = 0; index < values.size(); ++index) {
        if (index) out << ';';
        out << values[index];
    }
    return out.str();
}

std::string joinIntervals(
    const std::vector<GiniIntervalGeometry>& intervals) {
    std::ostringstream out;
    out << std::setprecision(17);
    for (std::size_t index = 0; index < intervals.size(); ++index) {
        if (index) out << ';';
        out << '[' << intervals[index].lower << ',' << intervals[index].upper
            << ']';
    }
    return out.str();
}

std::string csvField(const std::string& text) {
    std::string escaped;
    escaped.reserve(text.size() + 2);
    escaped.push_back('"');
    for (char ch : text) {
        if (ch == '"') escaped.push_back('"');
        escaped.push_back(ch);
    }
    escaped.push_back('"');
    return escaped;
}

void copyLpPrimalDualEvidence(const FixedIntervalMipOutcome& outcome,
                              PaperLpResult& target) {
    target.primal_values_available = outcome.lp_primal_values_available;
    target.reduced_costs_available = outcome.lp_reduced_costs_available;
    target.basis_status_available = outcome.lp_basis_status_available;
    target.primal_dual_evidence_available =
        outcome.lp_primal_dual_evidence_available;
    target.objective_sense = outcome.lp_objective_sense;
    target.verified_cutoff = outcome.lp_verified_cutoff;
    target.model_fingerprint = outcome.lp_model_fingerprint;
    target.primal_dual_variables = outcome.lp_primal_dual_variable_evidence;
}

struct PaperLeafRuntime {
    PaidIntervalLp paid_lp;
    r175::Milestones milestones;
    std::string primal_digest;
    long long retained_am_generation = -1;
    bool round65_core_due = false;
    bool artifact_ready = false;
    bool artifact_stock_rlt = false;
    CanonicalCompactModelArtifact artifact;
    long long artifact_incumbent_epoch = -1;
    long long artifact_generation = -1;
    bool lp_complete = false;
    PaperLpResult lp;
    long long lp_incumbent_epoch = -1;
    std::string lp_artifact_sha256;
    double lp_gamma_L = 0.0;
    double lp_gamma_U = 0.0;
    bool terminal_mip_started = false;
    bool terminal_ready = false;
    bool c5_partial_target_started = false;
    bool c5_partial_target_reached = false;
    bool c5_split_pending = false;
    double c5_native_target = 0.0;
    std::vector<ControllingLeaf> c5_pending_children;
    int c6_native_phase_count = 0;
    bool c6_frontier_milestone_reached = false;
    bool c6_children_ready = false;
    std::vector<ControllingLeaf> c6_cached_children;
    std::vector<GiniEnvelopeFacet> round43_inherited_facets;
    bool round43_lp_g_available = false;
    double round43_lp_g = 0.0;
    bool round43_lp_objective_available = false;
    double round43_lp_objective = 0.0;
    double round43_lp_work = 0.0;
};

long long round43WidthComponentCount(const Instance& instance) {
    long long count = 1; // the G interval itself
    for (int i = 1; i <= instance.V; ++i) {
        int bits = 1;
        while (((1LL << bits) - 1) < instance.capacity[i]) ++bits;
        count += bits; // one G-times-inventory-bit McCormick range per bit
    }
    return count;
}

double round43WidthMeasure(
        const GiniIntervalGeometry& interval,
        const GiniIntervalGeometry& root,
        long long component_count) {
    const double root_width = root.upper - root.lower;
    if (!(interval.upper > interval.lower) || !(root_width > 0.0) ||
        component_count <= 0) {
        return std::numeric_limits<double>::quiet_NaN();
    }
    return static_cast<double>(component_count) *
        (interval.upper - interval.lower) / root_width;
}

constexpr double kRound30C5NormalizedSplitThreshold = 0.01;
constexpr double kRound31C6NormalizedSplitThreshold = 0.01;

bool round29C4FrozenOptionsValid(const SolveOptions& options,
                                std::string& reason) {
    if (options.external_gini_lifecycle !=
        "round29-same-leaf-in-memory-model") {
        reason = "c4_requires_round29_same_leaf_in_memory_model_lifecycle";
        return false;
    }
    if (options.primal_heuristic != "hga-tgbc" ||
        options.primal_heuristic_seed != 20260626u ||
        options.primal_heuristic_stop != "generation-stagnation" ||
        options.primal_heuristic_no_improve_generations != 2000 ||
        options.exact_phase_local_redecode_repair) {
        reason =
            "c4_requires_primary_generation_hga_seed20260626_stagnation2000_"
            "and_no_local_redecode";
        return false;
    }
    if (options.frontier_intervals != 4 ||
        !options.frontier_adaptive_split ||
        options.frontier_adaptive_max_depth != 8 ||
        std::fabs(options.frontier_adaptive_min_width - 1e-4) > 1e-12 ||
        options.frontier_adaptive_split_factor != 2) {
        reason = "c4_geometry_not_frozen_4_binary_depth8_width1e-4";
        return false;
    }
    if (options.global_gini_tree_child_estimate_mode != "parent-copy" ||
        options.global_gini_tree_row_attachment_mode !=
            "full-inherited-pack" ||
        options.global_gini_tree_row_timing_mode != "deferred" ||
        options.global_gini_tree_native_mip_start ||
        options.global_gini_tree_presolve != "off" ||
        options.global_gini_tree_search != "traditional") {
        reason = "c4_static_row_or_s0_f0_contract_mismatch";
        return false;
    }
    reason = "accepted_round29_c4_frozen_contract";
    return true;
}

bool round30C5FrozenOptionsValid(const SolveOptions& options,
                                std::string& reason) {
    if (options.external_gini_lifecycle !=
        "round30-same-leaf-bound-target") {
        reason = "c5_requires_round30_same_leaf_bound_target_lifecycle";
        return false;
    }
    if (options.primal_heuristic != "hga-tgbc" ||
        options.primal_heuristic_seed != 20260626u ||
        options.primal_heuristic_stop != "generation-stagnation" ||
        options.primal_heuristic_no_improve_generations != 2000 ||
        options.exact_phase_local_redecode_repair) {
        reason =
            "c5_requires_primary_generation_hga_seed20260626_stagnation2000_"
            "and_no_local_redecode";
        return false;
    }
    if (options.frontier_intervals != 4 ||
        !options.frontier_adaptive_split ||
        options.frontier_adaptive_max_depth != 8 ||
        std::fabs(options.frontier_adaptive_min_width - 1e-4) > 1e-12 ||
        options.frontier_adaptive_split_factor != 2) {
        reason = "c5_geometry_not_frozen_4_binary_depth8_width1e-4";
        return false;
    }
    if (options.global_gini_tree_child_estimate_mode != "parent-copy" ||
        options.global_gini_tree_row_attachment_mode !=
            "full-inherited-pack" ||
        options.global_gini_tree_row_timing_mode != "deferred" ||
        options.global_gini_tree_native_mip_start ||
        options.global_gini_tree_presolve != "off" ||
        options.global_gini_tree_search != "traditional") {
        reason = "c5_static_row_or_s0_f0_contract_mismatch";
        return false;
    }
    reason = "accepted_round30_c5_frozen_contract";
    return true;
}

bool round31C6FrozenOptionsValid(const SolveOptions& options,
                                std::string& reason) {
    if (options.external_gini_lifecycle !=
        "round31-open-native-bounded") {
        reason = "c6_requires_round31_open_native_bounded_lifecycle";
        return false;
    }
    const bool hga_full =
        options.round34_c6_startup_variant == "hga-full" &&
        options.primal_heuristic == "hga-tgbc" &&
        options.primal_heuristic_seed == 20260626u &&
        options.primal_heuristic_stop == "generation-stagnation" &&
        options.primal_heuristic_no_improve_generations == 2000;
    const bool hga_light =
        options.round34_c6_startup_variant == "hga-light-1000" &&
        options.primal_heuristic == "hga-tgbc" &&
        options.primal_heuristic_seed == 20260626u &&
        options.primal_heuristic_stop == "generation-stagnation" &&
        options.primal_heuristic_no_improve_generations == 1000;
    // The new startup is admitted only with its explicit frozen preset. It
    // shares the original proof controller, not the historical HGA stopping
    // contract. Keep unrelated historical variants restricted to hga_full.
    const bool decoded_descent =
        ((options.algorithm_preset == "research-round70-vds-descent" &&
          options.primal_heuristic_stop == "decoded-descent") ||
         ((options.algorithm_preset == "research-round71-vds-interroute-descent" ||
           options.algorithm_preset == "research-round73-vds-joint-seeded-descent" ||
           options.algorithm_preset == "research-round75-vds-quantity-descent" ||
           options.algorithm_preset == "research-round76-vds-physical-closure" ||
           options.algorithm_preset == "research-round78-vds-balanced-descent" ||
           options.algorithm_preset == "research-round83-vds-equal-net-exchange") &&
          options.primal_heuristic_stop == "decoded-descent-interroute")) &&
        options.round34_c6_startup_variant == "hga-full" &&
        options.primal_heuristic == "hga-tgbc" &&
        options.primal_heuristic_seed == 20260626u &&
        options.primal_heuristic_runs == 24;
    const bool simple_start =
        options.round34_c6_startup_variant == "simple-start" &&
        options.primal_heuristic == "greedy" &&
        options.primal_heuristic_seed == 20260626u &&
        options.primal_heuristic_no_improve_generations == 2000;
    const bool joint_insertion =
        options.algorithm_preset == "research-round73-vds-joint-insertion" &&
        options.primal_heuristic == "joint-insertion" &&
        options.primal_heuristic_stop == "motif-exhaustion" &&
        options.primal_heuristic_runs == 1 &&
        options.round34_c6_startup_variant == "hga-full";
    if ((!hga_full && !hga_light && !simple_start && !decoded_descent && !joint_insertion) ||
        options.exact_phase_local_redecode_repair) {
        reason = "c6_startup_variant_contract_mismatch_or_local_redecode";
        return false;
    }
    const std::string& causal = options.round36_c6_causal_arm;
    const std::string& normalization =
        options.round36_c6_split_normalization;
    const bool causal_contract_valid =
        (causal == "off" && normalization == "proof") ||
        (causal == "hh" && hga_full && normalization == "proof") ||
        (causal == "ss" && simple_start && normalization == "proof") ||
        (causal == "bw-p" && hga_full && normalization == "proof") ||
        (causal == "bw-a" && hga_full && normalization == "anchor");
    if (!causal_contract_valid) {
        reason = "c6_round36_causal_arm_or_normalization_contract_mismatch";
        return false;
    }
    const std::string& geometry_policy =
        options.round37_c6_geometry_policy;
    const bool geometry_policy_valid = geometry_policy == "off" ||
        (geometry_policy == "pilot-weakest-prefine" && hga_full &&
         causal == "off" && normalization == "proof");
    if (!geometry_policy_valid) {
        reason = "c6_round37_geometry_policy_contract_mismatch";
        return false;
    }
    const bool first_class_k1 = options.k1_am_sf_controller_enabled;
    if (!round98IsIsolatedENS(options)) {
        reason = "round98_requires_isolated_ensc_state_service";
        return false;
    }
    if (options.round97_native_closure != "off" &&
        ((!first_class_k1 || options.algorithm_preset != "research-round83-vds-equal-net-exchange" ||
          options.method != "gcap-frontier" || options.round88_constructive_only_descent ||
          options.round89_native_ot_b1 || options.round90_lp_g_split || options.round92_handling_activation ||
          options.round96_route_order || options.round60_candidate_mode != "off" ||
          options.round61_candidate_mode != "off" || options.round62_threshold_mode != "off") ||
         (options.round97_native_closure != "observe" && options.round97_native_closure != "shadow" &&
          options.round97_native_closure != "feedback"))) {
        reason = "round97_requires_isolated_ensc_native_closure";
        return false;
    }
    const bool round90_split_allowed = !options.round90_lp_g_split ||
        (first_class_k1 &&
         options.algorithm_preset == "research-round83-vds-equal-net-exchange" &&
         !options.round88_constructive_only_descent &&
         !options.round89_native_ot_b1);
    if (!round90_split_allowed) {
        reason = "round90_lp_g_split_requires_isolated_round83_first_class_k1";
        return false;
    }
    if (options.round92_handling_activation &&
        (!first_class_k1 ||
         options.algorithm_preset != "research-round83-vds-equal-net-exchange" ||
         options.method != "gcap-frontier" ||
         options.round88_constructive_only_descent ||
         options.round89_native_ot_b1 || options.round90_lp_g_split ||
         options.round60_candidate_mode != "off" ||
         options.round61_candidate_mode != "off" ||
         options.round62_threshold_mode != "off")) {
        reason = "round92_handling_activation_requires_isolated_round83_first_class_k1";
        return false;
    }
    if (options.round96_route_order &&
        (!first_class_k1 || options.algorithm_preset != "research-round83-vds-equal-net-exchange" ||
         options.method != "gcap-frontier" || options.round88_constructive_only_descent ||
         options.round89_native_ot_b1 || options.round90_lp_g_split || options.round92_handling_activation ||
         options.round60_candidate_mode != "off" || options.round61_candidate_mode != "off" ||
         options.round62_threshold_mode != "off")) {
        reason = "round96_route_order_requires_isolated_round83_first_class_k1";
        return false;
    }
    if (first_class_k1 &&
        (options.initial_gini_interval_count != 1 ||
         options.split_point_rule != "midpoint" ||
         !round90_split_allowed ||
         options.split_score_rule != "balanced-normalized-closure" ||
         !std::isfinite(options.split_threshold) ||
         options.split_threshold < 0.0 || options.split_threshold > 1.0 ||
         options.maximum_split_depth != 8 ||
         std::fabs(options.minimum_interval_width - 1e-4) > 1e-12 ||
         options.split_factor != 2 ||
         options.child_infeasibility_policy != "exact" ||
         options.native_target_policy != "existing-k1-am-sf" ||
         !options.exact_parent_closure)) {
        reason = "first_class_k1_am_sf_controller_contract_mismatch";
        return false;
    }
    if (!first_class_k1 &&
        (!std::isfinite(options.c6_normalized_split_threshold) ||
        options.c6_normalized_split_threshold < 0.0 ||
        options.c6_normalized_split_threshold > 1.0)) {
        reason = "c6_normalized_split_threshold_out_of_range";
        return false;
    }
    const bool round47_active =
        first_class_k1 || options.round47_c6_adaptive_mass != "off";
    if (!first_class_k1 && options.round47_c6_adaptive_mass != "off" &&
        options.round47_c6_adaptive_mass != "adaptive-mass" &&
        options.round47_c6_adaptive_mass != "adaptive-mass-contraction") {
        reason = "round47_adaptive_mass_policy_unknown";
        return false;
    }
    if (!first_class_k1 &&
        (!std::isfinite(options.round47_c6_adaptive_mass_tau) ||
        options.round47_c6_adaptive_mass_tau < 0.0 ||
        options.round47_c6_adaptive_mass_tau > 1.0)) {
        reason = "round47_adaptive_mass_tau_out_of_range";
        return false;
    }
    if (round47_active &&
        (!(hga_full || decoded_descent || joint_insertion || (options.round59_simple_start && simple_start)) || causal != "off" || normalization != "proof" ||
         geometry_policy != "off" ||
         options.round40_c6_ub_geometry != "off" ||
         options.round41_static_segmented_gini != "off" ||
         options.round42_terminal_sibling_coalescing != "off" ||
         options.round43_envelope_refinement != "off" ||
         options.round44_envelope_tail_repair != "off" ||
         options.round45_adaptive_parametric_partition != "off" ||
         options.gurobi_presolve != -1)) {
        reason = "round47_adaptive_mass_pure_c6_contract_mismatch";
        return false;
    }
    const std::string coarse_start = first_class_k1
        ? "k1-adaptive" : options.round40_c6_coarse_start;
    const bool coarse_start_valid = coarse_start == "off" ||
        coarse_start == "k1-single" || coarse_start == "k1-adaptive" ||
        coarse_start == "k1-adaptive-decisive";
    if (!coarse_start_valid) {
        reason = "c6_round40_coarse_start_policy_unknown";
        return false;
    }
    if (round47_active && coarse_start != "off" &&
        coarse_start != "k1-adaptive") {
        reason = "round47_requires_k4_or_k1_adaptive_initialization";
        return false;
    }
    if (coarse_start != "off" &&
        (!(hga_full || decoded_descent || joint_insertion || (options.round59_simple_start && simple_start)) || causal != "off" || normalization != "proof" ||
         geometry_policy != "off" ||
         options.round40_c6_ub_geometry != "off" ||
         options.round41_static_segmented_gini != "off" ||
         options.gurobi_presolve != -1)) {
        reason = "c6_round40_coarse_start_contract_mismatch";
        return false;
    }
    const std::string& ub_geometry = options.round40_c6_ub_geometry;
    if (ub_geometry != "off" && ub_geometry != "nested-dyadic-k4") {
        reason = "c6_round40_ub_geometry_policy_unknown";
        return false;
    }
    if (ub_geometry != "off" &&
        (!hga_full || causal != "off" || normalization != "proof" ||
         geometry_policy != "off" || coarse_start != "off" ||
         options.round41_static_segmented_gini != "off" ||
         options.gurobi_presolve != -1)) {
        reason = "c6_round40_ub_geometry_contract_mismatch";
        return false;
    }
    const std::string& static_segmented =
        options.round41_static_segmented_gini;
    const std::string& root_reference =
        options.round41_root_reference_interval;
    const bool static_segmented_valid = static_segmented == "off" ||
        static_segmented == "st-k2-i" ||
        static_segmented == "st-k2-p-core" ||
        static_segmented == "st-k2-p-extended";
    if (!static_segmented_valid) {
        reason = "c6_round41_static_segmented_policy_unknown";
        return false;
    }
    if (static_segmented != "off" &&
        (!hga_full || causal != "off" || normalization != "proof" ||
         geometry_policy != "off" || coarse_start != "off" ||
         ub_geometry != "off" || options.gurobi_presolve != -1 ||
         (options.round41_static_segmented_solve != "mip" &&
          options.round41_static_segmented_solve != "root-lp"))) {
        reason = "c6_round41_static_segmented_contract_mismatch";
        return false;
    }
    const bool root_reference_valid = root_reference == "off" ||
        root_reference == "k1" || root_reference == "left" ||
        root_reference == "right";
    if (!root_reference_valid) {
        reason = "c6_round41_root_reference_policy_unknown";
        return false;
    }
    if (root_reference != "off" &&
        (!hga_full || causal != "off" || normalization != "proof" ||
         geometry_policy != "off" || coarse_start != "off" ||
         ub_geometry != "off" || static_segmented != "off" ||
         options.gurobi_presolve != -1)) {
        reason = "c6_round41_root_reference_contract_mismatch";
        return false;
    }
    const std::set<std::string> round42_static_arms = {
        "off", "st-k4-p-core", "st-k4-p-core-hierarchical",
        "st-k4-p-core-factored", "external-k2-left",
        "external-k2-right", "paired-k4-lower", "paired-k4-upper",
        "paired-k4-lower-factored", "paired-k4-upper-factored",
    };
    const std::string& round42_static =
        options.round42_static_architecture;
    const std::string& round42_siblings =
        options.round42_terminal_sibling_coalescing;
    if (!round42_static_arms.count(round42_static) ||
        (options.round42_static_solve != "mip" &&
         options.round42_static_solve != "root-lp") ||
        (round42_siblings != "off" && round42_siblings != "core" &&
         round42_siblings != "core-factored")) {
        reason = "c6_round42_architecture_policy_unknown";
        return false;
    }
    const bool round42_any = round42_static != "off" ||
        round42_siblings != "off";
    if (round42_any &&
        (!hga_full || causal != "off" || normalization != "proof" ||
         geometry_policy != "off" || coarse_start != "off" ||
         ub_geometry != "off" || static_segmented != "off" ||
         root_reference != "off" || options.gurobi_presolve != -1 ||
         (round42_static != "off" && round42_siblings != "off"))) {
        reason = "c6_round42_architecture_contract_mismatch";
        return false;
    }
    const bool round43_active =
        options.round43_envelope_refinement != "off";
    if (round43_active &&
        (options.round43_envelope_refinement != "atlas" &&
         options.round43_envelope_refinement != "algorithm")) {
        reason = "round43_execution_mode_unknown";
        return false;
    }
    const bool round44_active =
        options.round44_envelope_tail_repair != "off";
    const std::set<std::string> round44_execution = {
        "atlas", "algorithm"};
    const std::set<std::string> round44_lookahead = {
        "fixed-d1", "fixed-d2", "frontier-d2"};
    const std::set<std::string> round44_injection = {
        "none", "all", "violated", "active-one"};
    const std::set<std::string> round44_scope = {"parent", "nested"};
    const std::set<std::string> round44_family = {
        "no-adaptive", "c6-overlay", "veto", "veto-promotion",
        "f", "f-mroot", "h", "mroot"};
    const std::set<std::string> round44_rank1 = {"off", "on"};
    const std::set<std::string> round44_starts = {"off", "verified"};
    const std::set<std::string> round44_consolidation = {
        "off", "singleton", "pair", "block"};
    if (round44_active &&
        (!round44_execution.count(options.round44_envelope_tail_repair) ||
         options.round44_initial_k0 != 4 ||
         !round44_lookahead.count(options.round44_lookahead_policy) ||
         !round44_injection.count(options.round44_envelope_injection) ||
         !round44_scope.count(options.round44_envelope_scope) ||
         !round44_family.count(options.round44_refinement_family) ||
         !std::isfinite(options.round44_rho_f) ||
         options.round44_rho_f < 0.0 || options.round44_rho_f > 1.0 ||
         !std::isfinite(options.round44_rho_m) ||
         options.round44_rho_m < 0.0 || options.round44_rho_m > 1.0 ||
         !std::isfinite(options.round44_rho_h) ||
         options.round44_rho_h < 0.0 || options.round44_rho_h > 1.0 ||
         !round44_rank1.count(options.round44_rank1_cuts) ||
         !round44_starts.count(options.round44_mip_starts) ||
         !round44_consolidation.count(
             options.round44_frontier_consolidation) ||
         round43_active || !hga_full || causal != "off" ||
         normalization != "proof" || geometry_policy != "off" ||
         coarse_start != "off" || ub_geometry != "off" ||
         static_segmented != "off" || root_reference != "off" ||
         round42_any || options.gurobi_presolve != -1)) {
        reason = "round44_c6_envelope_tail_repair_contract_mismatch";
        return false;
    }
    const bool round45_active =
        options.round45_adaptive_parametric_partition != "off";
    const std::set<std::string> round45_execution = {
        "atlas", "algorithm"};
    const std::set<std::string> round45_timing = {
        "old-c6", "d-r43", "veto-f", "f", "f-mroot", "h", "mroot",
        "gamma-positive", "gamma-threshold", "gamma-veto",
        "decisive-gamma", "no-adaptive"};
    const std::set<std::string> round45_point = {
        "midpoint", "pmm", "fpmm"};
    const std::set<std::string> round45_counterfactual = {
        "off", "retain", "midpoint", "pmm", "fpmm"};
    if (round45_active &&
        (!round45_execution.count(
             options.round45_adaptive_parametric_partition) ||
         (options.round45_initial_k0 != 1 &&
          options.round45_initial_k0 != 4) ||
         !round45_timing.count(options.round45_timing_rule) ||
         !round45_point.count(options.round45_point_rule) ||
         !round45_counterfactual.count(options.round45_counterfactual_mode) ||
         !std::isfinite(options.round45_rho_gamma) ||
         options.round45_rho_gamma < 0.0 ||
         !std::isfinite(options.round45_minimum_child_width) ||
         options.round45_minimum_child_width <= 0.0 ||
         (options.round45_counterfactual_mode != "off" &&
          (options.round45_adaptive_parametric_partition != "algorithm" ||
           options.round45_initial_k0 != 1 ||
           (options.round45_counterfactual_mode != "retain" &&
            options.round45_counterfactual_mode !=
                options.round45_point_rule))) ||
         round43_active || round44_active || !hga_full ||
         causal != "off" || normalization != "proof" ||
         geometry_policy != "off" || coarse_start != "off" ||
         ub_geometry != "off" || static_segmented != "off" ||
         root_reference != "off" || round42_any ||
         options.gurobi_presolve != -1)) {
        reason = "round45_adaptive_parametric_partition_contract_mismatch";
        return false;
    }
    if (round43_active &&
        ((options.round43_initial_k0 != 1 &&
          options.round43_initial_k0 != 4) ||
         (options.round43_lookahead_depth != 1 &&
          options.round43_lookahead_depth != 2) ||
         !std::isfinite(options.round43_rho) ||
         options.round43_rho < 0.0 || options.round43_rho > 1.0 ||
         options.round43_width_measure != "g-mccormick-unit" ||
         options.round43_lifted_cuts != "off" ||
         options.round43_frontier_consolidation != "off" ||
         !hga_full || causal != "off" || normalization != "proof" ||
         geometry_policy != "off" || coarse_start != "off" ||
         ub_geometry != "off" || static_segmented != "off" ||
         root_reference != "off" || round42_any ||
         options.gurobi_presolve != -1)) {
        reason = "round43_unified_envelope_contract_mismatch";
        return false;
    }
    const bool geometry_valid = first_class_k1
        ? options.initial_gini_interval_count == 1 &&
          options.split_point_rule == "midpoint" &&
          round90_split_allowed &&
          options.maximum_split_depth == 8 &&
          std::fabs(options.minimum_interval_width - 1e-4) <= 1e-12 &&
          options.split_factor == 2
        : options.frontier_intervals == 4 &&
          options.frontier_adaptive_split &&
          options.frontier_adaptive_max_depth == 8 &&
          std::fabs(options.frontier_adaptive_min_width - 1e-4) <= 1e-12 &&
          options.frontier_adaptive_split_factor == 2;
    if (!geometry_valid) {
        reason = "c6_geometry_not_frozen_4_binary_depth8_width1e-4";
        return false;
    }
    if (options.global_gini_tree_child_estimate_mode != "parent-copy" ||
        options.global_gini_tree_row_attachment_mode !=
            "full-inherited-pack" ||
        options.global_gini_tree_row_timing_mode != "deferred" ||
        options.global_gini_tree_native_mip_start ||
        options.global_gini_tree_presolve != "off" ||
        options.global_gini_tree_search != "traditional") {
        reason = "c6_static_row_or_s0_f0_contract_mismatch";
        return false;
    }
    reason = std::string(first_class_k1
        ? "accepted_first_class_k1_am_sf_exact_contract_with_"
        : "accepted_round31_c6_frozen_exact_contract_with_") +
        options.round34_c6_startup_variant + "_round36_" + causal +
        "_round37_" + geometry_policy + "_round40_" + coarse_start +
        "_ub_geometry_" + ub_geometry + "_round41_" + static_segmented +
        "_root_reference_" + root_reference + "_round42_static_" +
        round42_static + "_siblings_" + round42_siblings +
        "_round43_" + options.round43_envelope_refinement +
        "_round44_" + options.round44_envelope_tail_repair +
        "_round45_" + options.round45_adaptive_parametric_partition;
    return true;
}

void copyPaperBackendStats(SolveResult& result,
                           const FixedIntervalMipBackendStats& stats) {
    result.gurobi_threads_requested = stats.threads_requested;
    result.gurobi_threads_set_return_code = stats.threads_set_return_code;
    result.gurobi_threads_get_return_code = stats.threads_get_return_code;
    result.gurobi_threads_effective = stats.threads_effective;
    result.gurobi_presolve_requested = stats.presolve_requested;
    result.gurobi_presolve_set_return_code = stats.presolve_set_return_code;
    result.gurobi_presolve_get_return_code = stats.presolve_get_return_code;
    result.gurobi_presolve_effective = stats.presolve_effective;
    result.gurobi_seed_requested = stats.seed_requested;
    result.gurobi_seed_set_return_code = stats.seed_set_return_code;
    result.gurobi_seed_get_return_code = stats.seed_get_return_code;
    result.gurobi_seed_effective = stats.seed_effective;
    result.gurobi_mip_gap_requested = stats.mip_gap_requested;
    result.gurobi_mip_gap_set_return_code = stats.mip_gap_set_return_code;
    result.gurobi_mip_gap_get_return_code = stats.mip_gap_get_return_code;
    result.gurobi_mip_gap_effective = stats.mip_gap_effective;
    result.gurobi_mip_gap_abs_requested = stats.mip_gap_abs_requested;
    result.gurobi_mip_gap_abs_set_return_code =
        stats.mip_gap_abs_set_return_code;
    result.gurobi_mip_gap_abs_get_return_code =
        stats.mip_gap_abs_get_return_code;
    result.gurobi_mip_gap_abs_effective = stats.mip_gap_abs_effective;
    result.external_gini_tree_backend_parameter_roundtrip_valid =
        stats.parameter_roundtrip_valid;
    result.external_gini_tree_environment_count = stats.environment_count;
    result.external_gini_tree_model_count = stats.model_count;
    result.external_gini_tree_model_read_count = stats.model_read_count;
    result.external_gini_tree_optimize_count = stats.optimize_count;
    result.external_gini_tree_attempt_count = stats.optimize_count;
    result.external_gini_tree_lp_relaxation_count =
        stats.lp_relaxation_optimize_count;
    result.external_gini_tree_lp_optimize_count =
        stats.lp_relaxation_optimize_count;
    result.external_gini_tree_partial_mip_optimize_count =
        stats.partial_bound_target_mip_optimize_count;
    result.external_gini_tree_partial_mip_bound_event_count =
        stats.native_bound_event_count;
    result.external_gini_tree_partial_mip_target_reached_count =
        stats.native_bound_target_reached_count;
    result.external_gini_tree_terminal_mip_optimize_count =
        stats.terminal_mip_optimize_count;
    result.external_gini_tree_model_free_count = stats.model_free_count;
    result.external_gini_tree_environment_free_count =
        stats.environment_free_count;
    result.external_gini_tree_same_leaf_resume_count =
        stats.same_leaf_resume_count;
    result.external_gini_tree_fresh_restart_count = stats.fresh_restart_count;
    result.external_gini_tree_child_restart_count = stats.child_restart_count;
    result.external_gini_tree_reset_call_count = stats.reset_call_count;
    result.external_gini_tree_presolve_execution_count =
        stats.presolve_execution_count;
    result.external_gini_tree_root_relaxation_execution_count =
        stats.root_relaxation_execution_count;
    result.external_gini_tree_in_memory_model_reuse_count =
        stats.in_memory_model_reuse_count;
    result.external_gini_tree_explicit_leaf_model_discard_count =
        stats.explicit_leaf_model_discard_count;
    result.external_gini_tree_integer_domain_restore_count =
        stats.integer_domain_restore_count;
    if (round128InclusiveRoot()) {
        result.external_gini_tree_warm_start_candidate_count = stats.warm_start_candidate_count;
        result.external_gini_tree_warm_start_complete_count = stats.warm_start_complete_count;
        result.external_gini_tree_warm_start_submitted_count = stats.warm_start_submitted_count;
        result.external_gini_tree_warm_start_accepted_count = stats.warm_start_accepted_count;
        result.external_gini_tree_warm_start_rejected_count = stats.warm_start_rejected_count;
        result.external_gini_tree_warm_start_unknown_count = stats.warm_start_unknown_count;
    }
    result.external_gini_tree_basis_available_count =
        stats.basis_available_count;
    result.external_gini_tree_basis_mapped_count = stats.basis_mapped_count;
    result.external_gini_tree_basis_submitted_count =
        stats.basis_submitted_count;
    result.external_gini_tree_basis_accepted_count =
        stats.basis_accepted_count;
    result.external_gini_tree_basis_rejected_count =
        stats.basis_rejected_count;
    result.external_gini_tree_model_read_seconds =
        stats.cumulative_model_read_seconds;
    result.external_gini_tree_solver_seconds =
        stats.cumulative_solver_runtime_seconds;
    result.external_gini_tree_work = stats.cumulative_work;
    result.external_gini_tree_lp_work = stats.cumulative_lp_work;
    result.external_gini_tree_partial_mip_work =
        stats.cumulative_partial_bound_target_mip_work;
    result.external_gini_tree_terminal_mip_work =
        stats.cumulative_terminal_mip_work;
    result.external_gini_tree_nodes = stats.cumulative_nodes;
    result.external_gini_tree_simplex_iterations =
        stats.cumulative_simplex_iterations;
    result.external_gini_tree_barrier_iterations =
        stats.cumulative_barrier_iterations;
    result.external_gini_tree_peak_memory_gb = stats.peak_memory_gb;
}

} // namespace

PaperLpSplitDecision evaluatePaperLpSplitDecision(
    double parent_lower_bound,
    const PaperLpResult& left,
    const PaperLpResult& right,
    double certificate_tolerance) {
    PaperLpSplitDecision decision;
    const double tolerance = std::max(0.0, certificate_tolerance);
    if (!std::isfinite(parent_lower_bound)) {
        decision.reason = "nonfinite_parent_lp_bound";
        return decision;
    }
    auto validChild = [](const PaperLpResult& child) {
        return child.terminal_valid && (child.infeasible ||
            (child.optimal && child.bound_available &&
             std::isfinite(child.lower_bound)));
    };
    if (!validChild(left) || !validChild(right)) {
        decision.reason = "child_lp_not_terminal_valid";
        return decision;
    }
    decision.valid = true;
    decision.child_infeasibility_trigger = left.infeasible || right.infeasible;
    double post = std::numeric_limits<double>::infinity();
    if (!left.infeasible) post = std::min(post, left.lower_bound);
    if (!right.infeasible) post = std::min(post, right.lower_bound);
    decision.post_split_lower_bound = post;
    decision.strict_bound_improvement_trigger =
        std::isfinite(post) && post > parent_lower_bound + tolerance;
    decision.should_split = decision.child_infeasibility_trigger ||
        decision.strict_bound_improvement_trigger;
    decision.reason = decision.child_infeasibility_trigger
        ? "child_lp_infeasible"
        : (decision.strict_bound_improvement_trigger
            ? "strict_child_lp_bound_improvement"
            : "no_certified_one_level_lp_benefit");
    return decision;
}

C5BoundTargetSplitDecision evaluateC5BoundTargetSplitDecision(
    double parent_lower_bound,
    double verified_upper_bound,
    const PaperLpResult& left,
    const PaperLpResult& right,
    double normalized_split_threshold,
    double certificate_tolerance) {
    C5BoundTargetSplitDecision decision;
    const double tolerance = std::max(0.0, certificate_tolerance);
    if (!std::isfinite(parent_lower_bound) ||
        !std::isfinite(verified_upper_bound) ||
        verified_upper_bound + tolerance < parent_lower_bound ||
        !std::isfinite(normalized_split_threshold) ||
        normalized_split_threshold < 0.0 ||
        normalized_split_threshold > 1.0) {
        decision.reason = "invalid_c5_bound_target_inputs";
        return decision;
    }
    auto validChild = [](const PaperLpResult& child) {
        return child.terminal_valid && (child.infeasible ||
            (child.optimal && child.bound_available &&
             std::isfinite(child.lower_bound)));
    };
    if (!validChild(left) || !validChild(right)) {
        decision.reason = "child_lp_not_terminal_valid";
        return decision;
    }
    decision.valid = true;
    decision.child_infeasibility_trigger = left.infeasible || right.infeasible;
    double post = std::numeric_limits<double>::infinity();
    if (!left.infeasible) post = std::min(post, left.lower_bound);
    if (!right.infeasible) post = std::min(post, right.lower_bound);
    decision.post_split_lower_bound = post;
    if (decision.child_infeasibility_trigger) {
        decision.split_immediately = true;
        decision.normalized_disjunction_gain =
            std::numeric_limits<double>::infinity();
        decision.reason = "complete_child_lp_infeasibility";
        return decision;
    }
    const double gain = post - parent_lower_bound;
    if (gain <= tolerance) {
        decision.decline_split_and_solve_parent = true;
        decision.reason = "no_strict_child_disjunction_gain";
        return decision;
    }
    const double proof_gap = std::max(
        verified_upper_bound - parent_lower_bound,
        std::max(tolerance, 1e-12));
    decision.normalized_disjunction_gain = gain / proof_gap;
    if (decision.normalized_disjunction_gain + 1e-15 >=
        normalized_split_threshold) {
        decision.split_immediately = true;
        decision.reason = "normalized_child_disjunction_gain_reaches_rho";
    } else {
        decision.run_parent_bound_target_phase = true;
        decision.parent_native_bound_target = post;
        decision.reason =
            "small_positive_disjunction_gain_requires_parent_native_target";
    }
    return decision;
}

C6FrontierDecision evaluateC6FrontierDecision(
    double current_leaf_bound,
    const std::vector<double>& other_relevant_leaf_bounds,
    double certificate_tolerance,
    bool frontier_milestone_already_reached) {
    C6FrontierDecision decision;
    const double tolerance = std::max(0.0, certificate_tolerance);
    if (!std::isfinite(current_leaf_bound)) {
        decision.reason = "nonfinite_current_leaf_bound";
        return decision;
    }
    double next_strict_bound = std::numeric_limits<double>::infinity();
    for (double bound : other_relevant_leaf_bounds) {
        if (!std::isfinite(bound)) {
            decision.reason = "nonfinite_other_relevant_leaf_bound";
            return decision;
        }
        if (bound + tolerance < current_leaf_bound) {
            decision.valid = true;
            decision.requeue_without_native = true;
            decision.reason = "selected_leaf_no_longer_controlling";
            return decision;
        }
        if (bound > current_leaf_bound + tolerance) {
            next_strict_bound = std::min(next_strict_bound, bound);
        }
    }
    decision.valid = true;
    if (frontier_milestone_already_reached) {
        decision.allow_child_lookahead = true;
        decision.reason =
            "frontier_milestone_already_reached_lazy_child_recheck";
        return decision;
    }
    if (std::isfinite(next_strict_bound)) {
        decision.run_native_target = true;
        decision.native_bound_target = next_strict_bound;
        decision.reason = "next_strict_frontier_bound_target";
    } else {
        decision.allow_child_lookahead = true;
        decision.reason =
            other_relevant_leaf_bounds.empty()
                ? "single_relevant_leaf_no_frontier_target"
                : "lowest_frontier_plateau_has_no_higher_target";
    }
    return decision;
}

C6CurrentSplitDecision evaluateC6CurrentSplitDecision(
    double current_parent_bound,
    double verified_upper_bound,
    const PaperLpResult& left,
    const PaperLpResult& right,
    double normalized_split_threshold,
    double certificate_tolerance) {
    return evaluateC6CurrentSplitDecision(
        current_parent_bound, verified_upper_bound, verified_upper_bound,
        "proof", left, right, normalized_split_threshold,
        certificate_tolerance);
}

C6CurrentSplitDecision evaluateC6CurrentSplitDecision(
    double current_parent_bound,
    double proof_upper_bound,
    double anchor_upper_bound,
    const std::string& normalization_source,
    const PaperLpResult& left,
    const PaperLpResult& right,
    double normalized_split_threshold,
    double certificate_tolerance) {
    C6CurrentSplitDecision decision;
    const double tolerance = std::max(0.0, certificate_tolerance);
    if ((normalization_source != "proof" &&
         normalization_source != "anchor") ||
        !std::isfinite(proof_upper_bound) ||
        !std::isfinite(anchor_upper_bound) ||
        anchor_upper_bound + tolerance < proof_upper_bound) {
        decision.reason = "invalid_c6_normalization_configuration";
        return decision;
    }
    const double normalization_upper_bound =
        normalization_source == "anchor"
            ? anchor_upper_bound : proof_upper_bound;
    const C5BoundTargetSplitDecision base =
        evaluateC5BoundTargetSplitDecision(
            current_parent_bound, normalization_upper_bound, left, right,
            normalized_split_threshold, certificate_tolerance);
    if (!base.valid) {
        decision.reason = "invalid_current_split_inputs:" + base.reason;
        return decision;
    }
    decision.valid = true;
    decision.child_infeasibility_trigger =
        base.child_infeasibility_trigger;
    decision.post_split_lower_bound = base.post_split_lower_bound;
    decision.normalized_disjunction_gain =
        base.normalized_disjunction_gain;
    decision.b_plus = base.post_split_lower_bound;
    decision.normalization_source = normalization_source;
    decision.normalization_upper_bound = normalization_upper_bound;
    if (base.child_infeasibility_trigger) {
        decision.eta_proof = std::numeric_limits<double>::infinity();
        decision.eta_anchor = std::numeric_limits<double>::infinity();
    } else {
        const double gain = std::max(
            0.0, base.post_split_lower_bound - current_parent_bound);
        decision.eta_proof = gain / std::max(
            1e-7, proof_upper_bound - current_parent_bound);
        decision.eta_anchor = gain / std::max(
            1e-7, anchor_upper_bound - current_parent_bound);
    }
    if (base.split_immediately) {
        decision.split_immediately = true;
        decision.reason = base.child_infeasibility_trigger
            ? "current_complete_child_infeasibility"
            : "current_normalized_child_gain_reaches_rho";
    } else if (base.run_parent_bound_target_phase) {
        decision.run_child_bound_target = true;
        decision.child_bound_target = base.parent_native_bound_target;
        decision.reason = "current_small_child_gain_target";
    } else if (base.decline_split_and_solve_parent) {
        decision.launch_exact_closure = true;
        decision.reason = "current_child_gain_not_strict";
    } else {
        decision.valid = false;
        decision.reason = "unclassified_current_split_decision";
    }
    return decision;
}

C6CurrentSplitDecision evaluateC6AdaptiveMassSplitDecision(
    double current_parent_bound,
    double verified_upper_bound,
    const PaperLpResult& left,
    const PaperLpResult& right,
    double tau,
    double certificate_tolerance,
    bool contraction_enabled) {
    C6CurrentSplitDecision decision;
    decision.adaptive_mass_enabled = true;
    decision.contraction_enabled = contraction_enabled;
    const double tolerance = std::max(0.0, certificate_tolerance);
    if (!std::isfinite(current_parent_bound) ||
        !std::isfinite(verified_upper_bound) ||
        verified_upper_bound + tolerance < current_parent_bound ||
        !std::isfinite(tau) || tau < 0.0 || tau > 1.0) {
        decision.reason = "invalid_adaptive_mass_inputs";
        return decision;
    }
    auto validChild = [](const PaperLpResult& child) {
        return child.terminal_valid && (child.infeasible ||
            (child.optimal && child.bound_available &&
             std::isfinite(child.lower_bound)));
    };
    if (!validChild(left) || !validChild(right)) {
        decision.reason = "adaptive_mass_child_lp_not_terminal_valid";
        return decision;
    }
    decision.valid = true;
    decision.normalization_source = "proof";
    decision.normalization_upper_bound = verified_upper_bound;
    decision.child_infeasibility_trigger = left.infeasible || right.infeasible;
    if (decision.child_infeasibility_trigger) {
        decision.normalized_disjunction_gain =
            std::numeric_limits<double>::infinity();
        decision.eta_proof = std::numeric_limits<double>::infinity();
        decision.eta_anchor = std::numeric_limits<double>::infinity();
        if (!contraction_enabled) {
            decision.split_immediately = true;
            decision.reason = "adaptive_mass_preserve_child_infeasibility_split";
            return decision;
        }
        if (left.infeasible && right.infeasible) {
            decision.post_split_lower_bound =
                std::numeric_limits<double>::infinity();
            decision.b_plus = decision.post_split_lower_bound;
            decision.close_parent_infeasible = true;
            decision.reason = "adaptive_mass_both_children_strictly_infeasible";
            return decision;
        }
        decision.contract_single_child = true;
        decision.feasible_child_index = left.infeasible ? 1 : 0;
        decision.infeasible_child_index = left.infeasible ? 0 : 1;
        decision.post_split_lower_bound = left.infeasible
            ? right.lower_bound : left.lower_bound;
        decision.b_plus = decision.post_split_lower_bound;
        decision.reason = left.infeasible
            ? "adaptive_mass_contract_strict_infeasible_left_child"
            : "adaptive_mass_contract_strict_infeasible_right_child";
        return decision;
    }

    const double proof_gap = std::max(
        verified_upper_bound - current_parent_bound,
        std::max(tolerance, 1e-12));
    decision.g_left_raw =
        (left.lower_bound - current_parent_bound) / proof_gap;
    decision.g_right_raw =
        (right.lower_bound - current_parent_bound) / proof_gap;
    auto clip = [](double value) {
        return std::min(1.0, std::max(0.0, value));
    };
    decision.g_left = clip(decision.g_left_raw);
    decision.g_right = clip(decision.g_right_raw);
    decision.adaptive_eta = std::min(decision.g_left, decision.g_right);
    decision.adaptive_mu = (decision.g_left + decision.g_right) / 2.0;
    decision.adaptive_mass_score =
        decision.adaptive_eta * decision.adaptive_mu;
    const double epsilon_mass = std::max(tolerance, 1e-12);
    decision.adaptive_rho = std::min(
        1.0, tau / std::max(decision.adaptive_mu, epsilon_mass));
    const double scale = std::max({
        1.0, std::fabs(current_parent_bound), std::fabs(left.lower_bound),
        std::fabs(right.lower_bound), std::fabs(verified_upper_bound)});
    const double bound_tolerance = std::max(
        tolerance, 32.0 * std::numeric_limits<double>::epsilon() * scale);
    decision.adaptive_score_tolerance = std::min(
        1.0, bound_tolerance / proof_gap +
            32.0 * std::numeric_limits<double>::epsilon());
    decision.post_split_lower_bound =
        std::min(left.lower_bound, right.lower_bound);
    decision.b_plus = decision.post_split_lower_bound;
    decision.normalized_disjunction_gain = decision.adaptive_eta;
    decision.eta_proof = decision.adaptive_eta;
    decision.eta_anchor = decision.adaptive_eta;
    if (decision.post_split_lower_bound <=
        current_parent_bound + tolerance) {
        decision.launch_exact_closure = true;
        decision.reason = "adaptive_mass_no_strict_child_improvement";
    } else if (decision.adaptive_mass_score +
                   decision.adaptive_score_tolerance >= tau) {
        decision.split_immediately = true;
        decision.reason = "adaptive_mass_score_reaches_tau";
    } else {
        decision.run_child_bound_target = true;
        decision.child_bound_target = decision.post_split_lower_bound;
        decision.reason = "adaptive_mass_score_below_tau_native_target";
    }
    return decision;
}

PaperTerminalMipDecision evaluatePaperTerminalMipDecision(
    const FixedIntervalMipOutcome& outcome) {
    PaperTerminalMipDecision decision;
    if (!outcome.attempted || !outcome.available ||
        !outcome.solver_finalization_reached ||
        !outcome.model_fingerprint_matches_request ||
        !outcome.exact_zero_gap_roundtrip ||
        !outcome.feasibility_consistency_gate || !outcome.terminal_mip) {
        decision.reason = "terminal_mip_engineering_gate_failed";
        return decision;
    }
    if (outcome.optimal && !outcome.native_bound_available) {
        decision.reason = "optimal_terminal_mip_missing_native_bound";
        return decision;
    }
    if(nativeOptimalPhysicalGapOpen(outcome)) {
        decision.valid=true;decision.leave_open_and_stop=true;
        decision.reason="native_optimal_physical_gap_open";return decision;
    }
    if (outcome.optimal || outcome.infeasible) {
        decision.valid = true;
        decision.close_leaf = true;
        decision.reason = outcome.infeasible
            ? "native_terminal_mip_infeasible"
            : "native_terminal_mip_optimal";
        return decision;
    }
    if (outcome.interrupted) {
        decision.valid = true;
        decision.leave_open_and_stop = true;
        decision.reason = outcome.round107_open_stop ? outcome.round107_local_reason : "global_deadline_interrupted_terminal_mip";
        return decision;
    }
    decision.reason = "unsupported_terminal_mip_status";
    return decision;
}

SolveResult solveRound41RootReference(
    const Instance& instance,
    const SolveOptions& options,
    const SolveResult& verified_seed,
    double root_gamma_L,
    double root_gamma_U,
    SolveResult result,
    std::unique_ptr<FixedIntervalMipBackend> backend,
    const std::filesystem::path& artifact_dir) {
    const Round41StaticK2Geometry geometry =
        makeRound41StaticK2Geometry(root_gamma_L, root_gamma_U, 1e-9);
    result.method = "round41-fixed-interval-root-reference";
    result.frontier_execution_mode = "fixed-interval-root-reference";
    result.certificate_scope = "diagnostic_lp_only";
    result.external_gini_tree_attempted = false;
    result.round41_root_reference_interval =
        options.round41_root_reference_interval;
    result.strict_certified_original_problem = false;
    result.strict_certificate_class = "certificate_rejected";
    result.strict_certificate_rejection_reason =
        "diagnostic_root_lp_never_issues_original_problem_certificate";
    result.external_gini_tree_algorithm_arm =
        "R41-ROOT-REFERENCE-" +
        options.round41_root_reference_interval;
    if (!geometry.valid || !backend || !backend->capabilities().available) {
        result.status = "round41_root_reference_invalid_or_unavailable";
        result.round41_static_failure_reason = !geometry.valid
            ? geometry.reason : (backend
                ? backend->capabilities().failure_reason
                : "gurobi_backend_factory_failed");
        return result;
    }

    GiniIntervalGeometry interval{root_gamma_L, root_gamma_U};
    if (options.round41_root_reference_interval == "left") {
        interval = geometry.segments[0];
    } else if (options.round41_root_reference_interval == "right") {
        interval = geometry.segments[1];
    }
    result.round41_static_segmented_gamma_lower = interval.lower;
    result.round41_static_segmented_gamma_upper = interval.upper;
    result.round41_static_segmented_midpoint = geometry.midpoint;
    result.round41_static_segmented_intervals = joinIntervals({interval});

    CanonicalCompactModelSpec spec;
    const Round50IntervalMipPolicy root_reference_policy =
        parseRound50IntervalMipPolicy(
            options.external_gini_interval_mip_policy);
    spec.round51_subset_duration_big_m =
        root_reference_policy.subset_duration_big_m;
    spec.station_state_formulation =
        root_reference_policy.station_state_formulation;
    spec.sparse_family_removal =
        root_reference_policy.sparse_family_removal;
    spec.strengthened = true;
    spec.interval_restricted = true;
    spec.gamma_L = interval.lower;
    spec.gamma_U = interval.upper;
    spec.add_verified_incumbent_row = true;
    spec.verified_incumbent = verified_seed.objective;
    spec.incumbent_epsilon = 0.0;
    const std::filesystem::path model_path = artifact_dir / "models" /
        ("root-reference-" + options.round41_root_reference_interval + ".lp");
    const auto build_started = PaperClock::now();
    const CanonicalCompactModelArtifact artifact =
        writeCanonicalCompactModel(instance, options, model_path, spec);
    result.round41_static_model_build_seconds =
        std::chrono::duration<double>(
            PaperClock::now() - build_started).count();
    result.round41_static_segmented_model_path = artifact.path.string();
    result.round41_static_segmented_model_sha256 = artifact.sha256;
    result.round41_static_segmented_model_scope = artifact.model_scope;
    if (!artifact.written) {
        result.status = "round41_root_reference_model_build_failed";
        result.round41_static_failure_reason = artifact.failure_reason;
        backend->release();
        copyPaperBackendStats(result, backend->stats());
        return result;
    }

    double remaining = processDeadlineConfigured(options)
        ? processWorkRemainingSeconds(options) : options.solve_time_limit;
    if (!(remaining > 0.0)) {
        result.status = "round41_root_reference_global_deadline";
        result.round41_static_failure_reason = "no_root_lp_time_remaining";
        backend->release();
        copyPaperBackendStats(result, backend->stats());
        return result;
    }
    FixedIntervalMipRequest request;
    request.interval_mip_policy =
        options.external_gini_interval_mip_policy;
    request.solve_kind = FixedIntervalSolveKind::PaperLpRelaxation;
    request.leaf_id = "round41_root_reference_" +
        options.round41_root_reference_interval;
    request.gamma_L = interval.lower;
    request.gamma_U = interval.upper;
    request.verified_cutoff = verified_seed.objective;
    request.global_deadline_remaining_seconds = remaining;
    request.new_leaf = true;
    request.warm_start_enabled = false;
    request.canonical_model_path = artifact.path;
    request.canonical_model_fingerprint = artifact.sha256;
    request.canonical_model_scope = artifact.model_scope;
    request.canonical_row_signature = artifact.row_signature;
    request.native_log_path = artifact_dir / "native_logs" /
        ("root-reference-" + options.round41_root_reference_interval +
         ".gurobi.log");
    request.incremental_model_reuse_enabled = false;
    request.retain_model_after_solve = false;
    const FixedIntervalMipOutcome outcome = backend->solve(request);
    backend->release();
    const FixedIntervalMipBackendStats stats = backend->stats();
    copyPaperBackendStats(result, stats);

    result.round41_static_model_read_seconds = outcome.model_read_seconds;
    result.round41_static_model_variables = outcome.model_variable_count;
    result.round41_static_model_linear_constraints =
        outcome.model_linear_constraint_count;
    result.round41_static_model_nonzeros = outcome.model_nonzero_count;
    result.round41_static_model_binary_variables =
        outcome.model_binary_variable_count;
    result.round41_static_model_integer_variables =
        outcome.model_integer_variable_count;
    result.round41_static_model_continuous_variables =
        outcome.model_continuous_variable_count;
    result.round41_static_model_general_constraints =
        outcome.model_general_constraint_count;
    result.round41_static_presolved_size_available =
        outcome.presolved_model_size_available;
    result.round41_static_presolved_rows = outcome.presolved_row_count;
    result.round41_static_presolved_columns = outcome.presolved_column_count;
    result.round41_static_presolved_nonzeros = outcome.presolved_nonzero_count;
    result.round41_static_optimize_count = stats.optimize_count;
    result.round41_static_root_lp_bound_available =
        outcome.lp_relaxation && outcome.native_bound_available;
    result.round41_static_root_lp_bound = outcome.native_bound;
    result.round41_static_lp_diagnostics_available =
        outcome.lp_solution_diagnostics_available;
    result.round41_static_route_binary_fractionality =
        outcome.route_binary_fractionality;
    result.round41_static_visit_binary_fractionality =
        outcome.visit_binary_fractionality;
    result.round41_static_inventory_bit_fractionality =
        outcome.inventory_bit_fractionality;
    result.round41_static_mccormick_ambiguity = outcome.mccormick_ambiguity;
    result.round41_static_solver_runtime_seconds =
        outcome.solver_runtime_seconds;
    result.round41_static_solver_work = outcome.work;
    result.round41_static_solver_nodes = outcome.nodes;
    result.round41_static_peak_memory_gb = outcome.memory_gb;
    result.round41_static_native_status = outcome.native_status;
    result.round41_static_native_status_code = outcome.native_status_code;
    result.round41_static_native_bound_available =
        outcome.native_bound_available;
    result.round41_static_native_bound = outcome.native_bound;
    result.round41_static_parameter_roundtrip_valid =
        stats.parameter_roundtrip_valid && outcome.exact_zero_gap_roundtrip;
    result.round41_static_segmented_technical_feasible =
        outcome.attempted && outcome.available &&
        outcome.solver_finalization_reached &&
        outcome.model_fingerprint_matches_request &&
        outcome.lp_terminal_valid && outcome.native_bound_available &&
        outcome.lp_solution_diagnostics_available &&
        result.round41_static_parameter_roundtrip_valid;
    result.routes = verified_seed.routes;
    result.verification = verifySolution(
        instance, result.routes, options.lambda);
    result.objective = result.verification.objective;
    result.G = result.verification.G;
    result.P = result.verification.P;
    result.final_inventory = result.verification.final_inventory;
    result.lower_bound = outcome.native_bound_available
        ? outcome.native_bound : 0.0;
    result.upper_bound = verified_seed.objective;
    result.gap = std::max(
        0.0, (result.upper_bound - result.lower_bound) /
            std::max(1e-12, std::fabs(result.upper_bound)));
    result.round41_static_original_verifier_passed =
        result.verification.original_solution_feasible &&
        result.verification.original_objective_recomputed &&
        result.verification.errors.empty();
    result.status = result.round41_static_segmented_technical_feasible
        ? "round41_root_reference_complete"
        : "round41_root_reference_failed";
    result.round41_static_failure_reason =
        result.round41_static_segmented_technical_feasible
            ? "none" : (outcome.failure_reason.empty()
                ? "root_reference_gate_failed" : outcome.failure_reason);
    return result;
}

SolveResult solveStaticSegmentedGini(
    const Instance& instance,
    const SolveOptions& options,
    const SolveResult& verified_seed,
    double root_gamma_L,
    double root_gamma_U,
    SolveResult result,
    std::unique_ptr<FixedIntervalMipBackend> backend,
    const std::filesystem::path& artifact_dir) {
    const auto started = PaperClock::now();
    const bool round42 = options.round42_static_architecture != "off";
    const std::string architecture = round42
        ? options.round42_static_architecture
        : options.round41_static_segmented_gini;
    const std::string solve_mode = round42
        ? options.round42_static_solve
        : options.round41_static_segmented_solve;
    std::string geometry_reason;
    std::vector<GiniIntervalGeometry> segments;
    GiniIntervalGeometry block_union{root_gamma_L, root_gamma_U};
    bool common_row_factoring = false;
    bool hierarchical_selectors = false;
    bool full_global_cover = true;
    if (round42) {
        const std::vector<GiniIntervalGeometry> quarters =
            makeEqualStaticSegments(
                root_gamma_L, root_gamma_U, 4, 1e-9,
                &geometry_reason);
        if (!quarters.empty()) {
            if (architecture == "st-k4-p-core" ||
                architecture == "st-k4-p-core-hierarchical" ||
                architecture == "st-k4-p-core-factored") {
                segments = quarters;
                hierarchical_selectors = architecture ==
                    "st-k4-p-core-hierarchical";
                common_row_factoring = architecture ==
                    "st-k4-p-core-factored";
            } else if (architecture == "external-k2-left") {
                block_union = {quarters[0].lower, quarters[1].upper};
                segments = {block_union};
                full_global_cover = false;
            } else if (architecture == "external-k2-right") {
                block_union = {quarters[2].lower, quarters[3].upper};
                segments = {block_union};
                full_global_cover = false;
            } else if (architecture == "paired-k4-lower" ||
                       architecture == "paired-k4-lower-factored") {
                block_union = {quarters[0].lower, quarters[1].upper};
                segments = {quarters[0], quarters[1]};
                full_global_cover = false;
                common_row_factoring = architecture ==
                    "paired-k4-lower-factored";
            } else if (architecture == "paired-k4-upper" ||
                       architecture == "paired-k4-upper-factored") {
                block_union = {quarters[2].lower, quarters[3].upper};
                segments = {quarters[2], quarters[3]};
                full_global_cover = false;
                common_row_factoring = architecture ==
                    "paired-k4-upper-factored";
            }
        }
    } else {
        segments = makeEqualStaticSegments(
            root_gamma_L, root_gamma_U, 2, 1e-9, &geometry_reason);
    }
    SolveOptions block_options = options;
    block_options.interval_row_factory_round19 = true;
    const StaticSegmentedBlockSpec block_spec =
        makeStaticSegmentedBlockSpec(
            instance, block_options, block_union, segments,
            verified_seed.objective, 0.0,
            round42 ? "st-k2-p-core" : architecture,
            common_row_factoring, hierarchical_selectors, 1e-9);
    result.method = round42
        ? "round42-static-segmented-block"
        : "round41-static-segmented-gini";
    result.frontier_execution_mode = "static-single-tree-segmented";
    result.certificate_scope = full_global_cover
        ? "original_global_static_segmented_mip"
        : "exact_static_segmented_subrange_block";
    result.external_gini_tree_attempted = false;
    result.round41_static_segmented_attempted = true;
    result.round41_static_segmented_gini = round42
        ? "st-k2-p-core" : architecture;
    result.round41_static_segmented_solve = solve_mode;
    result.round41_static_segmented_gamma_lower = block_union.lower;
    result.round41_static_segmented_gamma_upper = block_union.upper;
    result.round41_static_segmented_midpoint =
        block_union.lower + 0.5 * (block_union.upper - block_union.lower);
    result.round41_static_segmented_intervals = joinIntervals(segments);
    result.round41_static_segmented_coverage_valid = block_spec.valid &&
        exactIntervalCoverage(
            block_union, segments, 1e-9);
    result.external_gini_tree_algorithm_arm = round42
        ? "R42-" + architecture
        : (architecture == "st-k2-i"
            ? "R41-ST-K2-I"
            : (architecture == "st-k2-p-core"
                ? "R41-ST-K2-P-CORE"
                : "R41-ST-K2-P-EXTENDED"));
    result.external_gini_tree_implementation_boundary =
        "one deterministic canonical static K2 model; every selector, "
        "indicator, perspective auxiliary, and strengthening row is present "
        "before optimize; no callback-created nodes or model mutation";
    result.external_gini_tree_selector_variable_count =
        static_cast<long long>(segments.size());
    result.external_gini_tree_contract_initial_interval_count =
        static_cast<long long>(segments.size());
    result.external_gini_tree_active_initial_intervals =
        result.round41_static_segmented_intervals;
    result.external_gini_tree_root_coverage_valid =
        result.round41_static_segmented_coverage_valid;
    result.strict_certified_original_problem = false;
    result.strict_certificate_class = "certificate_rejected";
    result.strict_certificate_rejection_reason =
        "round41_static_segmented_not_finalized";
    result.round42_static_architecture = options.round42_static_architecture;
    result.round42_static_solve = options.round42_static_solve;
    result.round42_static_attempted = round42;
    result.round42_block_full_global_cover = round42 && full_global_cover;
    result.round42_block_union_lower = block_union.lower;
    result.round42_block_union_upper = block_union.upper;
    result.round42_block_intervals = joinIntervals(segments);
    result.round42_common_row_factoring = common_row_factoring;
    result.round42_hierarchical_selectors = hierarchical_selectors;
    result.round42_static_model_identity =
        block_spec.deterministic_model_identity;
    if (!block_spec.valid ||
        !result.round41_static_segmented_coverage_valid) {
        result.status = "round41_static_segmented_invalid_geometry";
        result.round41_static_failure_reason = block_spec.valid
            ? geometry_reason : block_spec.reason;
        return result;
    }
    if (!backend || !backend->capabilities().available) {
        result.status = "round41_static_segmented_backend_unavailable";
        result.round41_static_failure_reason = backend
            ? backend->capabilities().failure_reason
            : "gurobi_backend_factory_failed";
        return result;
    }

    CanonicalCompactModelSpec spec;
    const Round50IntervalMipPolicy static_policy =
        parseRound50IntervalMipPolicy(
            options.external_gini_interval_mip_policy);
    spec.round51_subset_duration_big_m =
        static_policy.subset_duration_big_m;
    spec.station_state_formulation =
        static_policy.station_state_formulation;
    spec.sparse_family_removal = static_policy.sparse_family_removal;
    spec.strengthened = true;
    spec.interval_restricted = true;
    spec.gamma_L = block_union.lower;
    spec.gamma_U = block_union.upper;
    spec.add_verified_incumbent_row = true;
    spec.verified_incumbent = verified_seed.objective;
    spec.incumbent_epsilon = 0.0;
    spec.static_segmented_gini = round42
        ? "st-k2-p-core" : architecture;
    spec.static_segments = segments;
    spec.static_common_row_factoring = common_row_factoring;
    spec.static_hierarchical_selectors = hierarchical_selectors;
    spec.static_model_identity = block_spec.deterministic_model_identity;
    const std::filesystem::path model_path = artifact_dir / "models" /
        (architecture + ".lp");
    const auto build_started = PaperClock::now();
    const CanonicalCompactModelArtifact artifact =
        writeCanonicalCompactModel(instance, options, model_path, spec);
    result.round41_static_model_build_seconds =
        std::chrono::duration<double>(
            PaperClock::now() - build_started).count();
    result.round41_static_segmented_model_path = artifact.path.string();
    result.round41_static_segmented_model_sha256 = artifact.sha256;
    result.round41_static_segmented_model_scope = artifact.model_scope;
    result.round41_static_segmented_family_encoding =
        artifact.static_family_encoding;
    result.round41_static_segment_count = artifact.static_segment_count;
    result.round41_static_selector_variables =
        artifact.static_selector_variables;
    result.round41_static_perspective_variables =
        artifact.static_perspective_variables;
    result.round41_static_extended_variables =
        artifact.static_extended_variables;
    result.round41_static_indicator_rows = artifact.static_indicator_rows;
    result.round41_static_linear_rows = artifact.static_linear_rows;
    result.round42_factored_unconditional_rows =
        artifact.static_factored_unconditional_rows;
    result.round42_factored_weighted_rhs_rows =
        artifact.static_factored_weighted_rhs_rows;
    result.round42_factored_indicator_rows_removed =
        artifact.static_factored_indicator_rows_removed;
    result.round42_hierarchical_selector_variables =
        artifact.static_hierarchical_selector_variables;
    if (!artifact.written) {
        result.status = "round41_static_segmented_model_build_failed";
        result.round41_static_failure_reason = artifact.failure_reason;
        backend->release();
        copyPaperBackendStats(result, backend->stats());
        return result;
    }

    double remaining = options.solve_time_limit;
    if (processDeadlineConfigured(options)) {
        remaining = processWorkRemainingSeconds(options);
    }
    if (!(remaining > 0.0)) {
        result.status = "round41_static_segmented_global_deadline";
        result.round41_static_failure_reason =
            "no_exact_phase_time_remaining";
        backend->release();
        copyPaperBackendStats(result, backend->stats());
        return result;
    }
    FixedIntervalMipRequest request;
    request.interval_mip_policy =
        options.external_gini_interval_mip_policy;
    request.solve_kind = solve_mode == "root-lp"
        ? FixedIntervalSolveKind::PaperLpRelaxation
        : FixedIntervalSolveKind::PaperTerminalMip;
    request.leaf_id = round42 ? "round42_" + architecture
                              : "round41_static_k2";
    request.gamma_L = block_union.lower;
    request.gamma_U = block_union.upper;
    request.verified_cutoff = verified_seed.objective;
    request.global_deadline_remaining_seconds = remaining;
    request.new_leaf = true;
    request.warm_start_enabled = false;
    request.canonical_model_path = artifact.path;
    request.canonical_model_fingerprint = artifact.sha256;
    request.canonical_model_scope = artifact.model_scope;
    request.canonical_row_signature = artifact.row_signature;
    request.native_log_path = artifact_dir / "native_logs" /
        (architecture + "_" + solve_mode + ".gurobi.log");
    request.incremental_model_reuse_enabled = false;
    request.retain_model_after_solve = false;
    request.capture_native_bound_events = true;
    const FixedIntervalMipOutcome outcome = backend->solve(request);
    backend->release();
    const FixedIntervalMipBackendStats backend_stats = backend->stats();
    copyPaperBackendStats(result, backend_stats);

    result.round41_static_model_read_seconds = outcome.model_read_seconds;
    result.round41_static_model_variables = outcome.model_variable_count;
    result.round41_static_model_linear_constraints =
        outcome.model_linear_constraint_count;
    result.round41_static_model_nonzeros = outcome.model_nonzero_count;
    result.round41_static_model_binary_variables =
        outcome.model_binary_variable_count;
    result.round41_static_model_integer_variables =
        outcome.model_integer_variable_count;
    result.round41_static_model_continuous_variables =
        outcome.model_continuous_variable_count;
    result.round41_static_model_general_constraints =
        outcome.model_general_constraint_count;
    result.round41_static_presolved_size_available =
        outcome.presolved_model_size_available;
    result.round41_static_presolved_rows = outcome.presolved_row_count;
    result.round41_static_presolved_columns = outcome.presolved_column_count;
    result.round41_static_presolved_nonzeros = outcome.presolved_nonzero_count;
    result.round41_static_optimize_count = backend_stats.optimize_count;
    result.round41_static_integer_proof_job_count =
        backend_stats.terminal_mip_optimize_count;
    result.round41_static_one_native_mip_job =
        solve_mode == "mip" &&
        backend_stats.optimize_count == 1 &&
        backend_stats.terminal_mip_optimize_count == 1 &&
        backend_stats.lp_relaxation_optimize_count == 0 &&
        backend_stats.model_count == 1 &&
        backend_stats.model_free_count == 1 &&
        backend_stats.environment_count == 1 &&
        backend_stats.environment_free_count == 1;
    result.round41_static_root_lp_bound_available =
        outcome.lp_relaxation && outcome.native_bound_available;
    result.round41_static_root_lp_bound = outcome.native_bound;
    result.round41_static_lp_diagnostics_available =
        outcome.lp_solution_diagnostics_available;
    result.round41_static_route_binary_fractionality =
        outcome.route_binary_fractionality;
    result.round41_static_visit_binary_fractionality =
        outcome.visit_binary_fractionality;
    result.round41_static_inventory_bit_fractionality =
        outcome.inventory_bit_fractionality;
    result.round41_static_selector_binary_fractionality =
        outcome.selector_binary_fractionality;
    result.round41_static_mccormick_ambiguity =
        outcome.mccormick_ambiguity;
    result.round41_static_segmented_mccormick_ambiguity =
        outcome.segmented_mccormick_ambiguity;
    result.round41_static_solver_runtime_seconds =
        outcome.solver_runtime_seconds;
    result.round41_static_solver_work = outcome.work;
    result.round41_static_solver_nodes = outcome.nodes;
    result.round41_static_peak_memory_gb = outcome.memory_gb;
    result.round41_static_native_status = outcome.native_status;
    result.round41_static_native_status_code = outcome.native_status_code;
    result.round41_static_native_bound_available =
        outcome.native_bound_available;
    result.round41_static_native_bound = outcome.native_bound;
    result.round41_static_parameter_roundtrip_valid =
        backend_stats.parameter_roundtrip_valid &&
        outcome.exact_zero_gap_roundtrip;
    result.round41_static_segmented_technical_feasible =
        outcome.attempted && outcome.available &&
        outcome.solver_finalization_reached &&
        outcome.model_fingerprint_matches_request &&
        result.round41_static_parameter_roundtrip_valid;

    std::vector<RoutePlan> best_routes = verified_seed.routes;
    double verified_upper = verified_seed.objective;
    if (outcome.incumbent_available &&
        outcome.incumbent_independently_verified &&
        outcome.incumbent_objective < verified_upper + 1e-9) {
        best_routes = outcome.incumbent_routes;
        verified_upper = std::min(verified_upper, outcome.incumbent_objective);
    }
    result.routes = best_routes;
    result.verification = verifySolution(instance, best_routes, options.lambda);
    result.objective = result.verification.objective;
    result.G = result.verification.G;
    result.P = result.verification.P;
    result.final_inventory = result.verification.final_inventory;
    result.lower_bound = outcome.native_bound_available
        ? outcome.native_bound : 0.0;
    result.upper_bound = verified_upper;
    result.external_gini_tree_global_lower_bound = result.lower_bound;
    result.external_gini_tree_verified_upper_bound = verified_upper;
    result.gap = std::fabs(verified_upper) > 1e-12
        ? std::max(0.0, (verified_upper - result.lower_bound) /
                         std::fabs(verified_upper))
        : std::max(0.0, verified_upper - result.lower_bound);
    result.round41_static_original_verifier_passed =
        result.verification.original_solution_feasible &&
        result.verification.original_objective_recomputed &&
        result.verification.errors.empty();

    if (solve_mode == "root-lp") {
        const bool valid_root_lp =
            result.round41_static_segmented_technical_feasible &&
            outcome.lp_terminal_valid && outcome.native_bound_available &&
            outcome.lp_solution_diagnostics_available;
        result.status = valid_root_lp
            ? "round41_static_segmented_root_lp_complete"
            : "round41_static_segmented_root_lp_failed";
        result.round41_static_failure_reason = valid_root_lp
            ? "none" : (outcome.failure_reason.empty()
                ? "root_lp_gate_failed" : outcome.failure_reason);
        result.strict_certificate_rejection_reason =
            "diagnostic_root_lp_never_issues_original_problem_certificate";
    } else {
        const bool exact_infeasible =
            result.round41_static_segmented_technical_feasible &&
            result.round41_static_one_native_mip_job && outcome.infeasible;
        const bool exact_feasible =
            result.round41_static_segmented_technical_feasible &&
            result.round41_static_one_native_mip_job &&
            outcome.native_exact_optimal && outcome.native_bound_available &&
            result.round41_static_original_verifier_passed &&
            std::fabs(outcome.native_bound - result.objective) <=
                1e-7 * std::max(1.0, std::fabs(result.objective));
        const bool exact_native = exact_infeasible || exact_feasible;
        result.round41_static_strict_certificate = exact_native;
        result.round42_block_strict_certificate = round42 && exact_native;
        result.strict_certified_original_problem =
            exact_feasible && full_global_cover;
        result.strict_certificate_class = exact_feasible && full_global_cover
            ? "strict_original_problem_certificate"
            : (exact_native
                ? (exact_infeasible
                    ? "strict_exact_infeasible_subrange_block_certificate"
                    : "strict_exact_subrange_block_certificate")
                            : "certificate_rejected");
        result.strict_certificate_rejection_reason = exact_native
            ? (full_global_cover ? "none"
                                 : "subrange_block_not_global_certificate")
            : (outcome.interrupted
                ? "round41_static_segmented_time_limit"
                : "round41_static_segmented_exactness_gate_failed");
        result.status = exact_native
            ? "optimal"
            : (outcome.interrupted
                ? "round41_static_segmented_time_limit"
                : "round41_static_segmented_failed");
        result.round41_static_failure_reason = exact_native
            ? "none" : (outcome.failure_reason.empty()
                ? result.strict_certificate_rejection_reason
                : outcome.failure_reason);
    }
    (void)started;
    return result;
}

SolveResult solvePaperExternalGiniTree(const Instance& instance,
                                       const SolveOptions& options,
                                       const SolveResult& verified_seed,
                                       double root_gamma_L,
                                       double root_gamma_U) {
    round141ResetRun();
    round144ResetRun();
    round162ResetRun();
    round146ResetRun();
    round148ResetRun();
    round149ResetRun();
    round151ResetRun();
    round153ResetRun();
    round154ResetRun();
    if (options.round92_handling_activation) {
        if (options.external_gini_scheduling !=
                "round31-nonblocking-native-bound" ||
            !options.k1_am_sf_controller_enabled ||
            options.round60_candidate_mode != "off" ||
            options.round61_candidate_mode != "off" ||
            options.round62_threshold_mode != "off" ||
            options.algorithm_preset !=
                "research-round83-vds-equal-net-exchange" ||
            options.method != "gcap-frontier" ||
            options.round88_constructive_only_descent ||
            options.round89_native_ot_b1 || options.round90_lp_g_split)
            throw std::runtime_error("round92_requires_isolated_c6_k1_ensc");
        const Verification admitted = round92AdmitWitness(
            instance, verified_seed.routes, options.lambda,
            verified_seed.objective);
        if (admitted.objective != verified_seed.objective)
            throw std::runtime_error("round92_seed_stale_upper_bound");
    }
    Round92HandlingActivationCache round92_handling_cache;
    const auto started = PaperClock::now();
    auto elapsedTelemetry = [&]() {
        return std::chrono::duration<double>(
            PaperClock::now() - started).count();
    };
    auto globalDeadlineRemaining = [&]() {
        if (processDeadlineConfigured(options)) {
            return processWorkRemainingSeconds(options);
        }
        return options.solve_time_limit > 0.0
            ? options.solve_time_limit - elapsedTelemetry()
            : std::numeric_limits<double>::max();
    };

    const bool c4_incremental =
        options.external_gini_scheduling ==
            "round29-bound-gain-incremental";
    const bool c5_bound_target =
        options.external_gini_scheduling ==
            "round30-dual-bound-target";
    const bool c6_nonblocking =
        options.external_gini_scheduling ==
            "round31-nonblocking-native-bound";
    const bool round37_pilot_prefine = c6_nonblocking &&
        options.round37_c6_geometry_policy == "pilot-weakest-prefine";
    const bool round36_causal = c6_nonblocking &&
        options.round36_c6_causal_arm != "off";
    const bool first_class_k1 = c6_nonblocking &&
        options.k1_am_sf_controller_enabled;
    const int controller_initial_interval_count = first_class_k1
        ? options.initial_gini_interval_count : options.frontier_intervals;
    const int controller_maximum_split_depth = first_class_k1
        ? options.maximum_split_depth : options.frontier_adaptive_max_depth;
    const double controller_minimum_interval_width = first_class_k1
        ? options.minimum_interval_width : options.frontier_adaptive_min_width;
    const int controller_split_factor = first_class_k1
        ? options.split_factor : options.frontier_adaptive_split_factor;
    const double controller_split_threshold = first_class_k1
        ? options.split_threshold : options.round47_c6_adaptive_mass_tau;
    const std::string controller_coarse_policy = first_class_k1
        ? "k1-adaptive" : options.round40_c6_coarse_start;
    const bool round40_coarse_start = c6_nonblocking &&
        (first_class_k1 || options.round40_c6_coarse_start != "off");
    const bool round47_active = c6_nonblocking &&
        (first_class_k1 || options.round47_c6_adaptive_mass != "off");
    const bool round47_contraction = !first_class_k1 && round47_active &&
        options.round47_c6_adaptive_mass == "adaptive-mass-contraction";
    const bool round48_active = c6_nonblocking &&
        options.round48_k1_amf == "k1-amf";
    const bool round49_active = c6_nonblocking &&
        options.round49_k1_am_rc == "d-rcd";
    const bool round48_counterfactual_active = c6_nonblocking &&
        options.round48_counterfactual_mode != "off";
    const bool round40_nested_dyadic = c6_nonblocking &&
        options.round40_c6_ub_geometry == "nested-dyadic-k4";
    const bool round41_static_segmented = c6_nonblocking &&
        options.round41_static_segmented_gini != "off";
    const bool round41_root_reference = c6_nonblocking &&
        options.round41_root_reference_interval != "off";
    const bool round42_static_segmented = c6_nonblocking &&
        options.round42_static_architecture != "off";
    const bool round42_sibling_coalescing = c6_nonblocking &&
        options.round42_terminal_sibling_coalescing != "off";
    const bool round43_active = c6_nonblocking &&
        options.round43_envelope_refinement != "off";
    const bool round43_atlas = round43_active &&
        options.round43_envelope_refinement == "atlas";
    const bool round44_legacy_active = c6_nonblocking &&
        options.round44_envelope_tail_repair != "off";
    const bool round45_active = c6_nonblocking &&
        options.round45_adaptive_parametric_partition != "off";
    // Round 45 intentionally reuses the audited Round 44 LP/envelope/frontier
    // path. Only the timing decision and (in Part II) split point differ.
    const bool round44_active = round44_legacy_active || round45_active;
    const bool round44_atlas = round44_active &&
        (round45_active
            ? options.round45_adaptive_parametric_partition == "atlas"
            : options.round44_envelope_tail_repair == "atlas");
    const int adaptive_initial_k0 = round45_active
        ? options.round45_initial_k0 : options.round44_initial_k0;
    const std::string adaptive_lookahead = round45_active
        ? "frontier-d2" : options.round44_lookahead_policy;
    const std::string adaptive_injection = round45_active
        ? "all" : options.round44_envelope_injection;
    const std::string adaptive_scope = round45_active
        ? "parent" : options.round44_envelope_scope;
    const std::string adaptive_mip_starts = round45_active
        ? "off" : options.round44_mip_starts;
    const std::string adaptive_rank1 = round45_active
        ? "off" : options.round44_rank1_cuts;
    const std::string adaptive_timing_family = round45_active
        ? options.round45_timing_rule : options.round44_refinement_family;
    const double adaptive_rho_f = options.round44_rho_f;
    const double adaptive_rho_m = options.round44_rho_m;
    const double adaptive_rho_h = options.round44_rho_h;
    const double proof_incumbent_launch = verified_seed.objective;
    const bool round128_requires_chain = round128InclusiveRoot() &&
        proof_incumbent_launch > 1e-12; // retain the inherited startup-zero range
    if (round127Md()) {
        const double required_upper = std::min(proof_incumbent_launch,
            instance.V>0 ? double(instance.V-1)/instance.V : 1.0);
        if (root_gamma_L!=0.0 || std::abs(root_gamma_U-required_upper)>1e-12)
            throw std::runtime_error("round127_md_requires_full_own_U0_root_domain");
    }
    const double decomposition_anchor_launch = round36_causal
        ? verified_seed.round36_decomposition_anchor_launch
        : proof_incumbent_launch;
    const double gini_max_possible = instance.V > 0
        ? static_cast<double>(instance.V - 1) /
            static_cast<double>(instance.V)
        : 1.0;
    const double anchor_grid_upper = round40_nested_dyadic
        ? gini_max_possible
        : std::min(decomposition_anchor_launch, gini_max_possible);
    const AnchorGridDecomposition causal_grid = round36_causal
        ? makeProofRelevantAnchorGrid(
              root_gamma_L, root_gamma_U, anchor_grid_upper,
              options.frontier_intervals, 1e-7)
        : AnchorGridDecomposition{};
    const Round40CoarseStartGeometry round40_geometry =
        round40_coarse_start
            ? makeRound40CoarseStartGeometry(
                  root_gamma_L, root_gamma_U,
                  controller_initial_interval_count,
                  controller_coarse_policy, 1e-7)
            : Round40CoarseStartGeometry{};
    const Round40NestedDyadicGeometry round40_ub_geometry =
        round40_nested_dyadic
            ? makeRound40NestedDyadicGeometry(
                  root_gamma_L, root_gamma_U, gini_max_possible,
                  options.frontier_intervals, 1e-7)
            : Round40NestedDyadicGeometry{};
    const bool incremental_model_reuse =
        c4_incremental || c5_bound_target || c6_nonblocking;
    SolveResult result = verified_seed;
    result.exact_phase_started = true;
    result.method = "gcap-frontier";
    result.frontier_execution_mode = "external-gini-tree";
    result.certificate_scope = "original_global_gini_external_tree";
    result.external_gini_tree_attempted = true;
    result.external_gini_tree_backend = options.external_gini_backend;
    result.external_gini_tree_interval_mip_policy =
        options.external_gini_interval_mip_policy;
    result.external_gini_tree_lifecycle = round42_sibling_coalescing
        ? "round42-c6-terminal-sibling-block"
        : (round48_counterfactual_active
        ? "round48-k1-action-counterfactual"
        : (round49_active
        ? "round49-k1-am-rc"
        : (round48_active
        ? "round48-k1-amf"
        : (round47_active
        ? (round47_contraction
            ? "round47-c6-adaptive-mass-contraction"
            : "round47-c6-adaptive-mass")
        : (round45_active
        ? "round45-unified-adaptive-parametric-partition"
        : (round44_active
        ? "round44-c6-envelope-tail-repair"
        : (round43_active
        ? "round43-unified-envelope-refinement"
        : (c6_nonblocking
        ? "round31-open-native-bounded"
        : (c5_bound_target
            ? "round30-same-leaf-bound-target"
        : (c4_incremental
            ? "round29-same-leaf-in-memory-model"
            : "fresh-per-paper-event"))))))))));
    result.external_gini_tree_scheduling =
        options.external_gini_scheduling;
    result.external_gini_tree_startup_variant = c6_nonblocking
        ? options.round34_c6_startup_variant : "not_applicable";
    result.round36_c6_causal_arm = options.round36_c6_causal_arm;
    result.round36_c6_split_normalization =
        options.round36_c6_split_normalization;
    result.round37_c6_geometry_policy =
        options.round37_c6_geometry_policy;
    result.round40_c6_coarse_start = options.round40_c6_coarse_start;
    result.c6_normalized_split_threshold =
        options.c6_normalized_split_threshold;
    result.c6_normalized_split_threshold_explicit =
        options.c6_normalized_split_threshold_explicit;
    result.c6_normalized_split_threshold_source =
        options.c6_normalized_split_threshold_explicit
            ? "explicit" : "implicit-default";
    result.round47_c6_adaptive_mass = options.round47_c6_adaptive_mass;
    result.round47_c6_adaptive_mass_tau =
        options.round47_c6_adaptive_mass_tau;
    result.round47_c6_adaptive_mass_tau_explicit =
        options.round47_c6_adaptive_mass_tau_explicit;
    result.round48_k1_amf = options.round48_k1_amf;
    result.round48_amf_profile_version = round48_active
        ? kRound48AMFProfileVersion : "off";
    result.round49_k1_am_rc = options.round49_k1_am_rc;
    result.round49_rc_profile_version = round49_active
        ? kRound49RCProfileVersion : "off";
    result.round48_counterfactual_mode = options.round48_counterfactual_mode;
    result.round48_counterfactual_interval =
        options.round48_counterfactual_interval;
    result.round40_c6_ub_geometry = options.round40_c6_ub_geometry;
    result.round42_terminal_sibling_coalescing =
        options.round42_terminal_sibling_coalescing;
    result.round40_c6_nested_dyadic_level =
        round40_ub_geometry.dyadic_level;
    result.round40_c6_nested_dyadic_global_cell_count =
        round40_ub_geometry.global_cell_count;
    result.round40_c6_nested_dyadic_reason = round40_ub_geometry.reason;
    result.round41_static_segmented_gini =
        options.round41_static_segmented_gini;
    result.round41_static_segmented_solve =
        options.round41_static_segmented_solve;
    result.round41_root_reference_interval =
        options.round41_root_reference_interval;
    result.round36_proof_incumbent_launch = proof_incumbent_launch;
    result.round36_decomposition_anchor_launch =
        decomposition_anchor_launch;
    result.round36_anchor_safety_valid = !round36_causal ||
        decomposition_anchor_launch + 1e-7 >= proof_incumbent_launch;
    result.external_gini_tree_root_gamma_L = root_gamma_L;
    result.external_gini_tree_root_gamma_U = root_gamma_U;
    result.external_gini_tree_proof_relevant_gamma_upper = root_gamma_U;
    result.external_gini_tree_anchor_grid_gamma_upper = anchor_grid_upper;
    result.external_gini_tree_verified_upper_bound = verified_seed.objective;
    result.strict_certified_original_problem = false;
    result.strict_certificate_class = "certificate_rejected";
    result.strict_certificate_rejection_reason = "paper_tree_not_finalized";
    result.status = c6_nonblocking
        ? "round31_c6_external_gini_tree_running"
        : (c5_bound_target
            ? "round30_c5_external_gini_tree_running"
        : (c4_incremental
            ? "round29_c4_external_gini_tree_running"
            : "paper_external_gini_tree_running"));
    if (incremental_model_reuse) {
        result.external_gini_tree_algorithm_arm = c6_nonblocking
            ? (round48_counterfactual_active
                ? "K1-AM-COUNTERFACTUAL-" +
                    options.round48_counterfactual_mode
                : (round49_active
                ? "K1-AM-RC-D-RCD"
                : (round48_active
                ? "K1-AMF"
                : (round47_active
                ? (round40_coarse_start ? "K1-" : "K4-") +
                    std::string(round47_contraction ? "AMC" : "AM")
                : (round45_active
                ? "R45-A(K0=" +
                    std::to_string(options.round45_initial_k0) + ",timing=" +
                    options.round45_timing_rule + ",point=" +
                    options.round45_point_rule + ")"
                : (round44_active
                ? "R44-C6-ENVELOPE-TAIL-REPAIR"
                : (round43_active
                ? "R43-A(K0=" +
                    std::to_string(options.round43_initial_k0) + ",d=" +
                    std::to_string(options.round43_lookahead_depth) +
                    ",rho=" + std::to_string(options.round43_rho) + ")"
                : (round42_sibling_coalescing
                ? (options.round42_terminal_sibling_coalescing ==
                        "core-factored"
                    ? "R42-C6-TERMINAL-SIBLING-CORE-FACTORED"
                    : "R42-C6-TERMINAL-SIBLING-CORE")
                : (round40_coarse_start
                ? (controller_coarse_policy == "k1-single"
                    ? "R40-K1-SINGLE"
                    : (controller_coarse_policy == "k1-adaptive"
                        ? "R40-K1-ADAPTIVE"
                        : "R40-K1-ADAPTIVE-DECISIVE"))
                : (round40_nested_dyadic
                ? "R40-NESTED-DYADIC-K4"
                : (round37_pilot_prefine
                ? "R37-PILOT-WEAKEST-PREFINE"
                : (round36_causal
                ? "R36-" + options.round36_c6_causal_arm
                : "C6-CANDIDATE"))))))))))))
            : (c5_bound_target ? "C5-CANDIDATE" : "C4-CANDIDATE");
        result.external_gini_tree_global_row_family_count =
            static_cast<long long>(kPaperGlobalFamilies.size());
        result.external_gini_tree_interval_row_family_count =
            static_cast<long long>(kPaperIntervalFamilies.size());
        result.external_gini_tree_global_row_families =
            join(kPaperGlobalFamilies);
        result.external_gini_tree_interval_row_families =
            join(kPaperIntervalFamilies);
        result.external_gini_tree_child_lookahead_required =
            !c6_nonblocking || round37_pilot_prefine ||
            (round40_coarse_start &&
             controller_coarse_policy != "k1-single");
        result.external_gini_tree_structural_split_unconditional = false;
        result.external_gini_tree_internal_budget_scheduling = options.round65_budget;
        result.external_gini_tree_native_tree_reuse_claimed = false;
        result.external_gini_tree_warm_start_enabled = options.round68_verified_start ||
            (round44_active && adaptive_mip_starts == "verified");
        result.external_gini_tree_selector_variable_count = 0;
        result.external_gini_tree_contract_initial_interval_count =
            round44_active ? adaptive_initial_k0
            : (round43_active ? options.round43_initial_k0
            : (round40_coarse_start ? controller_initial_interval_count
            : (round40_nested_dyadic
                ? static_cast<long long>(
                    round40_ub_geometry.active_intervals.size())
                : 4)));
        result.external_gini_tree_contract_adaptive_max_depth = 8;
        result.external_gini_tree_contract_split_factor = 2;
        result.external_gini_tree_contract_minimum_width = 1e-4;
        result.external_gini_tree_certificate_tolerance = 1e-7;
        result.external_gini_tree_best_bound_tie_rule =
            "lower_bound,lower_endpoint,upper_endpoint,leaf_id";
        result.external_gini_tree_implementation_boundary = c6_nonblocking
            ? (round42_sibling_coalescing
              ? "unchanged C6 K4 launch, LP census, strict-frontier targets, "
                "requeues, child lookahead, adaptive splits, and verified "
                "incumbent semantics; when exact live siblings both reach "
                "the true integer terminal stage, atomically replace them "
                "by one exact static segmented Core block; incomplete blocks "
                "remain one union coverage object and build/validation "
                "failure restores the original leaves"
              : (round40_coarse_start
              ? (controller_coarse_policy == "k1-single"
                ? "one complete strict-improver Gini interval; complete root "
                  "LP followed by one exact terminal MIP; no midpoint child "
                  "lookahead or independent interval proof fragmentation"
                : (controller_coarse_policy == "k1-adaptive"
                ? "one complete strict-improver root interval; existing "
                  "complete midpoint-child LP evidence and rho=0.01 split "
                  "logic recursively create an exact nested partition; "
                  "declined refinement closes the coarser parent exactly"
                : "one complete strict-improver root interval; complete "
                  "midpoint-child LP evidence refines only for child "
                  "infeasibility or a disjunction bound reaching the verified "
                  "cutoff; all nondecisive evidence closes the coarser parent "
                  "exactly without a gain threshold"))
              : (round40_nested_dyadic
              ? "the verified incumbent only truncates the active prefix of "
                "a deterministic dyadic hierarchy rooted at the mathematical "
                "Gini maximum; choose the finest level with at most frozen "
                "K=4 active cells; preserve the unchanged C6 scheduler, "
                "rho split rule, atomic coverage, and exact closures"
              : (round37_pilot_prefine
              ? "complete all four initial LPs; select the weakest open cell "
                "by LP bound with structural geometry ties; perform exactly "
                "one complete-child midpoint pre-refinement; then resume the "
                "unchanged C6 strict-frontier, target, split, and closure path"
              : "complete parent LP then parameter-free next-strict-frontier "
              "native-bound targets; lazy complete child LPs only at the "
              "highest active frontier plateau; current rho split rule; "
              "target attainment retains and requeues the open parent; "
              "same-leaf model object only; no LP basis or native-tree "
              "continuation claim"))))
            : (c5_bound_target
            ? "complete parent/child LPs plus normalized disjunction rule; "
              "small positive gains trigger a backend-certified parent "
              "native-bound target before delayed atomic split; same-leaf "
              "model object only; no LP basis or native-tree continuation claim"
            : "complete parent and child LP benefit rule with same-leaf "
              "in-memory Gurobi model retention; integer domain restored "
              "before exact parent MIP; no LP basis or native tree reuse claim");
    }

    const bool seed_valid =
        verified_seed.verification.original_solution_feasible &&
        verified_seed.verification.original_objective_recomputed &&
        verified_seed.verification.errors.empty() &&
        std::isfinite(verified_seed.objective);
    std::string c4_contract_reason;
    const bool c4_contract_valid = !c4_incremental ||
        round29C4FrozenOptionsValid(options, c4_contract_reason);
    std::string c5_contract_reason;
    const bool c5_contract_valid = !c5_bound_target ||
        round30C5FrozenOptionsValid(options, c5_contract_reason);
    std::string c6_contract_reason;
    const bool c6_contract_valid = !c6_nonblocking ||
        round31C6FrozenOptionsValid(options, c6_contract_reason);
    const bool round36_seed_contract_valid = !round36_causal ||
        (round36ProofAnchorLaunchContractValid(
             verified_seed.round36_anchor_safety_valid,
             verified_seed.round36_proof_incumbent_launch,
             proof_incumbent_launch,
             decomposition_anchor_launch,
             1e-7) &&
         causal_grid.valid);
    const bool round40_geometry_valid = !round40_coarse_start ||
        round40_geometry.valid;
    const bool round40_ub_geometry_valid = !round40_nested_dyadic ||
        round40_ub_geometry.valid;
    if (!seed_valid || options.external_gini_backend != "gurobi" ||
        options.external_gini_warm_start || root_gamma_L < -1e-12 ||
        root_gamma_U < root_gamma_L - 1e-12 ||
        (options.round45_counterfactual_mode == "off" &&
         !verified_seed.frontier_covers_all_improving_gini_values) ||
        !c4_contract_valid || !c5_contract_valid ||
        !c6_contract_valid || !round36_seed_contract_valid ||
        !round40_geometry_valid || !round40_ub_geometry_valid) {
        result.status = "paper_external_gini_tree_invalid_configuration";
        if (!seed_valid) {
            result.external_gini_tree_failure_reason =
                "same_run_seed_not_verified";
        } else if (options.external_gini_backend != "gurobi") {
            result.external_gini_tree_failure_reason =
                "paper_lp_event_path_requires_gurobi";
        } else if (options.external_gini_warm_start) {
            result.external_gini_tree_failure_reason =
                "paper_lp_event_path_forbids_warm_start";
        } else if (!c4_contract_valid) {
            result.external_gini_tree_failure_reason = c4_contract_reason;
        } else if (!c5_contract_valid) {
            result.external_gini_tree_failure_reason = c5_contract_reason;
        } else if (!c6_contract_valid) {
            result.external_gini_tree_failure_reason = c6_contract_reason;
        } else if (!round36_seed_contract_valid) {
            result.external_gini_tree_failure_reason =
                "round36_unsafe_or_unverified_anchor_grid";
        } else if (!round40_geometry_valid) {
            result.external_gini_tree_failure_reason =
                "round40_invalid_coarse_start_geometry";
        } else if (!round40_ub_geometry_valid) {
            result.external_gini_tree_failure_reason =
                "round40_invalid_nested_dyadic_geometry";
        } else {
            result.external_gini_tree_failure_reason =
                "incomplete_or_invalid_root_range";
        }
        return result;
    }

    const ConnectivityFlowVariantResolution flow_resolution =
        resolveConnectivityFlowVariant(
            options.global_gini_tree_root_connectivity_flow,
            options.global_gini_tree_root_connectivity_flow_variant);
    const ConnectivityFlowCounts flow_counts = flow_resolution.valid
        ? connectivityFlowTheoreticalCounts(
              flow_resolution.variant, instance.V, instance.M)
        : ConnectivityFlowCounts{};
    if (!flow_resolution.valid || !flow_counts.valid ||
        (incremental_model_reuse &&
         flow_resolution.resolved != "round20-current")) {
        result.status = "paper_external_gini_tree_invalid_connectivity";
        result.external_gini_tree_failure_reason = !flow_resolution.valid
            ? flow_resolution.failure_reason
            : (!flow_counts.valid
                ? flow_counts.failure_reason
                : (c6_nonblocking
                    ? "c6_requires_f0_round20_current_connectivity"
                    : (c5_bound_target
                    ? "c5_requires_f0_round20_current_connectivity"
                    : "c4_requires_f0_round20_current_connectivity")));
        return result;
    }
    result.global_gini_tree_root_connectivity_flow_variant_requested =
        flow_resolution.requested;
    result.global_gini_tree_root_connectivity_flow_variant_resolved =
        flow_resolution.resolved;
    result.global_gini_tree_connectivity_flow_columns = flow_counts.columns;
    result.global_gini_tree_connectivity_flow_total_rows =
        flow_counts.total_rows;
    result.global_gini_tree_connectivity_flow_total_nonzeros =
        flow_counts.total_nonzeros;
    recordProcessPhase(
        options, "connectivity_flow_preparation_complete", "complete",
        "variant=" + flow_resolution.resolved);

    std::unique_ptr<FixedIntervalMipBackend> backend =
        makeGurobiFixedIntervalBackend(instance, options);
    recordProcessPhase(
        options, "external_backend_creation", backend ? "complete" : "failed",
        std::string("backend=gurobi;arm=") +
            (c6_nonblocking
                ? "C6-CANDIDATE"
                : (c5_bound_target
                ? "C5-CANDIDATE"
                : (c4_incremental ? "C4-CANDIDATE" : "C2-PAPER"))));
    if (!backend) {
        result.status = "paper_external_gini_tree_backend_invalid";
        result.external_gini_tree_failure_reason = "gurobi_backend_factory_failed";
        return result;
    }
    const FixedIntervalMipCapabilities capabilities = backend->capabilities();
    result.external_gini_tree_available = capabilities.available;
    if (!capabilities.available) {
        result.status = "paper_external_gini_tree_backend_unavailable";
        result.external_gini_tree_failure_reason = capabilities.failure_reason;
        return result;
    }

    const auto stamp = std::chrono::duration_cast<std::chrono::milliseconds>(
        PaperClock::now().time_since_epoch()).count();
    const std::filesystem::path artifact_dir =
        options.external_gini_artifact_dir.empty()
            ? std::filesystem::path("results") / "paper_external_gini_work" /
                (std::filesystem::path(instance.name).stem().string() + "_" +
                 std::to_string(stamp))
            : std::filesystem::path(options.external_gini_artifact_dir);
    std::filesystem::create_directories(artifact_dir / "models");
    std::filesystem::create_directories(artifact_dir / "native_logs");
#if EXACT_EBRP_ENABLE_GUROBI
    struct Round162Finish {
        std::filesystem::path directory;
        ~Round162Finish(){try{finishRound162Run(directory);}catch(...) {}}
    } round162_finish{artifact_dir};
#endif
    auto persistCurrentWitness = [&](double objective,const std::vector<RoutePlan>& routes,const std::string& filename) {
        // Original-route evidence acquired within this paid run. Round68 also
        // records the current witness before each complete native Start map.
        std::ofstream witness(artifact_dir / filename);
        witness << std::setprecision(17) << "{\"objective\":"
                << objective << ",\"routes\":[";
        for (std::size_t k = 0; k < routes.size(); ++k) {
            const auto& route = routes[k];
            if (k) witness << ',';
            witness << "{\"vehicle\":" << route.vehicle << ",\"nodes\":[";
            for (std::size_t i = 0; i < route.nodes.size(); ++i) {
                if (i) witness << ',';
                witness << route.nodes[i];
            }
            witness << "],\"operations\":[";
            for (std::size_t i = 0; i < route.operations.size(); ++i) {
                const auto& op = route.operations[i];
                if (i) witness << ',';
                witness << "{\"station\":" << op.station << ",\"pickup\":"
                        << op.pickup << ",\"drop\":" << op.drop << '}';
            }
            witness << "]}";
        }
        witness << "]}\n";
        if (!witness) {
            if(options.round65_witness_audit || options.algorithm_preset.rfind("research-round65-",0)==0)
                result.notes.push_back("witness audit persistence failed: "+filename);
            else throw std::runtime_error("Round64 startup witness persistence failed");
        }
    };
    const bool round65_witness_audit=options.round65_witness_audit ||
        options.algorithm_preset.rfind("research-round65-",0)==0;
    long long round65_native_witness_count=0;
    std::shared_ptr<NativeEvidenceJournal> native_evidence;
    {
        native_evidence=std::make_shared<NativeEvidenceJournal>(instance,options);
        native_evidence->witness(verified_seed.routes,"same_run_verified_startup");
    }
    if (round65_witness_audit || options.algorithm_preset.rfind("research-round64-", 0) == 0) {
        persistCurrentWitness(verified_seed.objective,verified_seed.routes,"initial_witness.json");
    }
    recordProcessPhase(
        options, "external_artifact_directory_creation", "complete",
        artifact_dir.string());
    if (round43_active &&
        root_gamma_U <= root_gamma_L + 1e-12 &&
        verified_seed.objective <= 1e-7) {
        std::ofstream zero_range(
            artifact_dir / "round43_zero_range_classification.csv");
        zero_range << std::setprecision(17)
            << "K0,d,rho,execution,root_lower,root_upper,verified_objective,"
               "classification\n"
            << options.round43_initial_k0 << ','
            << options.round43_lookahead_depth << ','
            << options.round43_rho << ','
            << csvField(options.round43_envelope_refinement) << ','
            << root_gamma_L << ',' << root_gamma_U << ','
            << verified_seed.objective << ','
            << csvField("vacuous_no_strict_improver_range_nonnegative_"
                        "objective_and_verified_zero_incumbent") << '\n';
        zero_range.flush();
        backend->release();
        copyPaperBackendStats(result, backend->stats());
        result.external_gini_tree_root_coverage_valid = true;
        result.external_gini_tree_parent_child_coverage_valid = true;
        result.external_gini_tree_all_relevant_leaves_closed = true;
        result.external_gini_tree_all_leaf_bounds_valid = true;
        result.external_gini_tree_leaf_bounds_monotone = true;
        result.external_gini_tree_global_bound_monotone = true;
        result.external_gini_tree_global_lower_bound = verified_seed.objective;
        result.external_gini_tree_verified_upper_bound =
            verified_seed.objective;
        result.external_gini_tree_initial_leaf_count = 0;
        result.external_gini_tree_final_leaf_count = 0;
        result.external_gini_tree_open_leaf_count = 0;
        result.external_gini_tree_closed_leaf_count = 0;
        result.lower_bound = verified_seed.objective;
        result.upper_bound = verified_seed.objective;
        result.gap = 0.0;
        result.external_gini_tree_feasibility_consistency_gate = true;
        result.external_gini_tree_lifecycle_complete =
            result.external_gini_tree_model_count ==
                result.external_gini_tree_model_free_count &&
            result.external_gini_tree_environment_count ==
                result.external_gini_tree_environment_free_count;
        const bool certified = !round43_atlas &&
            result.external_gini_tree_lifecycle_complete;
        result.external_gini_tree_strict_certified = certified;
        result.strict_certified_original_problem = certified;
        result.external_gini_tree_certificate_class = certified
            ? "strict_original_problem_certificate"
            : "diagnostic_structural_atlas_only";
        result.strict_certificate_class =
            result.external_gini_tree_certificate_class;
        result.external_gini_tree_certificate_rejection_reason = certified
            ? "none"
            : "round43_atlas_has_vacuous_zero_width_proof_range";
        result.strict_certificate_rejection_reason =
            result.external_gini_tree_certificate_rejection_reason;
        result.external_gini_tree_failure_reason = "none";
        result.status = round43_atlas
            ? "round43_structural_atlas_vacuous_zero_range"
            : "optimal";
        result.certificate = certified
            ? "Round 43 zero-range certificate: a verified objective-zero "
              "incumbent meets the global nonnegative objective lower bound."
            : "Round 43 structural atlas is vacuous because the verified "
              "strict-improver range has zero width.";
        if (round127().mode=="ms2") {
            if (!applyIndependentZeroCertificate(instance, options.lambda, result, true)) {
                result.lower_bound = result.external_gini_tree_global_lower_bound = 0.0;
                result.strict_certificate_class = result.external_gini_tree_certificate_class =
                    "epsilon_nonnegative_floor";
            }
        }
        result.runtime_seconds = elapsedTelemetry();
        result.wall_time_seconds = result.runtime_seconds;
        result.actual_runtime_seconds = result.runtime_seconds;
        return result;
    }
    if (round41_static_segmented || round42_static_segmented) {
        return solveStaticSegmentedGini(
            instance, options, verified_seed, root_gamma_L, root_gamma_U,
            std::move(result), std::move(backend), artifact_dir);
    }
    if (round41_root_reference) {
        return solveRound41RootReference(
            instance, options, verified_seed, root_gamma_L, root_gamma_U,
            std::move(result), std::move(backend), artifact_dir);
    }
    const auto event_path = artifact_dir / (round45_active || round48_active ||
        round49_active
        ? "interval_tree_events.csv" : "paper_tree_events.csv");
    const auto leaf_path = artifact_dir / (round45_active || round48_active ||
        round49_active
        ? "interval_coverage_ledger.csv" : "paper_leaf_ledger.csv");
    const auto optimize_path = artifact_dir / (round45_active
        ? "native_optimize_ledger.csv" : "paper_optimize_ledger.csv");
    const auto lp_path = artifact_dir / (round45_active
        ? "parent_lp_ledger.csv" : "lp_status_ledger.csv");
    const auto bounds_path = artifact_dir / "parent_child_bound_ledger.csv";
    const auto split_path = artifact_dir / "split_decision_ledger.csv";
    const auto c6_split_path =
        artifact_dir / "c6_split_decision_ledger.csv";
    const auto round90_split_path =
        artifact_dir / "round90_lp_g_split_choice.csv";
    const auto round92_handling_path =
        artifact_dir / "round92_handling_activation_rows.csv";
    const auto round47_adaptive_mass_path =
        artifact_dir / "adaptive_mass_decision_ledger.csv";
    const auto round47_contraction_path =
        artifact_dir / "contraction_ledger.csv";
    const auto round48_amf_path = artifact_dir / "amf_decision_ledger.csv";
    const auto round48_strength_path =
        artifact_dir / "formulation_strength_ledger.csv";
    const auto round48_registry_path =
        artifact_dir / "formulation_variable_registry.csv";
    const auto round48_model_size_path = artifact_dir / "model_size_ledger.csv";
    const auto round48_certificate_path = artifact_dir / "certificate_ledger.csv";
    const auto round48_artifact_manifest_path = artifact_dir / "artifact_manifest.csv";
    const auto round48_completion_marker_path = artifact_dir / "completion_marker.json";
    const auto round49_rc_decision_path = artifact_dir / "rc_decision_ledger.csv";
    const auto round49_rc_variable_domain_path =
        artifact_dir / "rc_variable_domain_ledger.csv";
    const auto round49_lp_primal_dual_path =
        artifact_dir / "lp_primal_dual_ledger.csv";
    const auto round49_model_size_path = artifact_dir / "model_size_ledger.csv";
    const auto round49_certificate_path = artifact_dir / "certificate_ledger.csv";
    const auto round49_artifact_manifest_path = artifact_dir / "artifact_manifest.csv";
    const auto round49_completion_marker_path = artifact_dir / "completion_marker.json";
    const auto global_bound_path = artifact_dir / "global_bound_trace.csv";
    const auto native_target_path =
        artifact_dir / "native_target_ledger.csv";
    const auto initial_decomposition_path =
        artifact_dir / "initial_decomposition_ledger.csv";
    const auto sibling_coverage_path =
        artifact_dir / "round42_sibling_coverage_ledger.csv";
    const auto round43_atlas_path =
        artifact_dir / "round43_structural_atlas.csv";
    const auto round43_envelope_path =
        artifact_dir / "round43_envelope_ledger.csv";
    const auto round43_facet_path =
        artifact_dir / "round43_facet_ledger.csv";
    const auto round43_reuse_path =
        artifact_dir / "round43_lookahead_reuse_ledger.csv";
    const auto round44_lookahead_path =
        artifact_dir / "lookahead_profile_ledger.csv";
    const auto round44_envelope_path = artifact_dir / "envelope_ledger.csv";
    const auto round44_facet_path =
        artifact_dir / "envelope_facet_ledger.csv";
    const auto round44_frontier_path =
        artifact_dir / "frontier_target_ledger.csv";
    const auto round44_decision_path =
        artifact_dir / (round45_active
            ? "timing_decision_ledger.csv"
            : "refinement_decision_ledger.csv");
    const auto round44_old_c6_path =
        artifact_dir / "old_c6_action_ledger.csv";
    const auto round44_reuse_path =
        artifact_dir / "lookahead_reuse_ledger.csv";
    const auto round44_start_path = artifact_dir / "mip_start_ledger.csv";
    const auto round44_cut_scope_path =
        artifact_dir / "explicit_cut_scope_ledger.csv";
    const auto round44_cglp_path =
        artifact_dir / "cglp_multiplier_ledger.csv";
    const auto round44_consolidation_path =
        artifact_dir / "frontier_consolidation_ledger.csv";
    const auto round45_timing_score_path =
        artifact_dir / "timing_score_ledger.csv";
    const auto round45_segment_path =
        artifact_dir / "parametric_segment_ledger.csv";
    const auto round45_breakpoint_path =
        artifact_dir / "parametric_breakpoint_ledger.csv";
    const auto round45_choice_path =
        artifact_dir / "split_point_choice_ledger.csv";
    const auto round45_validity_path =
        artifact_dir / "split_point_validity_ledger.csv";
    result.external_gini_tree_event_trace_path = event_path.string();
    result.external_gini_tree_leaf_ledger_path = leaf_path.string();
    result.external_gini_tree_optimize_ledger_path = optimize_path.string();
    result.external_gini_tree_lp_status_ledger_path = lp_path.string();
    result.external_gini_tree_parent_child_bound_ledger_path =
        bounds_path.string();
    result.external_gini_tree_split_decision_ledger_path = split_path.string();
    result.external_gini_tree_c6_split_decision_ledger_path =
        c6_split_path.string();
    if (round47_active) {
        result.round47_adaptive_mass_decision_ledger_path =
            round47_adaptive_mass_path.string();
        result.round47_contraction_ledger_path =
            round47_contraction_path.string();
    }
    if (round48_active) {
        result.round48_amf_decision_ledger_path = round48_amf_path.string();
        result.round48_formulation_strength_ledger_path =
            round48_strength_path.string();
        result.round48_formulation_variable_registry_path =
            round48_registry_path.string();
        result.round48_model_size_ledger_path = round48_model_size_path.string();
        result.round48_certificate_ledger_path = round48_certificate_path.string();
        result.round48_artifact_manifest_path =
            round48_artifact_manifest_path.string();
        result.round48_completion_marker_path =
            round48_completion_marker_path.string();
    }
    if (round49_active) {
        result.round49_rc_decision_ledger_path =
            round49_rc_decision_path.string();
        result.round49_rc_variable_domain_ledger_path =
            round49_rc_variable_domain_path.string();
        result.round49_lp_primal_dual_ledger_path =
            round49_lp_primal_dual_path.string();
        result.round49_model_size_ledger_path =
            round49_model_size_path.string();
        result.round49_certificate_ledger_path =
            round49_certificate_path.string();
        result.round49_artifact_manifest_path =
            round49_artifact_manifest_path.string();
        result.round49_completion_marker_path =
            round49_completion_marker_path.string();
    }
    result.external_gini_tree_global_bound_trace_path =
        global_bound_path.string();
    result.external_gini_tree_native_target_ledger_path =
        native_target_path.string();
    result.external_gini_tree_initial_decomposition_ledger_path =
        initial_decomposition_path.string();
    if (round42_sibling_coalescing) {
        result.round42_sibling_coverage_ledger_path =
            sibling_coverage_path.string();
    }
    std::ofstream events(event_path), optimize(optimize_path), lp_ledger(lp_path),
        bound_ledger(bounds_path), split_ledger(split_path),
        c6_split_ledger(c6_split_path),
        global_trace(global_bound_path), native_targets(native_target_path),
        initial_decomposition(initial_decomposition_path);
    std::ofstream round47_adaptive_mass_ledger, round47_contraction_ledger;
    std::ofstream round48_amf_ledger, round48_strength_ledger,
        round48_registry_ledger, round48_model_size_ledger,
        round48_certificate_ledger;
    std::ofstream round49_rc_decision_ledger,
        round49_rc_variable_domain_ledger, round49_lp_primal_dual_ledger,
        round49_model_size_ledger, round49_certificate_ledger;
    std::ofstream sibling_coverage;
    std::ofstream round43_atlas_ledger, round43_envelope_ledger,
        round43_facet_ledger, round43_reuse_ledger;
    std::ofstream round44_lookahead_ledger, round44_envelope_ledger,
        round44_facet_ledger, round44_frontier_ledger,
        round44_decision_ledger, round44_old_c6_ledger,
        round44_reuse_ledger, round44_start_ledger,
        round44_cut_scope_ledger, round44_cglp_ledger,
        round44_consolidation_ledger;
    std::ofstream round45_timing_score_ledger, round45_segment_ledger,
        round45_breakpoint_ledger, round45_choice_ledger,
        round45_validity_ledger;
    std::ofstream round90_split_ledger;
    std::ofstream round92_handling_ledger;
    if (options.round92_handling_activation) {
        round92_handling_ledger.open(round92_handling_path);
        round92_handling_ledger << std::setprecision(17)
            << "leaf_id,incumbent_epoch,model_path,model_sha256,model_scope,"
               "model_written,rows,first_row_id,last_row_id,B,reason,"
               "uniform_envelope_floor_certified,cache_hit,cache_hits_total,cache_misses_total,"
               "normalization_seconds,lookup_seconds,preparation_seconds,"
               "proof_version,c_lower,lmin_lower,lmin_upper,"
               "physical_horizon_upper,common_horizon_upper,"
               "quotient_lower,quotient_upper,failure_reason\n";
        round92_handling_ledger.flush();
        if (!round92_handling_ledger)
            throw std::runtime_error("round92_handling_ledger_open_or_header_failed");
    }
    if (options.round90_lp_g_split) {
        round90_split_ledger.open(round90_split_path);
        round90_split_ledger << std::setprecision(17);
    }
    if (round47_active) {
        round47_adaptive_mass_ledger.open(round47_adaptive_mass_path);
        round47_contraction_ledger.open(round47_contraction_path);
    }
    if (round48_active) {
        round48_amf_ledger.open(round48_amf_path);
        round48_strength_ledger.open(round48_strength_path);
        round48_registry_ledger.open(round48_registry_path);
        round48_model_size_ledger.open(round48_model_size_path);
        round48_certificate_ledger.open(round48_certificate_path);
    }
    if (round49_active) {
        round49_rc_decision_ledger.open(round49_rc_decision_path);
        round49_rc_variable_domain_ledger.open(
            round49_rc_variable_domain_path);
        round49_lp_primal_dual_ledger.open(round49_lp_primal_dual_path);
        round49_model_size_ledger.open(round49_model_size_path);
        round49_certificate_ledger.open(round49_certificate_path);
    }
    if (round42_sibling_coalescing) {
        sibling_coverage.open(sibling_coverage_path);
    }
    if (round43_active) {
        round43_atlas_ledger.open(round43_atlas_path);
        round43_envelope_ledger.open(round43_envelope_path);
        round43_facet_ledger.open(round43_facet_path);
        round43_reuse_ledger.open(round43_reuse_path);
    }
    if (round44_active) {
        round44_lookahead_ledger.open(round44_lookahead_path);
        round44_envelope_ledger.open(round44_envelope_path);
        round44_facet_ledger.open(round44_facet_path);
        round44_frontier_ledger.open(round44_frontier_path);
        round44_decision_ledger.open(round44_decision_path);
        round44_old_c6_ledger.open(round44_old_c6_path);
        round44_reuse_ledger.open(round44_reuse_path);
        round44_start_ledger.open(round44_start_path);
        round44_cut_scope_ledger.open(round44_cut_scope_path);
        round44_cglp_ledger.open(round44_cglp_path);
        round44_consolidation_ledger.open(round44_consolidation_path);
    }
    if (round45_active) {
        round45_timing_score_ledger.open(round45_timing_score_path);
        round45_segment_ledger.open(round45_segment_path);
        round45_breakpoint_ledger.open(round45_breakpoint_path);
        round45_choice_ledger.open(round45_choice_path);
        round45_validity_ledger.open(round45_validity_path);
    }
    // These ledgers are evidence, not presentation-only logs.  Preserve the
    // full round-trip precision of every double from the first row onward so
    // aggregate Work, bounds, targets, and timestamps can be reconstructed
    // without the default iostream six-significant-digit loss.
    events << std::setprecision(17);
    optimize << std::setprecision(17);
    lp_ledger << std::setprecision(17);
    bound_ledger << std::setprecision(17);
    split_ledger << std::setprecision(17);
    c6_split_ledger << std::setprecision(17);
    if (round47_active) {
        round47_adaptive_mass_ledger << std::setprecision(17);
        round47_contraction_ledger << std::setprecision(17);
    }
    if (round48_active) {
        round48_amf_ledger << std::setprecision(17);
        round48_strength_ledger << std::setprecision(17);
        round48_registry_ledger << std::setprecision(17);
        round48_model_size_ledger << std::setprecision(17);
        round48_certificate_ledger << std::setprecision(17);
    }
    if (round49_active) {
        round49_rc_decision_ledger << std::setprecision(17);
        round49_rc_variable_domain_ledger << std::setprecision(17);
        round49_lp_primal_dual_ledger << std::setprecision(17);
        round49_model_size_ledger << std::setprecision(17);
        round49_certificate_ledger << std::setprecision(17);
    }
    global_trace << std::setprecision(17);
    native_targets << std::setprecision(17);
    initial_decomposition << std::setprecision(17);
    if (round42_sibling_coalescing) {
        sibling_coverage << std::setprecision(17);
    }
    if (round43_active) {
        round43_atlas_ledger << std::setprecision(17);
        round43_envelope_ledger << std::setprecision(17);
        round43_facet_ledger << std::setprecision(17);
        round43_reuse_ledger << std::setprecision(17);
    }
    if (round44_active) {
        round44_lookahead_ledger << std::setprecision(17);
        round44_envelope_ledger << std::setprecision(17);
        round44_facet_ledger << std::setprecision(17);
        round44_frontier_ledger << std::setprecision(17);
        round44_decision_ledger << std::setprecision(17);
        round44_old_c6_ledger << std::setprecision(17);
        round44_reuse_ledger << std::setprecision(17);
        round44_start_ledger << std::setprecision(17);
        round44_cut_scope_ledger << std::setprecision(17);
        round44_cglp_ledger << std::setprecision(17);
        round44_consolidation_ledger << std::setprecision(17);
    }
    if (round45_active) {
        round45_timing_score_ledger << std::setprecision(17);
        round45_segment_ledger << std::setprecision(17);
        round45_breakpoint_ledger << std::setprecision(17);
        round45_choice_ledger << std::setprecision(17);
        round45_validity_ledger << std::setprecision(17);
    }
    events << "telemetry_seconds,event,leaf_id,gamma_L,gamma_U,status,global_lb,verified_ub,detail\n";
    optimize << "leaf_id,solve_kind,native_status,optimize_return_code,global_deadline_remaining_at_launch,solver_runtime,work,nodes,simplex_iterations,barrier_iterations,memory_gb,model_sha256,in_memory_model_reused,integer_domain_restored,basis_reuse_status,native_log\n";
    lp_ledger << "leaf_id,parent_id,depth,gamma_L,gamma_U,terminal_valid,optimal,infeasible,bound_available,lower_bound,native_status,work,telemetry_seconds\n";
    bound_ledger << "parent_id,parent_lp_bound,left_id,left_lp_bound,left_infeasible,right_id,right_lp_bound,right_infeasible,post_split_bound,tolerance,decision\n";
    split_ledger << "parent_id,eligible,decision_valid,split,"
                    "child_infeasibility_trigger,strict_bound_trigger,"
                    "normalized_disjunction_gain,parent_native_bound_target,"
                    "target_phase_required,reason,b_plus,eta_proof,eta_anchor,"
                    "normalization_source,normalization_upper_bound\n";
    c6_split_ledger
        << "decision_sequence,K0,rho,rho_source,interval_id,parent_id,depth,"
           "gamma_L,gamma_U,parent_bound,left_child_id,left_child_bound,"
           "left_child_infeasible,right_child_id,right_child_bound,"
           "right_child_infeasible,verified_incumbent,normalized_c6_gain,"
           "child_infeasibility_trigger,threshold_comparison,selected_action,"
           "target_value,deterministic_reason,coverage_update\n";
    if (options.round90_lp_g_split) {
        round90_split_ledger
            << "phase,parent_id,parent_lower,parent_upper,parent_depth,"
               "incumbent_epoch,parent_lp_epoch,parent_artifact_epoch,"
               "parent_lp_sha256,parent_artifact_sha256,parent_lp_complete,"
               "parent_lp_terminal_valid,parent_lp_optimal,parent_lp_infeasible,"
               "raw_g_available,raw_g,legacy_midpoint,chosen_point,"
               "point_source,fallback_reason,left_id,left_lower,left_upper,"
               "right_id,right_lower,right_upper,cache_verdict,"
               "left_lp_epoch,left_lp_sha256,left_lp_terminal_valid,"
               "left_lp_optimal,left_lp_infeasible,left_lp_bound,"
               "right_lp_epoch,right_lp_sha256,right_lp_terminal_valid,"
               "right_lp_optimal,right_lp_infeasible,right_lp_bound,"
               "completion_status\n";
        round90_split_ledger.flush();
        if (!round90_split_ledger) {
            throw std::runtime_error(
                "round90_split_choice_ledger_open_or_header_write_failed");
        }
    }
    if (round47_active) {
        round47_adaptive_mass_ledger
            << "decision_sequence,K0,tau,interval_id,parent_id,depth,"
               "gamma_L,gamma_U,B_p,B_L,B_R,U,proof_gap,g_L_raw,g_R_raw,"
               "g_L,g_R,eta,mu,S_AM,adaptive_rho_I,score_tolerance,"
               "selected_action,native_target,deterministic_reason,"
               "coverage_update\n";
        round47_contraction_ledger
            << (options.round90_lp_g_split
                ? "event_sequence,parent_interval,effective_split_point,infeasible_side,"
                : "event_sequence,parent_interval,midpoint,infeasible_side,")
            << "infeasibility_status,feasible_child_interval,"
               "feasible_child_bound,coverage_before,coverage_after,action,"
               "model_reused,basis_reused,rows_reused,model_rebuild_count,"
               "lower_bound_update,endpoint_audit,exactness_status\n";
    }
    if (round48_active) {
        round48_amf_ledger
            << "run_id,instance,decision_sequence,interval_id,parent_id,depth,"
               "gamma_L,gamma_U,B_p,B_L,B_R,U,g_L,g_R,eta,mu,S_AM,"
               "eligible_variable_count,excluded_gini_variable_count,"
               "invalid_variable_count,per_family_eligible_counts,phi_L,phi_R,"
               "left_min_contraction,left_mean_contraction,left_max_contraction,"
               "right_min_contraction,right_mean_contraction,right_max_contraction,"
               "fixed_left_count,fixed_right_count,gtilde_L,gtilde_R,eta_hat,"
               "S_AMF,tau,score_margin,AM_action,AMF_action,rescue_activated,"
               "selected_native_target,deterministic_reason,profile_valid,"
               "fallback_reason,decision_hash\n";
        round48_strength_ledger
            << "run_id,instance,decision_sequence,interval_id,profile_version,"
               "profile_valid,failure_reason,eligible_variable_count,"
               "excluded_gini_variable_count,invalid_variable_count,phi_L,phi_R,"
               "left_min,left_mean,left_max,right_min,right_mean,right_max,"
               "fixed_left_count,fixed_right_count,parent_model_sha256,"
               "left_model_sha256,right_model_sha256\n";
        round48_registry_ledger
            << "run_id,instance,decision_sequence,interval_id,variable,family,"
               "parent_lower,parent_upper,parent_width,width_tolerance,"
               "left_lower,left_upper,left_width,c_L,right_lower,right_upper,"
               "right_width,c_R,fixed_left,fixed_right,equal_weight\n";
        round48_model_size_ledger
            << "run_id,instance,decision_sequence,interval_id,parent_rows,"
               "parent_columns,parent_nonzeros,left_rows,left_columns,left_nonzeros,"
               "right_rows,right_columns,right_nonzeros,additional_models_built,"
               "additional_lp_queries,additional_mip_queries\n";
        round48_certificate_ledger
            << "instance,strict_certificate,certificate_class,rejection_reason,"
               "root_coverage,parent_child_coverage,all_leaves_closed,"
               "all_bounds_valid,leaf_bounds_monotone,global_bound_monotone,"
               "lifecycle_complete,feasibility_consistency,lower_bound,"
               "verified_upper_bound,gap,false_certificate\n";
    }
    if (round49_active) {
        round49_rc_decision_ledger
            << "run_id,instance,decision_sequence,interval_id,parent_id,depth,"
               "gamma_L,gamma_U,parent_model_fingerprint,left_model_fingerprint,"
               "right_model_fingerprint,incumbent_epoch,B_p,B_L,B_R,U,g_L,g_R,"
               "eta,mu,S_AM,parent_terminal,parent_optimal,left_terminal,"
               "left_optimal,right_terminal,right_optimal,parent_primal_valid,"
               "parent_rc_valid,parent_basis_valid,left_primal_valid,left_rc_valid,"
               "left_basis_valid,right_primal_valid,right_rc_valid,right_basis_valid,"
               "primitive_variable_count,rc_valid_variable_count,parent_fixed_count,"
               "left_fixed_count,right_fixed_count,parent_tightened_count,"
               "left_tightened_count,right_tightened_count,D_P,D_L,D_R,H_P,H_L,"
               "H_R,disjoint_domain_count,AM_action,RC_predicted_action,final_action,"
               "rescue_activated,profile_valid,invalid_profile_reason,selected_rule,"
               "decision_hash\n";
        round49_rc_variable_domain_ledger
            << "run_id,instance,decision_sequence,interval_id,variable,family,"
               "parent_effective_lower,parent_effective_upper,parent_rc_lower,"
               "parent_rc_upper,parent_effective_count,parent_rc_count,parent_x,"
               "parent_rc,parent_vbasis,left_effective_lower,left_effective_upper,"
               "left_rc_lower,left_rc_upper,left_effective_count,left_rc_count,left_x,"
               "left_rc,left_vbasis,right_effective_lower,right_effective_upper,"
               "right_rc_lower,right_rc_upper,right_effective_count,right_rc_count,"
               "right_x,right_rc,right_vbasis,exact_child_disjoint\n";
        round49_lp_primal_dual_ledger
            << "run_id,instance,decision_sequence,interval_id,state,state_interval_id,"
               "model_fingerprint,incumbent_epoch,objective_sense,terminal_valid,"
               "optimal,infeasible,bound_available,lower_bound,primal_valid,"
               "reduced_cost_valid,basis_valid,evidence_valid,variable_count\n";
        round49_model_size_ledger
            << "run_id,instance,decision_sequence,interval_id,parent_rows,"
               "parent_columns,parent_nonzeros,left_rows,left_columns,left_nonzeros,"
               "right_rows,right_columns,right_nonzeros,additional_models_built,"
               "additional_lp_queries,additional_mip_queries\n";
        round49_certificate_ledger
            << "instance,strict_certificate,certificate_class,rejection_reason,"
               "root_coverage,parent_child_coverage,all_leaves_closed,"
               "all_bounds_valid,leaf_bounds_monotone,global_bound_monotone,"
               "lifecycle_complete,feasibility_consistency,lower_bound,"
               "verified_upper_bound,gap,false_certificate\n";
    }
    long long c6_decision_sequence = 0;
    long long round47_contraction_sequence = 0;
    bool round48_counterfactual_forced = false;
    global_trace
        << "process_elapsed_seconds,exact_phase_elapsed_seconds,event_type,"
           "active_leaf,active_leaf_valid_lower_bound,"
           "other_open_leaf_min_valid_lower_bound,"
           "valid_global_lower_bound,verified_global_upper_bound,"
           "open_relevant_leaf_count,closed_relevant_leaf_count,event_source\n";
    native_targets
        << "phase_index,leaf_id,target_kind,current_bound,target_bound,"
           "other_open_min_bound,verified_cutoff,status,native_status,"
           "native_bound,target_reached,exact_closure,requeued,"
           "solver_runtime,work,nodes,event_source\n";
    initial_decomposition
        << "anchor_cell_index,anchor_lower,anchor_upper,active,active_lower,"
           "active_upper,truncated_by_proof_range,U_proof_launch,"
           "U_anchor_launch,proof_range_lower,proof_range_upper,"
           "normalization_source\n";
    if (round42_sibling_coalescing) {
        sibling_coverage
            << "event_index,pair_key,left_leaf_id,right_leaf_id,parent_id,"
               "left_lower,left_upper,right_lower,right_upper,block_id,"
               "block_lower,block_upper,common_row_factoring,decision,"
               "model_identity,model_sha256,model_rows,model_columns,"
               "model_nonzeros,indicator_rows,selectors,perspective_variables,"
               "native_status,native_bound_available,native_bound,"
               "block_lower_bound,exact_closure,unresolved_union,"
               "incumbent_updated,atomic_coverage_event,fallback,detail\n";
    }
    if (round43_active) {
        round43_atlas_ledger
            << "parent_id,parent_depth,K0,d,rho,score_mode,envelope_mode,"
               "parent_lower,parent_upper,parent_lp_bound,parent_lp_G,"
               "parent_lp_objective,parent_A,weighted_descendant_A,C_d,"
               "C_d_constant,lookahead_cells,lookahead_bounds,"
               "lookahead_infeasible,lookahead_work,total_lp_work,"
               "Vlocal,Venvelope,Vresidual,tau_d,D_d,old_score,score,"
               "split,reason\n";
        round43_envelope_ledger
            << "parent_id,iteration,envelope_mode,valid,status,"
               "generated_facets,duplicate_facets,dominated_facets,"
               "numerically_adjusted,numerically_rejected,accepted_facets,"
               "Vlocal,Venvelope,Vresidual,tau_d,D_d,"
               "integral_identity_residual,max_endpoint_violation\n";
        round43_facet_ledger
            << "parent_id,iteration,facet_index,alpha,beta,source_lower,"
               "source_upper,constant_candidate,construction,accepted,"
               "propagated,reason\n";
        round43_reuse_ledger
            << "parent_id,lookahead_id,target_child_id,domain_match,row_match,"
               "reused,runtime_credit,work_credit,reason\n";
    }
    if (round44_active) {
        round44_lookahead_ledger
            << "parent_id,parent_parent_id,parent_depth,parent_lower,parent_upper,"
               "K0,policy,target,cell_id,cell_depth,cell_lower,cell_upper,"
               "terminal_valid,optimal,infeasible,bound_available,lower_bound,"
               "refined_from_d1,work,telemetry_seconds\n";
        round44_envelope_ledger
            << "parent_id,injection,scope,valid,status,generated_facets,"
               "duplicate_facets,dominated_facets,accepted_facets,selected_facets,"
               "Vlocal,Venvelope,Vresidual,tau,D_R43,P_profile,M_root,"
               "integral_identity_residual,max_endpoint_violation\n";
        round44_facet_ledger
            << "parent_id,facet_index,alpha,beta,source_lower,source_upper,"
               "construction,violation,selected,scope,signature,reason\n";
        round44_frontier_ledger
            << "parent_id,parent_parent_id,depth,lower,upper,current_bound,"
               "global_lower,frontier_multiplicity,next_distinct_available,"
               "next_distinct_bound,cutoff_target,target,source,already_met,reason\n";
        round44_decision_ledger
            << "parent_id,parent_parent_id,depth,lower,upper,K0,lookahead_policy,"
               "injection,scope,family,old_c6_action,target,L_I,L_E,L_D,"
               "lookahead_cells,Vlocal,Venvelope,Vresidual,tau,D_R43,P_profile,"
               "M_root,F,H,decisive,rho_F,rho_M,rho_H,selected_facets,"
               "Gamma_sum,epsilon_gamma,rho_gamma,final_action,reason,"
               "decision_hash_input\n";
        round44_old_c6_ledger
            << "parent_id,split_immediately,run_child_bound_target,"
               "launch_exact_closure,child_bound_target,post_split_lower_bound,"
               "normalized_disjunction_gain,reason\n";
        round44_reuse_ledger
            << "parent_id,source_cell_id,target_child_id,domain_match,row_match,"
               "model_reused,basis_reused,scalar_bound_reused,work_credit,reason\n";
        round44_start_ledger
            << "leaf_id,mode,candidates_considered,candidates_accepted,exact_gini,"
               "interval_member,objective_verified,mapping_status,"
               "start_objective,gurobi_acceptance,first_incumbent\n";
        round44_cut_scope_ledger
            << "leaf_id,cut_type,signature,scope,source_lower,source_upper,"
               "target_lower,target_upper,inherited,deduplicated,reason\n";
        round44_cglp_ledger
            << "leaf_id,mode,source_lower,source_upper,midpoint,cut_generated,"
               "violation,normalization,left_residual,right_residual,"
               "left_rhs_violation,right_rhs_violation,multipliers,reason\n";
        round44_consolidation_ledger
            << "trigger_leaf,mode,member_ids,member_count,union_lower,"
               "union_upper,initial_union_bound,target,model_valid,"
               "model_sha256,native_status,native_bound,target_reached,"
               "exact_closure,work,nodes,coverage_replaced,reason\n";
    }
    if (round45_active) {
        round45_timing_score_ledger
            << "parent_id,parent_id_parent,depth,lower,upper,K0,L_I,L_E,"
               "L_minus,L_plus,U,U0,L0,target,G_C6,D_R43,F,M_root,H,"
               "Gamma_sum,epsilon_gamma,decisive_frontier,rho_D,rho_F,"
               "rho_gamma,timing_rule,action,reason,decision_hash_input\n";
        round45_segment_ledger
            << "parent_id,query_index,side,method,admissible_lower,"
               "admissible_upper,query_point,value,infeasible,optimal,"
               "basis_hash,dual_slope,sensitivity_lower,sensitivity_upper,"
               "monotonicity_residual,endpoint_residual,certified,reason\n";
        round45_breakpoint_ledger
            << "parent_id,iteration,method,bracket_lower,bracket_upper,"
               "probe,left_value,right_value,capped_value,decision,reason\n";
        round45_choice_ledger
            << "parent_id,point_rule,parent_lower,parent_upper,"
               "admissible_lower,admissible_upper,midpoint,maximizer_lower,"
               "maximizer_upper,selected_point,frontier_target,plateau,"
               "boundary,tie_break,certified,reason\n";
        round45_validity_ledger
            << "parent_id,point_rule,minimum_width_ok,exact_coverage,"
               "both_child_lp_complete,left_monotone,right_monotone,"
               "point_in_range,certified,failure_reason\n";
    }
    events.flush();
    optimize.flush();
    lp_ledger.flush();
    bound_ledger.flush();
    split_ledger.flush();
    c6_split_ledger.flush();
    if (round47_active) {
        round47_adaptive_mass_ledger.flush();
        round47_contraction_ledger.flush();
    }
    global_trace.flush();
    native_targets.flush();
    initial_decomposition.flush();
    if (round42_sibling_coalescing) sibling_coverage.flush();
    if (round43_active) {
        round43_atlas_ledger.flush();
        round43_envelope_ledger.flush();
        round43_facet_ledger.flush();
        round43_reuse_ledger.flush();
    }
    if (round44_active) {
        round44_lookahead_ledger.flush();
        round44_envelope_ledger.flush();
        round44_facet_ledger.flush();
        round44_frontier_ledger.flush();
        round44_decision_ledger.flush();
        round44_old_c6_ledger.flush();
        round44_reuse_ledger.flush();
        round44_start_ledger.flush();
        round44_cut_scope_ledger.flush();
        round44_cglp_ledger.flush();
        round44_consolidation_ledger.flush();
    }
    if (round45_active) {
        round45_timing_score_ledger.flush();
        round45_segment_ledger.flush();
        round45_breakpoint_ledger.flush();
        round45_choice_ledger.flush();
        round45_validity_ledger.flush();
    }
    recordProcessPhase(options, "first_tree_ledger_opened", "complete",
                       event_path.string());

    // A verified zero incumbent closes the nonnegative objective globally.
    // Round 43 already had this vacuous strict-improver-range certificate; the
    // Round 44 K4 path must preserve it instead of asking a zero-width initial
    // partition to satisfy the positive-width interval-coverage predicate.
    if (round44_active && root_gamma_U <= root_gamma_L + 1e-12 &&
        verified_seed.objective <= 1e-7) {
        events << elapsedTelemetry() << ",round44_zero_range_certificate,,"
               << root_gamma_L << ',' << root_gamma_U
               << ",closed," << verified_seed.objective << ','
               << verified_seed.objective << ','
               << csvField("verified_zero_incumbent_and_nonnegative_objective")
               << '\n';
        global_trace << processElapsedSeconds(options) << ','
            << elapsedTelemetry() << ",zero_range_global_certificate,,,,"
            << verified_seed.objective << ',' << verified_seed.objective
            << ",0,0,round44_verified_zero_range\n";
        std::ofstream zero_leaf(leaf_path);
        zero_leaf
            << "leaf_id,parent_id,depth,child_index,gamma_L,gamma_U,"
               "base_lower_bound,lower_bound,status,lp_complete,lp_optimal,"
               "lp_infeasible,lp_bound,terminal_mip_started,terminal_ready,"
               "coalesced_block_id,coverage_member_ids,c6_native_phase_count,"
               "c6_frontier_milestone_reached,c6_children_ready,"
               "single_child_contraction_parent,"
               "strict_infeasible_half_verified,"
               "contracted_infeasible_gamma_L,contracted_infeasible_gamma_U,"
               "contraction_source,closure_source,lower_bound_sources\n";
        zero_leaf.flush();
        backend->release();
        copyPaperBackendStats(result, backend->stats());
        result.external_gini_tree_root_coverage_valid = true;
        result.external_gini_tree_parent_child_coverage_valid = true;
        result.external_gini_tree_all_relevant_leaves_closed = true;
        result.external_gini_tree_all_leaf_bounds_valid = true;
        result.external_gini_tree_leaf_bounds_monotone = true;
        result.external_gini_tree_global_bound_monotone = true;
        result.external_gini_tree_global_lower_bound = verified_seed.objective;
        result.external_gini_tree_verified_upper_bound = verified_seed.objective;
        result.external_gini_tree_initial_leaf_count = 0;
        result.external_gini_tree_final_leaf_count = 0;
        result.external_gini_tree_open_leaf_count = 0;
        result.external_gini_tree_closed_leaf_count = 0;
        result.lower_bound = verified_seed.objective;
        result.upper_bound = verified_seed.objective;
        result.gap = 0.0;
        result.external_gini_tree_feasibility_consistency_gate = true;
        result.external_gini_tree_lifecycle_complete =
            result.external_gini_tree_model_count ==
                result.external_gini_tree_model_free_count &&
            result.external_gini_tree_environment_count ==
                result.external_gini_tree_environment_free_count;
        const bool certified = !round44_atlas &&
            result.external_gini_tree_lifecycle_complete;
        result.external_gini_tree_strict_certified = certified;
        result.strict_certified_original_problem = certified;
        result.external_gini_tree_certificate_class = certified
            ? "strict_original_problem_certificate"
            : "diagnostic_structural_atlas_only";
        result.strict_certificate_class =
            result.external_gini_tree_certificate_class;
        result.external_gini_tree_certificate_rejection_reason = certified
            ? "none" : "round44_atlas_vacuous_zero_width_proof_range";
        result.strict_certificate_rejection_reason =
            result.external_gini_tree_certificate_rejection_reason;
        result.external_gini_tree_failure_reason = "none";
        result.status = round44_atlas
            ? "round44_structural_atlas_vacuous_zero_range" : "optimal";
        result.certificate = certified
            ? "Round 44 zero-range certificate: a verified objective-zero "
              "incumbent meets the global nonnegative objective lower bound."
            : "Round 44 structural atlas is vacuous because the verified "
              "strict-improver range has zero width.";
        result.runtime_seconds = elapsedTelemetry();
        result.wall_time_seconds = result.runtime_seconds;
        result.actual_runtime_seconds = result.runtime_seconds;
        return result;
    }

    const auto schedule175=r175::research().mode;
    r175::BuildPhase build175(schedule175);
    const bool observe_parent = options.round174_am_parent != "off" || schedule175==r175::Schedule::root;
    std::ofstream parent_trace;
    if (observe_parent) {
        parent_trace.open(artifact_dir / "round174_events.jsonl");
        if (!parent_trace) throw std::runtime_error("round174_event_trace_open_failed");
        parent_trace << std::setprecision(17);
    }
    ControllingLeafScheduler scheduler(1e-7);
    const std::vector<GiniIntervalGeometry> initial = round44_active
        ? makeEnvelopeInitialPartition(
              {root_gamma_L, root_gamma_U}, adaptive_initial_k0)
        : (round43_active
        ? makeEnvelopeInitialPartition(
              {root_gamma_L, root_gamma_U}, options.round43_initial_k0)
        : (round40_coarse_start
        ? round40_geometry.initial_intervals
        : (round40_nested_dyadic
            ? round40_ub_geometry.active_intervals
        : (round36_causal
            ? causal_grid.active_intervals
            : makeLegacyFrontierIntervals(
                  root_gamma_L, root_gamma_U, options.frontier_intervals)))));
    const std::vector<GiniIntervalGeometry> audit_anchor_cells =
        round44_active
            ? initial
            : (round43_active
            ? initial
            : (round40_coarse_start
            ? round40_geometry.initial_intervals
            : (round40_nested_dyadic
            ? round40_ub_geometry.active_anchor_cells
            : (round36_causal
            ? causal_grid.anchor_cells
            : makeLegacyFrontierIntervals(
                  root_gamma_L, root_gamma_U, options.frontier_intervals)))));
    if (round127Md() && (initial.size()!=1 ||
        initial[0].lower!=root_gamma_L || initial[0].upper!=root_gamma_U))
        throw std::runtime_error("round127_md_requires_single_complete_root");
    std::vector<long long> audit_anchor_cell_indices;
    if (round40_nested_dyadic) {
        audit_anchor_cell_indices =
            round40_ub_geometry.active_global_cell_indices;
    } else {
        audit_anchor_cell_indices.reserve(audit_anchor_cells.size());
        for (std::size_t index = 0; index < audit_anchor_cells.size(); ++index) {
            audit_anchor_cell_indices.push_back(
                static_cast<long long>(index));
        }
    }
    std::vector<double> audit_anchor_endpoints;
    if (round36_causal) {
        audit_anchor_endpoints = causal_grid.anchor_endpoints;
    } else if (!audit_anchor_cells.empty()) {
        audit_anchor_endpoints.push_back(audit_anchor_cells.front().lower);
        for (const GiniIntervalGeometry& cell : audit_anchor_cells) {
            audit_anchor_endpoints.push_back(cell.upper);
        }
    }
    result.external_gini_tree_anchor_grid_endpoints =
        joinDoubles(audit_anchor_endpoints);
    result.external_gini_tree_anchor_grid_cell_indices =
        joinLongLongs(audit_anchor_cell_indices);
    result.external_gini_tree_active_initial_intervals =
        joinIntervals(initial);
    result.external_gini_tree_truncated_initial_interval_count =
        round40_nested_dyadic
            ? round40_ub_geometry.truncated_active_interval_count
            : (round36_causal
                ? causal_grid.truncated_active_interval_count : 0);
    for (std::size_t cell_index = 0;
         cell_index < audit_anchor_cells.size(); ++cell_index) {
        bool active = false;
        GiniIntervalGeometry active_interval;
        if (round36_causal) {
            for (std::size_t active_index = 0;
                 active_index < causal_grid.active_anchor_cell_indices.size();
                 ++active_index) {
                if (causal_grid.active_anchor_cell_indices[active_index] ==
                    static_cast<int>(cell_index)) {
                    active = true;
                    active_interval = causal_grid.active_intervals[active_index];
                    break;
                }
            }
        } else if (round40_nested_dyadic) {
            active = cell_index < round40_ub_geometry.active_intervals.size();
            if (active) {
                active_interval =
                    round40_ub_geometry.active_intervals[cell_index];
            }
        } else {
            active = true;
            active_interval = audit_anchor_cells[cell_index];
        }
        const bool truncated = active &&
            (std::fabs(active_interval.lower -
                       audit_anchor_cells[cell_index].lower) >
                 scheduler.certificateTolerance() ||
             std::fabs(active_interval.upper -
                       audit_anchor_cells[cell_index].upper) >
                 scheduler.certificateTolerance());
        const long long recorded_cell_index =
            cell_index < audit_anchor_cell_indices.size()
                ? audit_anchor_cell_indices[cell_index]
                : static_cast<long long>(cell_index);
        initial_decomposition << std::setprecision(17)
            << recorded_cell_index << ','
            << audit_anchor_cells[cell_index].lower << ','
            << audit_anchor_cells[cell_index].upper << ',' << active << ',';
        if (active) {
            initial_decomposition << active_interval.lower << ','
                                  << active_interval.upper;
        } else {
            initial_decomposition << ',';
        }
        initial_decomposition << ',' << truncated << ','
            << proof_incumbent_launch << ','
            << (round40_nested_dyadic
                ? gini_max_possible : decomposition_anchor_launch)
            << ',' << root_gamma_L << ',' << root_gamma_U << ','
            << csvField(round40_nested_dyadic
                ? "round40-nested-dyadic-proof"
                : options.round36_c6_split_normalization) << '\n';
    }
    initial_decomposition.flush();
    result.external_gini_tree_initial_leaf_count =
        static_cast<long long>(initial.size());
    result.external_gini_tree_scheduler_initial_leaf_count =
        static_cast<long long>(initial.size());
    result.external_gini_tree_root_coverage_valid = exactIntervalCoverage(
        {root_gamma_L, root_gamma_U}, initial,
        scheduler.certificateTolerance());
    bool hard_failure = !result.external_gini_tree_root_coverage_valid;
    bool global_deadline_stop = false;
    if (hard_failure) {
        result.external_gini_tree_failure_reason = "initial_interval_coverage_failed";
    }
    for (std::size_t index = 0; index < initial.size() && !hard_failure;
         ++index) {
        ControllingLeaf leaf;
        leaf.id = "L" + std::to_string(index);
        if (round42_sibling_coalescing) {
            leaf.parent_id = "R42_INITIAL_PAIR_" +
                std::to_string(index / 2);
            leaf.child_index = static_cast<int>(index % 2);
        }
        leaf.gamma_L = initial[index].lower;
        leaf.gamma_U = initial[index].upper;
        leaf.base_lower_bound = leaf.gamma_L;
        leaf.lower_bound = leaf.gamma_L;
        leaf.lower_bound_sources = {"objective_nonnegative_penalty_G_floor"};
        leaf.cutoff = verified_seed.objective;
        std::string reason;
        if (!scheduler.addLeaf(leaf, &reason)) {
            hard_failure = true;
            result.external_gini_tree_failure_reason =
                "initial_leaf_add_failed:" + reason;
        }
    }

    std::unordered_map<std::string, PaperLeafRuntime> runtime;
    double verified_ub = verified_seed.objective;
    long long incumbent_epoch = 0;
    std::vector<RoutePlan> best_routes = verified_seed.routes;
    if(round141().enabled()) {
        round141().events=artifact_dir/"round141_events.jsonl";
        round141_detail::require(!std::filesystem::exists(round141().events),"events_already_exist");
        round141Event("initialized","\"mode\":"+std::string("\"")+round141().mode+"\",\"selection_once\":true,\"count_probes_are_not_Gini_leaves\":true");
    }
    auto round120 = options.round120_native_proof != "off"
        ? std::make_shared<Round120NativeProof>(instance,options,artifact_dir/"round120_events.jsonl",
            root_gamma_L,root_gamma_U,best_routes)
        : std::shared_ptr<Round120NativeProof>{};
    auto round119 = options.round119_proof_contraction
        ? std::make_shared<Round119ProofContraction>(instance,options,
            artifact_dir/"round119_events.jsonl",best_routes,scheduler.certificateTolerance())
        : std::shared_ptr<Round119ProofContraction>{};
    long long round119_generation=0;
    bool round119_pending=false;
    auto round119Ancestors = [&](const ControllingLeaf& leaf) {
        std::vector<std::string> ids{leaf.id};
        const ControllingLeaf* p=&leaf;
        while(!p->parent_id.empty()) {
            ids.push_back(p->parent_id);p=scheduler.findLeaf(p->parent_id);
            if(!p)throw std::runtime_error("round119_missing_ancestor");
        }
        return ids;
    };
    double total_model_build_seconds = 0.0;
    double last_global_lb_improvement = -1.0;
    bool first_model_build_recorded = false;
    bool first_tree_event_recorded = false;
    bool first_lp_launch_recorded = false;
    double last_trace_global_bound =
        scheduler.globalLowerBound();
    std::set<std::string> round42_sibling_pairs_seen;
    std::set<std::string> round42_sibling_pairs_disabled;
    std::set<std::string> round44_consolidation_targets_used;
    long long round42_sibling_event_index = 0;
    double round44_root_lower_bound_launch = 0.0;

    auto siblingPairKey = [](const std::string& first,
                             const std::string& second) {
        return first < second ? first + "|" + second
                              : second + "|" + first;
    };

    result.round60_candidate_mode = options.round60_candidate_mode;
    auto round97_session = options.round97_native_closure == "off"
        ? std::shared_ptr<Round97NativeClosure>{}
        : std::make_shared<Round97NativeClosure>(instance,options,artifact_dir/"round97",
            round97StateHash(instance,options.lambda,verified_seed.routes));
    long long round97_call=0;
    auto round61_session = options.round61_candidate_mode == "off"
        ? std::shared_ptr<Round61CandidateSession>{}
        : prepareRound61Candidate(instance, options, artifact_dir / "round61");
    const bool round62_passive=round62PassiveMode(options.round61_candidate_mode);
    const bool round62_cert=options.round61_candidate_mode=="passive-cert";
    bool round62_stopped=false, round107_stopped=false;
    bool round62_native_quality=true;
    long long round62_call_sequence=0;
    std::ofstream round62_coverage,round62_observations;
    if (round62_passive) {
        round62_coverage.open(artifact_dir/"round62_coverage.csv");
        round62_observations.open(artifact_dir/"round62_observations.csv");
        round62_coverage << std::setprecision(17)
            << "call,epoch,active,model,control_ub,archive_ub,leaf,gamma_L,gamma_U,lower_bound,status,cutoff,root_coverage,tree_coverage\n";
        round62_observations << std::setprecision(17)
            << "call,process_seconds,native_bound,global_bound,usable_ub,valid,eligible,termination_requested,reason\n";
    }
    auto round62_snapshot = [&](const std::string& active, const std::string& identity) {
        Round62CoverageSnapshot s;
        s.leaves=scheduler.leaves(); s.active_leaf=active; s.model_identity=identity;
        s.epoch=s.request_epoch=incumbent_epoch;
        s.control_ub=s.request_cutoff=verified_ub;
        s.archive_verified=round61_session && round61_session->archive.verified;
        s.archive_ub=s.archive_verified?round61_session->archive.objective:verified_ub;
        s.root_lower=root_gamma_L; s.root_upper=root_gamma_U;
        s.tolerance=scheduler.certificateTolerance();
        s.root_coverage=result.external_gini_tree_root_coverage_valid &&
            root_gamma_L<=s.tolerance && root_gamma_U+s.tolerance>=
                std::min(verified_ub,static_cast<double>(instance.V-1)/instance.V);
        s.tree_coverage=scheduler.parentChildCoverageValid();
        return s;
    };
    bool round60_candidate_path_disabled = false;

    auto configureRound60CandidateRequest = [&] (
        FixedIntervalMipRequest& request) {
        if(round97_session) {
            request.round97_session=round97_session;
            request.round97_call=++round97_call;
            request.round97_epoch=incumbent_epoch;
        }
        request.round60_candidate_mode = round60_candidate_path_disabled
            ? "off" : options.round60_candidate_mode;
        request.round61_session = round61_session;
        if(round61_session && !round62_passive && !round60_candidate_path_disabled)
            request.round60_candidate_mode = round61_session->mode == "submit" ? "inject" : "dry";
        if (round62_passive) {
            request.round61_session.reset();
            request.round60_candidate_mode="off";
            auto s=round62_snapshot(request.leaf_id,request.canonical_model_fingerprint);
            s.request_cutoff=request.verified_cutoff;
            const long long call=++round62_call_sequence;
            for (const auto& leaf:s.leaves) {
                round62_coverage << call << ',' << s.epoch << ',' << s.active_leaf << ',' << s.model_identity
                    << ',' << s.control_ub << ',' << s.archive_ub << ',' << leaf.id << ',' << leaf.gamma_L
                    << ',' << leaf.gamma_U << ',' << leaf.lower_bound << ',' << controllingLeafStatusName(leaf.status)
                    << ',' << leaf.cutoff << ',' << s.root_coverage << ',' << s.tree_coverage << '\n';
            }
            round62_coverage.flush();
            request.round62_external_stop=[&,s,call,last=-std::numeric_limits<double>::infinity()](double b) mutable {
                const auto d=evaluateRound62Passive(s,b);
                if (b>last+1e-12) {
                    round62_observations << call << ',' << processElapsedSeconds(options) << ',' << b << ','
                        << d.lower_bound << ',' << d.usable_ub << ',' << d.valid << ',' << d.certified << ','
                        << (round62_cert && d.certified) << ',' << d.reason << '\n';
                    last=b;
                }
                return round62_cert && d.certified;
            };
        }
        request.round60_candidate_maximum_evaluations =
            options.round60_candidate_maximum_evaluations;
        request.round60_candidate_maximum_stations =
            options.round60_candidate_maximum_stations;
        if (request.round60_candidate_mode != "off") {
            const std::filesystem::path candidate_dir =
                options.round60_candidate_log_dir.empty()
                    ? artifact_dir / "round60_candidates"
                    : std::filesystem::path(
                          options.round60_candidate_log_dir);
            const std::string event_stem = request.native_log_path.empty()
                ? request.leaf_id : request.native_log_path.stem().string();
            request.round60_candidate_log_path = candidate_dir /
                (event_stem + "_candidate_events.csv");
        }
    };
    auto mergeRound60CandidateOutcome = [&] (
        const FixedIntervalMipOutcome& outcome) {
        if(round62_passive)round62_native_quality=round62_native_quality && outcome.round62_numeric_valid;
        // Full algorithm only: a verified global archive may tighten the
        // outer cutoff after a native call. Fixed-model experiments never do.
        if(round61_session && !round62_passive && round61_session->archive.verified &&
           round61_session->archive.objective < verified_ub - 1e-9) {
            verified_ub = round61_session->archive.objective;
            best_routes = round61_session->archive.routes;
            ++incumbent_epoch;
            std::string reason;
            if(!scheduler.tightenVerifiedCutoff(verified_ub,&reason))
                throw std::runtime_error("Round61 archive cutoff contract: " + reason);
            result.notes.push_back("Round61 archive merged after native call; subsequent outer geometry may change");
        }
        result.round60_candidate_callback_active =
            result.round60_candidate_callback_active ||
            outcome.round60_candidate_callback_active;
        result.round60_candidate_disabled_after_failure =
            result.round60_candidate_disabled_after_failure ||
            outcome.round60_candidate_disabled_after_failure;
        round60_candidate_path_disabled = round60_candidate_path_disabled ||
            outcome.round60_candidate_disabled_after_failure;
        result.round60_candidate_triggers +=
            outcome.round60_candidate_triggers;
        result.round60_candidates_generated +=
            outcome.round60_candidates_generated;
        result.round60_candidates_verified +=
            outcome.round60_candidates_verified;
        result.round60_candidates_mapped +=
            outcome.round60_candidates_mapped;
        result.round60_candidates_submitted +=
            outcome.round60_candidates_submitted;
        result.round60_candidates_confirmed_accepted +=
            outcome.round60_candidates_confirmed_accepted;
        result.round60_candidates_acceptance_unknown +=
            outcome.round60_candidates_acceptance_unknown;
        result.round60_candidate_overhead_seconds +=
            outcome.round60_candidate_overhead_seconds;
        if (outcome.round60_best_generated_objective_available &&
            (!result.round60_best_generated_objective_available ||
             outcome.round60_best_generated_objective <
                 result.round60_best_generated_objective)) {
            result.round60_best_generated_objective_available = true;
            result.round60_best_generated_objective =
                outcome.round60_best_generated_objective;
        }
    };

    auto isSchedulableRelevant = [&scheduler](const ControllingLeaf& leaf) {
        return liveCompetitor(leaf, scheduler.certificateTolerance());
    };
    auto writeSiblingCoverage = [&] (
            const std::string& pair_key,
            const ControllingLeaf& left,
            const ControllingLeaf& right,
            const std::string& block_id,
            bool common_row_factoring,
            const std::string& decision,
            const StaticSegmentedBlockSpec* block_spec,
            const CanonicalCompactModelArtifact* artifact,
            const FixedIntervalMipOutcome* outcome,
            double block_lower_bound,
            bool exact_closure,
            bool unresolved_union,
            bool incumbent_updated,
            bool atomic_event,
            bool fallback,
            const std::string& detail) {
        if (!round42_sibling_coalescing) return;
        sibling_coverage << ++round42_sibling_event_index << ','
            << csvField(pair_key) << ',' << csvField(left.id) << ','
            << csvField(right.id) << ',' << csvField(left.parent_id) << ','
            << left.gamma_L << ',' << left.gamma_U << ','
            << right.gamma_L << ',' << right.gamma_U << ','
            << csvField(block_id) << ',' << left.gamma_L << ','
            << right.gamma_U << ',' << common_row_factoring << ','
            << csvField(decision) << ','
            << csvField(block_spec
                ? block_spec->deterministic_model_identity : "") << ','
            << csvField(artifact ? artifact->sha256 : "") << ','
            << (artifact ? artifact->rows : 0) << ','
            << (artifact ? artifact->columns : 0) << ','
            << (artifact ? artifact->nonzeros : 0) << ','
            << (artifact ? artifact->static_indicator_rows : 0) << ','
            << (artifact ? artifact->static_selector_variables : 0) << ','
            << (artifact ? artifact->static_perspective_variables : 0) << ','
            << csvField(outcome ? outcome->native_status : "") << ','
            << (outcome && outcome->native_bound_available) << ',';
        if (outcome && outcome->native_bound_available) {
            sibling_coverage << outcome->native_bound;
        }
        sibling_coverage << ',' << block_lower_bound << ',' << exact_closure
            << ',' << unresolved_union << ',' << incumbent_updated << ','
            << atomic_event << ',' << fallback << ',' << csvField(detail)
            << '\n';
        sibling_coverage.flush();
    };
    auto relevantCounts = [&scheduler]() {
        std::pair<long long, long long> counts{0, 0};
        for (const ControllingLeaf& leaf : scheduler.leaves()) {
            if (leaf.status == ControllingLeafStatus::Replaced ||
                leaf.status == ControllingLeafStatus::Coalesced ||
                leaf.parent_replaced ||
                leaf.gamma_L >=
                    leaf.cutoff - scheduler.certificateTolerance()) {
                continue;
            }
            const bool open =
                (leaf.status == ControllingLeafStatus::Open ||
                 leaf.status == ControllingLeafStatus::Invalid ||
                 leaf.status == ControllingLeafStatus::TerminalReady) &&
                leaf.lower_bound <
                    leaf.cutoff - scheduler.certificateTolerance();
            if (open) {
                ++counts.first;
            } else {
                ++counts.second;
            }
        }
        return counts;
    };
    auto otherRelevantMinimum = [&scheduler, &isSchedulableRelevant](
            const std::string& active_leaf) {
        double minimum = std::numeric_limits<double>::infinity();
        for (const ControllingLeaf& leaf : scheduler.leaves()) {
            if (leaf.id == active_leaf || !isSchedulableRelevant(leaf)) {
                continue;
            }
            minimum = std::min(minimum, leaf.lower_bound);
        }
        return minimum;
    };
    auto otherRelevantBounds = [&isSchedulableRelevant, &scheduler](
            const std::string& active_leaf) {
        std::vector<double> bounds;
        for (const ControllingLeaf& leaf : scheduler.leaves()) {
            if (leaf.id == active_leaf || !isSchedulableRelevant(leaf)) {
                continue;
            }
            bounds.push_back(leaf.lower_bound);
        }
        return bounds;
    };
    auto traceChoice = [&](const char* event, const ControllingLeaf& selected,
                            const PaperLeafRuntime& state) {
        if (!observe_parent) return;
        parent_trace << "{\"event\":" << std::quoted(event)
                     << ",\"process_s\":" << processElapsedSeconds(options)
                     << ",\"leaf\":" << std::quoted(selected.id) << ",\"epoch\":" << incumbent_epoch
                     << ",\"generation\":" << state.artifact_generation << ",\"U\":" << verified_ub
                     << ",\"cutoff\":" << selected.cutoff << ",\"depth\":" << selected.split_depth
                     << ",\"next_used\":" << state.c6_frontier_milestone_reached
                     << ",\"lp_ready\":" << state.lp_complete
                     << ",\"lp_epoch\":" << state.lp_incumbent_epoch
                     << ",\"retained_generation\":" << state.retained_am_generation;
        if (schedule175!=r175::Schedule::original) {
            parent_trace << ",\"building\":" << build175.building
                         << ",\"milestones\":" << state.milestones.count
                         << ",\"last_progress\":" << state.milestones.progress
                         << ",\"previous_target\":";
            if (state.milestones.count) parent_trace<<state.milestones.last;
            else parent_trace<<"null";
        }
        writeFrontier(parent_trace, observeFrontier(scheduler, selected.id, verified_ub,
                                                   state.c6_frontier_milestone_reached));
        writeRound174Cover(parent_trace, scheduler);
        parent_trace << "}\n" << std::flush;
    };
    auto writeGlobalTrace = [&](double process_seconds,
                                double exact_seconds,
                                const std::string& event_type,
                                const std::string& active_leaf,
                                double active_bound,
                                double other_bound,
                                const std::string& source) {
        // Callback observations are qualified only after native return.
        // Their original clocks and raw values stay in native progress/journal.
        const bool retrospective=source=="gurobi_cb_mip_objbnd_valid_native_bound";
        if(retrospective) {
            process_seconds=processElapsedSeconds(options);
            exact_seconds=elapsedTelemetry();
        }
        double global_bound = event_type == "paid_child_cover"
            ? observeFrontier(scheduler, active_leaf, verified_ub, true).complete
            : std::min(active_bound, other_bound);
        if (!std::isfinite(global_bound)) {
            global_bound = scheduler.globalLowerBound();
        }
        // A native callback can prove that the active leaf cannot improve the
        // already verified incumbent before the scheduler records the leaf's
        // closure.  The callback bound remains a valid leaf bound, but it is
        // not the global bound: the closed branch containing the incumbent is
        // still a candidate for the global optimum.  Include that candidate
        // in this telemetry-only aggregation so the exported certificate
        // trace cannot transiently rise above the verified optimum and then
        // fall when the leaf closure is recorded.
        global_bound = std::min(global_bound, verified_ub);
        const auto counts = relevantCounts();
        global_trace << std::setprecision(17) << process_seconds << ','
                     << exact_seconds << ',' << csvField(retrospective?"retrospective_"+event_type:event_type) << ','
                     << csvField(active_leaf) << ',';
        if (std::isfinite(active_bound)) global_trace << active_bound;
        global_trace << ',';
        if (std::isfinite(other_bound)) global_trace << other_bound;
        global_trace << ',' << global_bound << ',' << verified_ub << ','
                     << counts.first << ',' << counts.second << ','
                     << csvField(retrospective?"qualified_local_after_native_return":source) << '\n';
        global_trace.flush();
        if (std::isfinite(global_bound)) {
            last_trace_global_bound =
                std::max(last_trace_global_bound, global_bound);
        }
    };
    {
        const double initial_bound = scheduler.globalLowerBound();
        writeGlobalTrace(
            processElapsedSeconds(options), elapsedTelemetry(),
            "exact_tree_initialization", "", initial_bound,
            std::numeric_limits<double>::infinity(),
            "initial_exact_interval_cover");
    }

    // Called only after replaying this native call's bound events and after
    // its ordinary incumbent handoff. This avoids backdating archive U into
    // earlier native-bound trace rows. No callback changes outer geometry.
    auto mergeRound97Archive = [&](const std::string& leaf_id) {
        if(!round97_session || !round97_session->feedback())return;
        const auto& candidate=round97_session->archive();
        if(!candidate.verified || candidate.objective>=verified_ub-1e-9)return;
        recordProcessPhase(options,"round97_archive_handoff_begin","running",leaf_id);
        const auto checked=verifySolution(instance,candidate.routes,options.lambda);
        if(!checked.feasible||!checked.errors.empty()||checked.objective!=candidate.objective)
            throw std::runtime_error("round97_archive_handoff_verification");
        const double old_upper=verified_ub;
        verified_ub=candidate.objective;best_routes=candidate.routes;++incumbent_epoch;
        std::string reason;
        if(!scheduler.tightenVerifiedCutoff(verified_ub,&reason))
            throw std::runtime_error("round97_archive_cutoff_contract:"+reason);
        persistCurrentWitness(verified_ub,best_routes,"round97_handoff_"+std::to_string(incumbent_epoch)+".json");
        if(native_evidence)native_evidence->witness(best_routes,"round97_archive_native_return_handoff");
        round97_session->handoff(incumbent_epoch,old_upper);
        writeGlobalTrace(processElapsedSeconds(options),elapsedTelemetry(),"round97_archive_handoff",leaf_id,
            scheduler.findLeaf(leaf_id)?scheduler.findLeaf(leaf_id)->lower_bound:0,
            otherRelevantMinimum(leaf_id),"verified_physical_archive_after_native_return");
        recordProcessPhase(options,"round97_archive_handoff_end","verified",leaf_id);
    };

    auto stopAtDeadline = [&]() {
        if (!global_deadline_stop) {
            writeGlobalTrace(
                processElapsedSeconds(options), elapsedTelemetry(),
                "interruption", "", scheduler.globalLowerBound(),
                std::numeric_limits<double>::infinity(),
                "overall_process_deadline_open_coverage");
        }
        global_deadline_stop = true;
        ++result.external_gini_tree_global_deadline_interruption_count;
        result.external_gini_tree_failure_reason = "overall_global_deadline";
    };
    auto stopScopedOpen = [&](const FixedIntervalMipOutcome& outcome) {
        if (globalDeadlineRemaining() <= 0) { stopAtDeadline(); return; }
        round107_stopped = true;
        result.external_gini_tree_failure_reason = "round107_open_stop:" + outcome.round107_local_reason;
        writeGlobalTrace(processElapsedSeconds(options), elapsedTelemetry(), "interruption", "",
            scheduler.globalLowerBound(), std::numeric_limits<double>::infinity(),
            result.external_gini_tree_failure_reason);
    };

    Round65Budget proof_budget;
    proof_budget.seed_work = proof_budget.seed_seconds = options.round65_seed_credit;
    if(options.round65_controller=="credit-seed")proof_budget.call_work=30;
    if (options.round65_budget) {
        proof_budget.ledger.open(artifact_dir / "optional_budget.csv");
        proof_budget.ledger << "call,state,kind,status,grant_work,grant_seconds,work,seconds,optional_work,core_work,optional_seconds,core_seconds\n";
    }
    long long round68_start_sequence = 0;
    long long round107_request_sequence = 0;
    std::function<void(FixedIntervalMipRequest&)> prepareRound139Mip;
    auto solveBudgeted = [&](FixedIntervalMipRequest& request) {
        if(round141().enabled()&&request.solve_kind!=FixedIntervalSolveKind::PaperLpRelaxation) {
            auto& r141=round141();
            if(!r141.attempted) {
                r141.attempted=true;
                round141_detail::require(native_evidence&&native_evidence->proofUsable(),"source_journal_unavailable");
                if(round141Choose(instance)) {
                    bool complete=true;
                    for(int side=0;side<2;++side) {
                        const double remaining=globalDeadlineRemaining();
                        if(remaining<=0){complete=false;round141Event("pair_incomplete","\"reason\":\"global_deadline\"");break;}
                        const auto built=PaperClock::now();
                        const auto artifact=round141Probe(instance,side,artifact_dir/"models"/("round141_count_"+std::to_string(side)+".lp"));
                        FixedIntervalMipRequest probe;
                        probe.solve_kind=FixedIntervalSolveKind::PaperLpRelaxation;
                        probe.leaf_id="round141_count_"+std::to_string(side);probe.gamma_L=r141.choice.a;probe.gamma_U=r141.choice.z;
                        probe.verified_cutoff=r141.choice.model_cutoff;probe.time_limit_seconds=globalDeadlineRemaining();
                        probe.global_deadline_remaining_seconds=probe.time_limit_seconds;
                        probe.interval_mip_policy=request.interval_mip_policy;
                        // Capture/restore the original VTypes under the existing
                        // lifecycle contract, then immediately discard this
                        // unique disposable model. No probe state is reused.
                        probe.incremental_model_reuse_enabled=true;
                        probe.retain_model_after_solve=true;
                        probe.canonical_model_path=artifact.path;probe.canonical_model_fingerprint=artifact.sha256;
                        probe.canonical_model_scope=artifact.model_scope;probe.canonical_row_signature=artifact.row_signature;
                        probe.native_log_path=artifact_dir/"native_logs"/(probe.leaf_id+".gurobi.log");
                        probe.native_evidence=native_evidence;auto& scope=probe.native_evidence_scope;
                        scope.leaf=probe.leaf_id;scope.model_sha256=artifact.sha256;scope.model_path=artifact.path.string();scope.model_scope=artifact.model_scope;
                        scope.native_log_path=probe.native_log_path.string();scope.lower_g=probe.gamma_L;scope.upper_g=probe.gamma_U;
                        scope.cutoff=probe.verified_cutoff;scope.gmax=static_cast<double>(instance.V-1)/instance.V;
                        scope.settings_json="{\"round141_count_scope\":\""+round141ScopePayload(r141.choice,side)+"\"}";
                        native_evidence->witness(best_routes,"round141_before_count_probe");
                        const auto solved=PaperClock::now();const auto out=backend->solve(probe);
                        const double construction=std::chrono::duration<double>(solved-built).count();
                        const double total=std::chrono::duration<double>(PaperClock::now()-built).count();
                        if(out.attempted) optimize<<probe.leaf_id<<",LP,"<<csvField(out.native_status)<<','<<out.optimize_return_code<<','<<probe.global_deadline_remaining_seconds<<','
                            <<out.solver_runtime_seconds<<','<<out.work<<','<<out.nodes<<','<<out.simplex_iterations<<','<<out.barrier_iterations<<','<<out.memory_gb<<','<<artifact.sha256<<','
                            <<out.in_memory_model_reused<<','<<out.integer_domain_restored<<','<<csvField(out.basis_reuse_status)<<','<<csvField(out.native_log_path)<<'\n';
                        backend->discardLeaf(probe.leaf_id);
                        bool qualified=out.lp_terminal_valid&&out.exact_zero_gap_roundtrip&&out.model_fingerprint_matches_request&&out.feasibility_consistency_gate&&
                            out.solver_finalization_reached&&out.optimize_return_code==0&&out.failure_reason=="none"&&native_evidence->proofUsable();
                        double raw=0;
                        if(qualified&&out.optimal&&out.native_bound_available) {
                            const auto local=native_evidence->localBound(out.native_evidence_call,out.native_bound);
                            qualified=local.available;raw=out.native_bound;
                        } else if(qualified&&out.infeasible) {
                            qualified=native_evidence->localInfeasibility(out.native_evidence_call).available;raw=r141.choice.model_cutoff;
                        } else qualified=false;
                        if(qualified) {
                            r141.choice.raw[side]=raw;r141.choice.beta[side]=std::max(0.,std::nextafter(std::min(raw,r141.choice.model_cutoff)-1e-7,-std::numeric_limits<double>::infinity()));
                            r141.choice.calls[side]=out.native_evidence_call;r141.choice.proof_sha[side]=artifact.sha256;
                        }
                        std::ostringstream fields;fields<<std::setprecision(17)<<"\"side\":"<<side<<",\"qualified\":"<<(qualified?"true":"false")
                            <<",\"status\":"<<std::quoted(out.native_status)<<",\"model_SHA\":"<<std::quoted(artifact.sha256)<<",\"call\":"<<out.native_evidence_call
                            <<",\"raw_bound\":"<<(qualified?round141_detail::number(raw):"null")<<",\"beta\":"<<(qualified?round141_detail::number(r141.choice.beta[side]):"null")
                            <<",\"construction_seconds\":"<<construction<<",\"total_seconds\":"<<total<<",\"Runtime\":"<<out.solver_runtime_seconds<<",\"Work\":"<<out.work
                            <<",\"physical_side_deleted\":false,\"failure\":"<<std::quoted(out.failure_reason);
                        round141Event("count_probe_returned",fields.str());
                        if(!qualified){complete=false;break;}
                    }
                    r141.ready=complete;
                    if(complete)round141Event("pair_ready","\"beta0\":"+round141_detail::number(r141.choice.beta[0])+",\"beta1\":"+round141_detail::number(r141.choice.beta[1])+",\"cover\":"+round141_detail::number(std::min(r141.choice.beta[0],r141.choice.beta[1])));
                }
            }
            if(r141.ready) {
                round141_detail::require(native_evidence&&native_evidence->proofUsable(),"proof_dependency_revoked");
                round141_detail::require(r141.choice.input_sha==fileSha256(instance.path),"source_input_identity");
                auto& state=runtime.at(request.leaf_id);
                if(state.artifact.model_scope.find("_round141_embedded_")==std::string::npos) {
                    const auto base=state.artifact;
                    round141_detail::require(base.sha256==request.canonical_model_fingerprint,"installation_request_identity");
                    backend->discardLeaf(request.leaf_id);
                    state.artifact=round141Embed(base,request.verified_cutoff,base.path.parent_path()/(base.path.stem().string()+"_round141_"+r141.mode+".lp"));
                    round141Event("floor_installed","\"leaf\":"+std::string("\"")+request.leaf_id+"\",\"base_SHA\":\""+base.sha256+"\",\"SHA\":\""+state.artifact.sha256+"\",\"mode\":\""+r141.mode+"\"");
                }
                request.canonical_model_path=state.artifact.path;request.canonical_model_fingerprint=state.artifact.sha256;
                request.canonical_model_scope=state.artifact.model_scope;request.canonical_row_signature=state.artifact.row_signature;
                request.global_deadline_remaining_seconds=globalDeadlineRemaining();request.time_limit_seconds=request.global_deadline_remaining_seconds;
            }
        }
        if (round139().asymmetric() &&
            request.solve_kind != FixedIntervalSolveKind::PaperLpRelaxation) {
            if (!prepareRound139Mip) throw std::runtime_error("round139_role_preparer_unset");
            prepareRound139Mip(request);
        }
        if(round120) {
            round120->observe(best_routes,0);
            if(request.solve_kind!=FixedIntervalSolveKind::PaperLpRelaxation &&
                round120->firstInteger(request.leaf_id,request.gamma_L,request.gamma_U,globalDeadlineRemaining())) {
                auto& state=runtime.at(request.leaf_id);
                if(!state.artifact.round120_extended) {
                    const auto started=PaperClock::now();
                    const auto base=state.artifact;
                    if(base.sha256!=request.canonical_model_fingerprint)
                        throw std::runtime_error("round120_original_request_artifact_mismatch");
                    // The previously paid LP keeps its immutable old artifact.
                    // No integer search exists yet in this initial installation.
                    backend->discardLeaf(request.leaf_id);
                    state.artifact=extendRound120Artifact(base,round120->pair(),options.round120_native_proof=="d1",
                        base.path.parent_path()/(base.path.stem().string()+"_round120_"+options.round120_native_proof+".lp"));
                    if(!std::filesystem::exists(artifact_dir/"round120_root_pair.json"))
                        round120->savePair(artifact_dir/"round120_root_pair.json");
                    std::ostringstream fields;fields<<std::setprecision(17)<<"\"leaf\":"<<std::quoted(request.leaf_id)
                        <<",\"base_model\":"<<std::quoted(base.sha256)<<",\"model\":"<<std::quoted(state.artifact.sha256)
                        <<",\"path\":"<<std::quoted(state.artifact.path.string())
                        <<",\"installation_seconds\":"<<std::chrono::duration<double>(PaperClock::now()-started).count()
                        <<",\"mode\":"<<std::quoted(options.round120_native_proof)<<",\"new_proof_triggered_interrupts\":0";
                    round120->record(request.leaf_id=="L0"?"root_formulation_installed":"root_formulation_carried_to_original_MIP",fields.str());
                    if(options.round120_qualification_export_only) {
                        const bool other=options.round120_native_proof!="d1";
                        extendRound120Artifact(base,round120->pair(),other,artifact_dir/(other?"round120_D1.lp":"round120_D0.lp"));
                        // Diagnostic export is explicitly separate from a method
                        // result; all real LP returns and cleanup are retained.
                        throw Round120ExportComplete();
                    }
                }
                request.canonical_model_path=state.artifact.path;
                request.canonical_model_fingerprint=state.artifact.sha256;
                request.canonical_model_scope=state.artifact.model_scope;
                request.canonical_row_signature=state.artifact.row_signature;
                request.round120_proof=round120;
                request.global_deadline_remaining_seconds=globalDeadlineRemaining();
            }
        }
        if (options.round107_frontier_struct) {
            request.round107_request_id = ++round107_request_sequence;
            request.round107_epoch = incumbent_epoch;
            request.verified_start_routes = best_routes;
            request.verified_start_source = "own_global_physical_witness_scope_checked_by_backend";
        }
        if (options.round104_observe_native &&
            request.solve_kind == FixedIntervalSolveKind::PaperTerminalMip) {
            request.round59_node_samples_path = request.native_log_path.string()+".round104.samples.csv";
            if (request.native_log_path.empty() || std::filesystem::exists(request.round59_node_samples_path))
                throw std::runtime_error("round104_observer_path_invalid_or_exists");
        }
        double hull_preparation_seconds = 0;
        if ((options.round103_resource_hull != "off" || options.round104_objective_resources != "off") && request.solve_kind != FixedIntervalSolveKind::PaperLpRelaxation) {
            const auto preparation_started = PaperClock::now();
            try {
                if(options.round104_objective_resources != "off")backend->prepareObjectiveResources(request);
                else backend->prepareResourceHull(request);
            }
            catch(const std::exception& e) { if(native_evidence)native_evidence->failure(std::string("round103_preparation:")+e.what());throw; }
            catch(...) { if(native_evidence)native_evidence->failure("round103_preparation:unknown_exception");throw; }
            hull_preparation_seconds = std::chrono::duration<double>(PaperClock::now()-preparation_started).count();
            request.global_deadline_remaining_seconds = globalDeadlineRemaining();
        }
        if (options.round92_handling_activation)
            round92RequireProofEnvironment();
        if(native_evidence) {
            request.native_evidence=native_evidence;
            auto& s=request.native_evidence_scope;
            s.leaf=request.leaf_id;s.model_sha256=request.canonical_model_fingerprint;
            s.model_path=request.canonical_model_path.string();s.model_scope=request.canonical_model_scope;
            s.native_log_path=request.native_log_path.string();
            s.lower_g=request.gamma_L;s.upper_g=request.gamma_U;s.cutoff=request.verified_cutoff;
            s.gmax=static_cast<double>(instance.V-1)/instance.V;
            s.cover=nativeEvidenceCover(scheduler.leaves());
            native_evidence->witness(best_routes,"same_run_outer_before_call");
        }
        if (round128InclusiveRoot() &&
            request.solve_kind == FixedIntervalSolveKind::PaperLpRelaxation) {
            request.verified_start_routes = best_routes;
            request.verified_start_source = "round128_own_U0_pre_lp";
        }
        if (options.round68_verified_start &&
            request.solve_kind != FixedIntervalSolveKind::PaperLpRelaxation) {
            request.round68_verified_start = true;
            request.warm_start_enabled = true;
            request.verified_start_routes = best_routes;
            request.verified_start_source =
                "round68_existing_" + std::to_string(round68_start_sequence++);
            if (round65_witness_audit)
                persistCurrentWitness(verified_ub, best_routes,
                    request.verified_start_source + "_witness.json");
            request.global_deadline_remaining_seconds = globalDeadlineRemaining();
        }
        if (observe_parent) {
            parent_trace << "{\"event\":\"request\",\"process_s\":" << processElapsedSeconds(options)
                         << ",\"leaf\":" << std::quoted(request.leaf_id) << ",\"epoch\":" << incumbent_epoch
                         << ",\"U\":" << verified_ub << ",\"cutoff\":" << request.verified_cutoff
                         << ",\"lo\":" << request.gamma_L << ",\"hi\":" << request.gamma_U
                         << ",\"kind\":" << std::quoted(request.solve_kind == FixedIntervalSolveKind::PaperLpRelaxation
                             ? "LP" : request.native_bound_target_enabled ? "target" : "terminal")
                         << ",\"target\":";
            if (request.native_bound_target_enabled) parent_trace << request.native_bound_target;
            else parent_trace << "null";
            parent_trace << ",\"model_sha\":" << std::quoted(request.canonical_model_fingerprint)
                         << ",\"model_file\":" << std::quoted(request.canonical_model_path.filename().string())
                         << ",\"log\":" << std::quoted(request.native_log_path.filename().string())
                         << ",\"next_used\":" << runtime.at(request.leaf_id).c6_frontier_milestone_reached;
            writeFrontier(parent_trace, observeFrontier(scheduler, request.leaf_id, verified_ub,
                runtime.at(request.leaf_id).c6_frontier_milestone_reached));
            writeRound174Cover(parent_trace, scheduler);
            parent_trace << "}\n" << std::flush;
        }
        auto captureNative = [&](const FixedIntervalMipOutcome& out) {
            if (observe_parent) {
                parent_trace << "{\"event\":\"return\",\"process_s\":" << processElapsedSeconds(options)
                             << ",\"leaf\":" << std::quoted(request.leaf_id);
                writeRound174Return(parent_trace, out);
                parent_trace << "}\n" << std::flush;
                if (request.solve_kind == FixedIntervalSolveKind::PaperLpRelaxation) {
                    auto& state = runtime.at(request.leaf_id);
                    auto& lp = state.paid_lp;
                    if (r175::research().epoch_reuse) {
                        const auto point=r175::vectorPath(request.canonical_model_path);
                        state.primal_digest=std::filesystem::exists(point) ? fileSha256(point) : "";
                    }
                    lp.call = out.native_evidence_call;
                    lp.epoch = incumbent_epoch;
                    lp.generation = state.artifact_generation;
                    lp.leaf = request.leaf_id;
                    lp.model_sha = request.canonical_model_fingerprint;
                    lp.lower = request.gamma_L;
                    lp.upper = request.gamma_U;
                    lp.cutoff = request.verified_cutoff;
                    lp.raw = out.lp_objective_value;
                    lp.qualified = out.native_bound;
                    lp.valid = out.attempted && out.available && out.solver_finalization_reached &&
                        out.optimize_return_code == 0 && out.failure_reason == "none" && out.lp_terminal_valid &&
                        out.optimal && !out.infeasible && !out.interrupted && !out.optional_unknown &&
                        out.lp_objective_value_available && out.native_bound_available &&
                        out.model_fingerprint_matches_request && out.exact_zero_gap_roundtrip &&
                        out.feasibility_consistency_gate && native_evidence && native_evidence->proofUsable();
                }
            }
            if(round141().enabled()&&request.solve_kind==FixedIntervalSolveKind::PaperLpRelaxation&&request.leaf_id=="L0"&&!round141().root_qualified&&
                out.lp_terminal_valid&&out.optimal&&out.native_bound_available&&out.exact_zero_gap_roundtrip&&out.model_fingerprint_matches_request&&
                out.feasibility_consistency_gate&&out.solver_finalization_reached&&out.optimize_return_code==0&&out.failure_reason=="none") {
                round141().root_artifact=runtime.at("L0").artifact;round141().root_cutoff=request.verified_cutoff;round141().root_qualified=true;
                round141Event("normal_root_LP_captured","\"SHA\":\""+request.canonical_model_fingerprint+"\",\"bound\":"+round141_detail::number(out.native_bound)+",\"extra_Optimize\":0");
            }
            if(round120) {
                if(!native_evidence || !native_evidence->enabled() || round120->failed())
                    throw std::runtime_error("PROOF_RELIABILITY_PRIORITY: round120_evidence_or_dependency_failed");
                if(out.incumbent_available && out.incumbent_independently_verified)
                    round120->observe(out.incumbent_routes,out.native_evidence_call);
                if(request.solve_kind==FixedIntervalSolveKind::PaperLpRelaxation &&
                    (request.leaf_id=="L0.0" || request.leaf_id=="L0.1") &&
                    out.lp_terminal_valid && out.optimal && out.native_bound_available &&
                    out.exact_zero_gap_roundtrip && out.model_fingerprint_matches_request &&
                    out.feasibility_consistency_gate && out.solver_finalization_reached &&
                    out.optimize_return_code==0 && out.failure_reason=="none") {
                    Round119Certificate c;c.parent="L0";c.leaf=request.leaf_id;c.depth=0;
                    c.side=request.leaf_id=="L0.0"?0:1;c.call=out.native_evidence_call;c.epoch=incumbent_epoch;
                    c.model=request.canonical_model_fingerprint;c.path=request.canonical_model_path.string();
                    c.scope=request.canonical_model_scope;c.status=out.native_status;
                    c.parent_lower=root_gamma_L;c.parent_upper=root_gamma_U;c.lower=request.gamma_L;c.upper=request.gamma_U;
                    c.cutoff=request.verified_cutoff;c.bound=out.native_bound;c.available_seconds=processElapsedSeconds(options);
                    round120->add(c);
                }
                if(request.round120_proof) {
                    std::ostringstream fields;fields<<"\"call\":"<<out.native_evidence_call<<",\"leaf\":"<<std::quoted(request.leaf_id)
                        <<",\"model\":"<<std::quoted(request.canonical_model_fingerprint)
                        <<",\"status\":"<<std::quoted(out.native_status)<<",\"attempted\":"<<(out.attempted?"true":"false")
                        <<",\"return_code\":"<<out.optimize_return_code;
                    round120->record("extended_native_returned",fields.str());
                }
            }
            if(round119) {
                if(!native_evidence || !native_evidence->enabled())
                    throw std::runtime_error("round119_evidence_observer_failed");
                if(out.incumbent_available && out.incumbent_independently_verified)
                    round119->observe(out.incumbent_routes,out.native_evidence_call);
                if(request.solve_kind==FixedIntervalSolveKind::PaperLpRelaxation &&
                    out.lp_terminal_valid && out.optimal && out.native_bound_available &&
                    out.exact_zero_gap_roundtrip && out.model_fingerprint_matches_request &&
                    out.feasibility_consistency_gate && out.solver_finalization_reached &&
                    out.optimize_return_code==0 && out.failure_reason=="none") {
                    const auto dot=request.leaf_id.find_last_of('.');
                    const auto* p=dot==std::string::npos ? nullptr :
                        scheduler.findLeaf(request.leaf_id.substr(0,dot));
                    const auto side=dot==std::string::npos ? std::string{} : request.leaf_id.substr(dot+1);
                    if(p && (side=="0" || side=="1")) {
                        const double mid=p->gamma_L+(p->gamma_U-p->gamma_L)/2;
                        const int index=side=="0"?0:1;
                        if(request.gamma_L==(index==0?p->gamma_L:mid) &&
                            request.gamma_U==(index==0?mid:p->gamma_U)) {
                            Round119Certificate c;
                            c.parent=p->id;c.leaf=request.leaf_id;c.depth=p->split_depth;c.side=index;
                            c.call=out.native_evidence_call;c.epoch=incumbent_epoch;
                            c.model=request.canonical_model_fingerprint;c.path=request.canonical_model_path.string();
                            c.scope=request.canonical_model_scope;c.status=out.native_status;
                            c.parent_lower=p->gamma_L;c.parent_upper=p->gamma_U;
                            c.lower=request.gamma_L;c.upper=request.gamma_U;
                            c.cutoff=request.verified_cutoff;c.bound=out.native_bound;
                            c.available_seconds=processElapsedSeconds(options);round119->add(std::move(c));
                        }
                    }
                }
            }
            // Failed scoped calls contribute no new bound/terminal status,
            // but an independently verified physical UB remains global.
            if (options.round107_frontier_struct &&
                (!out.feasibility_consistency_gate || !out.solver_finalization_reached) &&
                out.incumbent_available && out.incumbent_independently_verified &&
                out.incumbent_objective < verified_ub - 1e-9) {
                verified_ub = out.incumbent_objective; best_routes = out.incumbent_routes; ++incumbent_epoch;
                std::string reason;
                if (!scheduler.tightenVerifiedCutoff(verified_ub, &reason))
                    throw std::runtime_error("round107_failed_call_physical_UB_handoff:" + reason);
                persistCurrentWitness(verified_ub, best_routes, "round107_failed_call_physical_UB.json");
            }
            if(round65_witness_audit && out.incumbent_available && out.incumbent_independently_verified)
                persistCurrentWitness(out.incumbent_objective,out.incumbent_routes,
                    "native_"+std::to_string(round65_native_witness_count++)+"_witness.json");
        };
        auto admitNative = [&](FixedIntervalMipOutcome& out) {
            if(native_evidence && !native_evidence->proofUsable() &&
               native_evidence->bestObjective()<verified_ub) {
                verified_ub=native_evidence->bestObjective();
                best_routes=native_evidence->bestRoutes();++incumbent_epoch;
            }
            if (!options.round92_handling_activation) return;
            round92RequireProofEnvironment();
            if (out.incumbent_independently_verified) {
                if (!out.incumbent_available)
                    throw std::runtime_error("round92_native_incumbent_flag_mismatch");
                const Verification admitted = round92AdmitWitness(
                    instance, out.incumbent_routes, options.lambda,
                    out.incumbent_objective);
                out.incumbent_objective = admitted.objective;
            }
        };
        if (!options.round65_budget) {auto out=backend->solve(request);out.round103_preparation_seconds=hull_preparation_seconds;admitNative(out);captureNative(out);return out;}
        const bool optional = request.solve_kind == FixedIntervalSolveKind::PaperLpRelaxation;
        const auto grant = proof_budget.grant(globalDeadlineRemaining());
        if (optional && !grant.allowed()) {
            FixedIntervalMipOutcome unknown;
            unknown.optional_unknown = true;
            unknown.native_status = "OPTIONAL_BUDGET_EXHAUSTED";
            proof_budget.charge(true, 0, 0, request.leaf_id, unknown.native_status, grant);
            return unknown;
        }
        if (optional) {
            request.optional_work_limit = grant.work;
            request.global_deadline_remaining_seconds = grant.seconds;
        }
        const auto start = PaperClock::now();
        const double optional_seconds_before = proof_budget.optional_seconds;
        request.round65_budget = &proof_budget;
        auto out = backend->solve(request);
        admitNative(out);
        captureNative(out);
        const double seconds = std::chrono::duration<double>(PaperClock::now()-start).count();
        if (!out.round65_optional_base_charged) proof_budget.charge(optional, out.work, seconds, request.leaf_id + "|" +
            request.canonical_model_fingerprint, out.native_status, optional ? grant : Round65Budget::Grant{});
        else proof_budget.charge(true, 0, std::max(0., seconds -
            (proof_budget.optional_seconds - optional_seconds_before)), request.leaf_id,
            "backend_type_restore_and_finalization", {});
        if (optional && !(out.lp_terminal_valid && out.exact_zero_gap_roundtrip &&
            out.model_fingerprint_matches_request && out.feasibility_consistency_gate)) {
            out.optional_unknown = true;
            // No partial primal objective or unchecked dual evidence is exported.
            out.optimal = out.infeasible = out.native_bound_available = false;
            // A normal limit preserves the restored model. A damaged type or
            // identity transition must never reach core MIP as a relaxation.
            if (!out.integer_domain_restored || !out.model_fingerprint_matches_request)
                backend->discardLeaf(request.leaf_id);
        }
        if (!out.optional_unknown && optional) {
            if (out.round65_proof_bound_available) out.native_bound = std::max(out.native_bound, out.round65_proof_bound);
            if (out.round65_proof_infeasible) {out.infeasible=true;out.optimal=false;}
        }
        return out;
    };
    // Validate a complete transaction on a copy. Neither a callback nor a
    // failed split can partially replace the live cover.
    auto commitRound119 = [&](const ControllingLeaf& old_leaf,
                              const Round119Contraction& d) {
        if(!round119 || !d.available)return false;
        const auto v=verifySolution(instance,round119->routes(),options.lambda);
        if(!v.feasible || !v.errors.empty() || v.objective!=round119->upper())
            throw std::runtime_error("round119_handoff_physical_verification");
        const auto& proof=round119->proof(d.proof);
        const double U=v.objective;
        if(!(U+scheduler.certificateTolerance()<std::min(proof.bound,proof.cutoff)))
            throw std::runtime_error("round119_handoff_predicate_changed");
        std::vector<ControllingLeaf> children(2);
        const auto generation=round119_generation+1;
        for(int side=0;side<2;++side) {
            auto& c=children[side];c.id=old_leaf.id+".pc"+std::to_string(generation)+"."+std::to_string(side);
            c.parent_id=old_leaf.id;c.child_index=side;c.split_depth=old_leaf.split_depth+1;
            c.gamma_L=side==0?old_leaf.gamma_L:d.split;c.gamma_U=side==0?d.split:old_leaf.gamma_U;
            c.cutoff=U;c.base_lower_bound=old_leaf.lower_bound;
            c.lower_bound=std::max(old_leaf.lower_bound,side==0?d.left_bound:d.right_bound);
            c.lower_bound_sources={"inherited_parent_valid_bound"};
        }
        const bool eligible_start=!d.close_both && v.G>=children[1-d.removed_side].gamma_L &&
            v.G<=children[1-d.removed_side].gamma_U;
        // A global own incumbent may belong to another live obligation. In
        // that case the unchanged mapper clears/skips an out-of-scope Start;
        // it supplies no historical fleet and does not refute this certificate.
        ControllingLeafScheduler transaction=scheduler;
        std::string reason;
        if(!transaction.tightenVerifiedCutoff(U,&reason) ||
            !transaction.splitLeafAtomically(old_leaf.id,children,&reason))
            throw std::runtime_error("round119_atomic_proposal_failed:"+reason);
        for(int side=0;side<2;++side) if(side==d.removed_side || d.close_both) {
            if(!transaction.setStatus(children[side].id,ControllingLeafStatus::Fathomed,
                    "round119_paid_bound_no_strict_improver",&reason))
                throw std::runtime_error("round119_complement_archive_failed:"+reason);
        }
        if(!transaction.parentChildCoverageValid(&reason))
            throw std::runtime_error("round119_atomic_coverage_failed:"+reason);
        // All backend calls have returned before this point; no native tree,
        // local cut or basis migration is claimed.
        backend->discardLeaf(old_leaf.id);
        scheduler=std::move(transaction);round119_generation=generation;
        round119->consumed(d);round119_pending=false;
        if(U<verified_ub-1e-9) {verified_ub=U;best_routes=round119->routes();++incumbent_epoch;}
        persistCurrentWitness(verified_ub,best_routes,"round119_handoff_"+std::to_string(generation)+".json");
        std::ostringstream fields;fields<<std::setprecision(17)<<"\"parent\":"<<std::quoted(old_leaf.id)
            <<",\"generation\":"<<generation<<",\"epoch\":"<<incumbent_epoch
            <<",\"old_lower\":"<<old_leaf.gamma_L<<",\"old_upper\":"<<old_leaf.gamma_U
            <<",\"new_lower\":"<<children[1-d.removed_side].gamma_L
            <<",\"new_upper\":"<<children[1-d.removed_side].gamma_U
            <<",\"new_leaf\":"<<std::quoted(children[1-d.removed_side].id)
            <<",\"removed_side\":"<<d.removed_side<<",\"close_both\":"<<d.close_both
            <<",\"proof_call\":"<<proof.call<<",\"proof_model\":"<<std::quoted(proof.model)
            <<",\"proof_cutoff\":"<<proof.cutoff<<",\"proof_bound\":"<<proof.bound
            <<",\"U\":"<<U<<",\"margin\":"<<std::min(proof.bound,proof.cutoff)-U-scheduler.certificateTolerance()
            <<",\"own_G_true\":"<<v.G<<",\"eligible_own_Start\":"<<eligible_start
            <<",\"left_bound\":"<<d.left_bound<<",\"right_bound\":"<<d.right_bound
            <<",\"global_L\":"<<scheduler.globalLowerBound()<<",\"depth\":"<<children[0].split_depth
            <<",\"deadline_remaining\":"<<globalDeadlineRemaining();
        round119->record("atomic_contraction_committed",fields.str());
        events<<elapsedTelemetry()<<",round119_atomic_contraction,"<<old_leaf.id<<','
            <<old_leaf.gamma_L<<','<<old_leaf.gamma_U<<",replaced,"<<scheduler.globalLowerBound()
            <<','<<verified_ub<<",paid_child_bound_cutoff_complement\n";
        writeGlobalTrace(processElapsedSeconds(options),elapsedTelemetry(),"round119_atomic_contraction",
            old_leaf.id,scheduler.globalLowerBound(),otherRelevantMinimum(old_leaf.id),
            "returned_proof_strict_subdomain_complete_archived_cover");
        return true;
    };
    auto ensureArtifact = [&](const ControllingLeaf& leaf,
                              PaperLeafRuntime& state,
                              bool native_mip = false) -> bool {
        if (round127Md() && state.artifact_ready &&
            state.artifact_incumbent_epoch != incumbent_epoch) {
            result.external_gini_tree_failure_reason="round127_md_static_root_epoch_change_forbidden";
            return false;
        }
        if (state.artifact_ready &&
            state.artifact_incumbent_epoch != incumbent_epoch) {
            if (!std::filesystem::exists(state.artifact.path) ||
                fileSha256(state.artifact.path) != state.artifact.sha256) {
                ++result.external_gini_tree_canonical_artifact_invalidation_count;
                result.external_gini_tree_failure_reason =
                    "paper_immutable_artifact_changed:" + leaf.id;
                return false;
            }
            // The canonical model contains the verified-incumbent row. A
            // tighter independently verified incumbent therefore starts a
            // new model epoch: retained native state and LP evidence from the
            // old cutoff must not be reused.
            backend->discardLeaf(leaf.id);
            ++result.external_gini_tree_canonical_artifact_invalidation_count;
            state.artifact_ready = false;
            state.artifact = CanonicalCompactModelArtifact{};
            state.artifact_incumbent_epoch = -1;
            state.lp_complete = false;
            state.lp = PaperLpResult{};
            state.lp_incumbent_epoch = -1;
            state.lp_artifact_sha256.clear();
            state.terminal_mip_started = false;
            state.terminal_ready = false;
            state.c6_children_ready = false;
            state.c6_cached_children.clear();
            state.paid_lp = {};
            state.retained_am_generation = -1;
            state.round43_lp_g_available = false;
            state.round43_lp_objective_available = false;
            state.round43_lp_work = 0.0;
        }
        const bool desired_stock = round139().stock(native_mip);
        if (round139().enabled() && state.artifact_ready &&
            state.artifact_stock_rlt != desired_stock) {
            if (!std::filesystem::exists(state.artifact.path) ||
                fileSha256(state.artifact.path) != state.artifact.sha256)
                throw std::runtime_error("round139_immutable_role_artifact_changed:" + leaf.id);
            backend->discardLeaf(leaf.id);
            ++result.external_gini_tree_canonical_artifact_invalidation_count;
            state.artifact_ready = false;
            state.artifact = CanonicalCompactModelArtifact{};
            // Same domain/cutoff: retain paid LP evidence and scheduler bounds.
            // An epoch change above still invalidates them under the old policy.
        }
        if (state.artifact_ready) {
            if (std::filesystem::exists(state.artifact.path) &&
                fileSha256(state.artifact.path) == state.artifact.sha256) {
                ++result.external_gini_tree_canonical_artifact_cache_hit_count;
                return true;
            }
            ++result.external_gini_tree_canonical_artifact_invalidation_count;
            result.external_gini_tree_failure_reason =
                "paper_immutable_artifact_changed:" + leaf.id;
            return false;
        }
        if (globalDeadlineRemaining() <= 0.0) {
            stopAtDeadline();
            return false;
        }
        CanonicalCompactModelSpec spec;
        const Round50IntervalMipPolicy interval_policy =
            parseRound50IntervalMipPolicy(
                options.external_gini_interval_mip_policy);
        spec.round51_subset_duration_big_m =
            interval_policy.subset_duration_big_m;
        spec.station_state_formulation =
            interval_policy.station_state_formulation;
        spec.sparse_family_removal =
            interval_policy.sparse_family_removal;
        spec.strengthened = true;
        spec.interval_restricted = true;
        spec.gamma_L = leaf.gamma_L;
        spec.gamma_U = leaf.gamma_U;
        spec.add_verified_incumbent_row = true;
        if (options.round92_handling_activation)
            spec.round92_handling_cache = &round92_handling_cache;
        spec.verified_incumbent = verified_ub;
        spec.incumbent_epsilon = 0.0;
        if (round43_active || round44_active) {
            spec.objective_gini_envelope_facets =
                state.round43_inherited_facets;
        }
        const auto build_started = PaperClock::now();
        if (!first_model_build_recorded) {
            recordProcessPhase(
                options, "root_canonical_model_construction_start", "start",
                "leaf=" + leaf.id);
            recordProcessPhase(
                options, "first_interval_model_build", "start",
                "leaf=" + leaf.id);
        }
        // Retain the exact bytes referenced by every earlier native event.
        // A cutoff epoch invalidates native state without overwriting its
        // historical canonical matrix, needed for independent scope replay.
        state.artifact_generation =
            result.external_gini_tree_canonical_artifact_generation_count + 1;
        {
            Round139StockWriterScope writer_scope(desired_stock);
            state.artifact = writeCanonicalCompactModel(
                instance, options, artifact_dir / "models" /
                    (leaf.id + "_epoch_" + std::to_string(incumbent_epoch) +
                     "_generation_" + std::to_string(state.artifact_generation) + ".lp"),
                spec);
        }
        state.artifact_stock_rlt = desired_stock;
        if(round146().enabled&&state.artifact.written){
            const auto base=state.artifact;
            state.artifact=round146_detail::embed(instance,base,
                base.path.parent_path()/(base.path.stem().string()+"_round146_GD.lp"));
        }
        if(round151().mode!="off"&&state.artifact.written){
            const auto base=state.artifact;
            state.artifact=round151_detail::embed(instance,base,verified_ub,
                base.path.parent_path()/(base.path.stem().string()+"_round151_caps.lp"));
        }
        if(round153().enabled&&state.artifact.written){
            const auto base=state.artifact;
            state.artifact=round153_detail::embed(instance,base,verified_ub,
                base.path.parent_path()/(base.path.stem().string()+"_round153_floor.lp"),globalDeadlineRemaining());
            if(round154Enabled()&&!round154().complete_root){
                round154().complete_root=leaf.id=="L0"&&leaf.parent_id.empty()&&initial.size()==1&&
                    base.gamma_L==root_gamma_L&&base.gamma_U==root_gamma_U&&
                    round153().gamma_L==root_gamma_L&&round153().gamma_U==root_gamma_U&&
                    round153().root_source_sha==base.sha256;
            }
            if(round153().global_stop||globalDeadlineRemaining()<=0.0){
                const double partial_build_seconds=std::chrono::duration<double>(PaperClock::now()-build_started).count();
                total_model_build_seconds+=partial_build_seconds;
                if(options.round65_budget)proof_budget.charge(true,0,partial_build_seconds,leaf.id,"canonical_build_deadline",Round65Budget::Grant{});
                stopAtDeadline();return false;
            }
        }
        if(round149().enabled&&state.artifact.written){
            const auto base=state.artifact;
            state.artifact=round149_detail::embed(instance,base,verified_ub,
                base.path.parent_path()/(base.path.stem().string()+"_round149_PF.lp"));
        }
        if(round148().ready&&state.artifact.written){
            const auto base=state.artifact;
            state.artifact=round148_detail::embed(instance,base,verified_ub,
                base.path.parent_path()/(base.path.stem().string()+"_round148_shared_S.lp"));
        }
        if(round144().ready&&state.artifact.written) {
            round144_detail::require(native_evidence&&native_evidence->proofUsable(),"inherited_proof_dependency_revoked");
            const auto base=state.artifact;
            state.artifact=round144_detail::embed(instance,base,verified_ub,
                base.path.parent_path()/(base.path.stem().string()+"_round144_compact.lp"));
        }
#if EXACT_EBRP_ENABLE_GUROBI
        if(round162().ready&&state.artifact.written){
            const auto base=state.artifact;
            state.artifact=embedRound162Row(instance,base,verified_ub,
                base.path.parent_path()/(base.path.stem().string()+"_round162_PC.lp"));
        }
#endif
        if(round141().ready&&state.artifact.written) {
            round141_detail::require(native_evidence&&native_evidence->proofUsable(),"inherited_proof_dependency_revoked");
            round141_detail::require(round141().choice.input_sha==fileSha256(instance.path),"inherited_source_input_identity");
            const auto base=state.artifact;
            state.artifact=round141Embed(base,verified_ub,base.path.parent_path()/(base.path.stem().string()+"_round141_"+round141().mode+".lp"));
            round141Event("floor_inherited","\"leaf\":"+std::string("\"")+leaf.id+"\",\"SHA\":\""+state.artifact.sha256+"\"");
        }
        if(round120 && round120->installed() && state.artifact.written) {
            const auto base=state.artifact;
            state.artifact=extendRound120Artifact(base,round120->pair(),options.round120_native_proof=="d1",
                base.path.parent_path()/(base.path.stem().string()+"_round120_"+options.round120_native_proof+".lp"));
            std::ostringstream fields;fields<<"\"leaf\":"<<std::quoted(leaf.id)<<",\"epoch\":"<<incumbent_epoch
                <<",\"base_model\":"<<std::quoted(base.sha256)<<",\"model\":"<<std::quoted(state.artifact.sha256);
            round120->record("extension_carried_original_artifact_generation",fields.str());
        }
        if (options.round92_handling_activation) {
            const auto& a = state.artifact;
            round92_handling_ledger
                << csvField(leaf.id) << ',' << incumbent_epoch << ','
                << csvField(a.path.string()) << ',' << csvField(a.sha256)
                << ',' << csvField(a.model_scope) << ',' << (a.written ? 1 : 0)
                << ',' << a.round92_handling_rows
                << ',' << a.round92_handling_first_row_id
                << ',' << a.round92_handling_last_row_id
                << ',' << a.round92_handling_B
                << ',' << csvField(a.round92_handling_reason)
                << ',' << (a.round92_handling_exact_floor ? 1 : 0)
                << ',' << (a.round92_handling_cache_hit ? 1 : 0)
                << ',' << round92_handling_cache.hits
                << ',' << round92_handling_cache.misses
                << ',' << a.round92_handling_normalization_seconds
                << ',' << a.round92_handling_lookup_seconds
                << ',' << a.round92_handling_preparation_seconds
                << ',' << Round92HandlingActivationCache::kProofVersion
                << ',' << a.round92_handling_c_lower
                << ',' << a.round92_handling_lmin_lower
                << ',' << a.round92_handling_lmin_upper
                << ',' << a.round92_handling_physical_horizon_upper
                << ',' << a.round92_handling_common_horizon_upper
                << ',' << a.round92_handling_quotient_lower
                << ',' << a.round92_handling_quotient_upper
                << ',' << csvField(a.failure_reason) << '\n';
            round92_handling_ledger.flush();
            if (!round92_handling_ledger)
                throw std::runtime_error("round92_handling_ledger_write_failed");
        }
        const double build_seconds = std::chrono::duration<double>(
            PaperClock::now() - build_started).count();
        total_model_build_seconds += build_seconds;
        if (options.round65_budget) proof_budget.charge(true, 0, build_seconds,
            leaf.id, "canonical_build", Round65Budget::Grant{});
        ++result.external_gini_tree_canonical_artifact_generation_count;
        if (!first_model_build_recorded) {
            recordProcessPhase(
                options, "static_row_factory_preparation_complete",
                state.artifact.written ? "complete" : "failed",
                "canonical strengthened interval row factory");
            recordProcessPhase(
                options, "root_canonical_model_construction_complete",
                state.artifact.written ? "complete" : "failed",
                "leaf=" + leaf.id);
            recordProcessPhase(
                options, "first_interval_model_build_complete",
                state.artifact.written ? "complete" : "failed",
                "leaf=" + leaf.id);
            first_model_build_recorded = true;
        }
        state.artifact_ready = state.artifact.written;
        state.artifact_incumbent_epoch =
            state.artifact_ready ? incumbent_epoch : -1;
        if (!state.artifact_ready) {
            result.external_gini_tree_failure_reason =
                "paper_static_leaf_model_build_failed:" +
                state.artifact.failure_reason;
        }
        return state.artifact_ready;
    };

    prepareRound139Mip = [&](FixedIntervalMipRequest& request) {
        auto& state = runtime.at(request.leaf_id);
        if (!state.artifact_ready || state.artifact.sha256 != request.canonical_model_fingerprint)
            throw std::runtime_error("round139_request_artifact_mismatch:" + request.leaf_id);
        ControllingLeaf leaf;
        leaf.id = request.leaf_id;
        leaf.gamma_L = request.gamma_L;
        leaf.gamma_U = request.gamma_U;
        if (!ensureArtifact(leaf, state, true))
            throw std::runtime_error("round139_mip_artifact_build_failed:" + request.leaf_id);
        request.canonical_model_path = state.artifact.path;
        request.canonical_model_fingerprint = state.artifact.sha256;
        request.canonical_model_scope = state.artifact.model_scope;
        request.canonical_row_signature = state.artifact.row_signature;
        // Rebuilding is paid from the same complete-process deadline.
        request.global_deadline_remaining_seconds = globalDeadlineRemaining();
    };

    auto solveLp = [&](const ControllingLeaf& leaf,
                       PaperLeafRuntime& state) -> bool {
        if (state.lp_complete &&
            state.lp_incumbent_epoch == incumbent_epoch) return true;
        if (!ensureArtifact(leaf, state)) return false;
#if EXACT_EBRP_ENABLE_GUROBI
        if(round162().enabled&&!round162().attempted){
            if(leaf.id!="L0"||leaf.gamma_L!=root_gamma_L||leaf.gamma_U!=root_gamma_U)
                throw std::runtime_error("round162_initial_complete_root_only");
            state.artifact=prepareRound162Root(instance,options,state.artifact,verified_ub,best_routes,
                artifact_dir/"round162",globalDeadlineRemaining);
        }
#endif
        if(round144().enabled&&!round144().attempted) {
            using namespace round144_detail;auto& c=round144();
            require(leaf.id=="L0"&&leaf.gamma_L==root_gamma_L&&leaf.gamma_U==root_gamma_U,"initial_root_source_only");
            c.attempted=true;c.cutoff=verified_ub;const auto begin=PaperClock::now();
            const auto rn=round145().enabled?round145_detail::block(instance,state.artifact):block(instance,state.artifact);
            if(rn.applicable) {
                const auto source=append(state.artifact,rn.rows,rn.columns,artifact_dir/"models/round144_RN_source.lp","RN_source");
                c.source_sha=source.sha256;
                FixedIntervalMipRequest probe;probe.interval_mip_policy=options.external_gini_interval_mip_policy;
                probe.solve_kind=FixedIntervalSolveKind::PaperLpRelaxation;probe.leaf_id=leaf.id;
                probe.gamma_L=leaf.gamma_L;probe.gamma_U=leaf.gamma_U;probe.verified_cutoff=verified_ub;
                probe.global_deadline_remaining_seconds=globalDeadlineRemaining();probe.new_leaf=true;
                probe.canonical_model_path=source.path;probe.canonical_model_fingerprint=source.sha256;
                probe.canonical_model_scope=source.model_scope;probe.canonical_row_signature=source.row_signature;
                probe.native_log_path=artifact_dir/"native_logs/L0_round144_source.gurobi.log";
                probe.capture_lp_primal_dual_evidence=true;
                // Restore the disposable source's original integer types before
                // releasing it, preserving the existing complete LP lifecycle
                // accounting. It is still explicitly discarded below.
                probe.incremental_model_reuse_enabled=true;probe.retain_model_after_solve=true;
                const auto source_out=[&](){
                    struct SourceScope {
                        SourceScope(){require(!round143().rn,"persistent_RN_conflict");round144().source_running=true;round143().rn=true;}
                        ~SourceScope(){round143().rn=false;round144().source_running=false;}
                    } scope;
                    return solveBudgeted(probe);
                }();
                if(source_out.attempted)optimize<<leaf.id<<",LP,"<<csvField(source_out.native_status)<<','<<source_out.optimize_return_code<<','<<probe.global_deadline_remaining_seconds<<','
                    <<source_out.solver_runtime_seconds<<','<<source_out.work<<','<<source_out.nodes<<','<<source_out.simplex_iterations<<','<<source_out.barrier_iterations<<','<<source_out.memory_gb<<','
                    <<source.sha256<<','<<source_out.in_memory_model_reused<<','<<source_out.integer_domain_restored<<','<<csvField(source_out.basis_reuse_status)<<','<<csvField(source_out.native_log_path)<<'\n';
                // No source handle, point or bound is installed as formal control.
                backend->discardLeaf(leaf.id);
                const bool qualified=source_out.lp_terminal_valid&&source_out.optimal&&source_out.native_bound_available&&source_out.exact_zero_gap_roundtrip&&
                    source_out.model_fingerprint_matches_request&&source_out.feasibility_consistency_gate&&source_out.solver_finalization_reached&&source_out.optimize_return_code==0&&
                    source_out.failure_reason=="none"&&source_out.lp_primal_dual_evidence_available&&source_out.lp_constraint_evidence_available&&native_evidence&&native_evidence->proofUsable();
                if(qualified)project(rn,source_out,artifact_dir/"round144_projection.json",round145().enabled?"r145_PC":"r144_PC",round145().enabled);
                std::ofstream f(artifact_dir/"round144_source.json");f<<std::setprecision(17)<<"{\"qualified\":"<<(qualified?"true":"false")
                    <<",\"source_SHA\":"<<std::quoted(source.sha256)<<",\"base_SHA\":"<<std::quoted(state.artifact.sha256)
                    <<",\"source_call\":"<<source_out.native_evidence_call<<",\"status\":"<<std::quoted(source_out.native_status)
                    <<",\"failure\":"<<std::quoted(source_out.failure_reason)<<",\"source_objective\":"<<(source_out.lp_objective_value_available?round141_detail::number(source_out.lp_objective_value):"null")
                    <<",\"source_bound\":"<<(source_out.native_bound_available?round141_detail::number(source_out.native_bound):"null")
                    <<",\"Runtime\":"<<source_out.solver_runtime_seconds<<",\"Work\":"<<source_out.work<<",\"total_preparation_seconds\":"<<std::chrono::duration<double>(PaperClock::now()-begin).count()
                    <<",\"source_lower\":"<<c.lower<<",\"source_upper\":"<<c.upper<<",\"source_cutoff\":"<<c.cutoff<<",\"source_RN_columns\":"<<rn.columns.size()
                    <<",\"PC_emitted\":"<<(c.ready?"true":"false")<<",\"formal_RN_columns\":0,\"formal_control_from_source\":false,\"source_solves\":1}\n";f.close();require(bool(f),"source_receipt_write");
                if(!qualified){result.external_gini_tree_failure_reason="round144_source_not_qualified:"+source_out.failure_reason;if(source_out.interrupted)stopAtDeadline();return false;}
                if(c.ready){const auto base=state.artifact;
                    state.artifact=embed(instance,base,verified_ub,base.path.parent_path()/(base.path.stem().string()+"_round144_compact.lp"));}
            } else {
                std::ofstream f(artifact_dir/"round144_source.json");f<<"{\"qualified\":false,\"applicable\":false,\"reason\":\"no_proved_positive_denominator\",\"source_solves\":0,\"formal_RN_columns\":0}\n";
                f.close();require(bool(f),"inapplicable_receipt_write");
            }
        }
        if (options.round65_budget && state.round65_core_due) return true;
        const double remaining = globalDeadlineRemaining();
        if (remaining <= 0.0) {
            stopAtDeadline();
            return false;
        }
        FixedIntervalMipRequest request;
        request.interval_mip_policy =
            options.external_gini_interval_mip_policy;
        request.solve_kind = FixedIntervalSolveKind::PaperLpRelaxation;
        request.leaf_id = leaf.id;
        request.gamma_L = leaf.gamma_L;
        request.gamma_U = leaf.gamma_U;
        request.verified_cutoff = verified_ub;
        request.global_deadline_remaining_seconds = remaining;
        request.new_leaf = true;
        request.warm_start_enabled = false;
        request.canonical_model_path = state.artifact.path;
        request.canonical_model_fingerprint = state.artifact.sha256;
        request.canonical_model_scope = state.artifact.model_scope;
        request.canonical_row_signature = state.artifact.row_signature;
        request.native_log_path = artifact_dir / "native_logs" /
            (leaf.id + "_lp.gurobi.log");
        request.incremental_model_reuse_enabled = incremental_model_reuse;
        request.retain_model_after_solve = incremental_model_reuse;
        request.capture_lp_primal_dual_evidence = round49_active || (round148().enabled&&!round148().attempted);
        if (!first_lp_launch_recorded) {
            recordProcessPhase(
                options, "first_lp_optimize_launch", "start",
                "leaf=" + leaf.id);
            first_lp_launch_recorded = true;
        }
        FixedIntervalMipOutcome outcome = solveBudgeted(request);
        if (outcome.attempted) optimize << leaf.id << ",LP," << csvField(outcome.native_status) << ','
                 << outcome.optimize_return_code << ',' << remaining << ','
                 << outcome.solver_runtime_seconds << ',' << outcome.work << ','
                 << outcome.nodes << ',' << outcome.simplex_iterations << ','
                 << outcome.barrier_iterations << ',' << outcome.memory_gb << ','
                 << state.artifact.sha256 << ','
                 << outcome.in_memory_model_reused << ','
                 << outcome.integer_domain_restored << ','
                 << csvField(outcome.basis_reuse_status) << ','
                 << csvField(outcome.native_log_path) << '\n';
        if(round148().enabled&&!round148().attempted){
            round148_detail::generate(request,outcome,artifact_dir/"round148_selection.json");
            if(round148().ready){
                const auto base=state.artifact;
                state.artifact=round148_detail::embed(instance,base,verified_ub,
                    base.path.parent_path()/(base.path.stem().string()+"_round148_shared_S.lp"));
                backend->discardLeaf(leaf.id);
                state.lp_complete=false;state.lp=PaperLpResult{};state.lp_incumbent_epoch=-1;state.lp_artifact_sha256.clear();
                state.c6_children_ready=false;state.c6_cached_children.clear();
                state.terminal_mip_started=false;state.terminal_ready=false;
                state.round43_lp_g_available=false;state.round43_lp_objective_available=false;state.round43_lp_work=0;
                request.canonical_model_path=state.artifact.path;request.canonical_model_fingerprint=state.artifact.sha256;
                request.canonical_model_scope=state.artifact.model_scope;request.canonical_row_signature=state.artifact.row_signature;
                request.native_log_path=artifact_dir/"native_logs"/(leaf.id+"_lp_round148.gurobi.log");
                request.global_deadline_remaining_seconds=globalDeadlineRemaining();request.capture_lp_primal_dual_evidence=false;
                outcome=solveBudgeted(request);
                if(outcome.attempted)optimize<<leaf.id<<",LP,"<<csvField(outcome.native_status)<<','<<outcome.optimize_return_code<<','<<request.global_deadline_remaining_seconds<<','
                    <<outcome.solver_runtime_seconds<<','<<outcome.work<<','<<outcome.nodes<<','<<outcome.simplex_iterations<<','<<outcome.barrier_iterations<<','<<outcome.memory_gb<<','
                    <<state.artifact.sha256<<','<<outcome.in_memory_model_reused<<','<<outcome.integer_domain_restored<<','<<csvField(outcome.basis_reuse_status)<<','<<csvField(outcome.native_log_path)<<'\n';
            }
        }
        if (outcome.optional_unknown) {
            state.round65_core_due = true;
            state.lp = PaperLpResult{};
            state.lp.lower_bound = leaf.lower_bound;
            return true;
        }
        if (outcome.interrupted) {
            stopAtDeadline();
            return false;
        }
        state.lp.terminal_valid = outcome.lp_terminal_valid &&
            outcome.exact_zero_gap_roundtrip &&
            outcome.model_fingerprint_matches_request &&
            outcome.feasibility_consistency_gate;
        state.lp.optimal = outcome.optimal;
        state.lp.infeasible = outcome.infeasible;
        state.lp.bound_available = outcome.native_bound_available;
        state.lp.lower_bound = outcome.native_bound;
        copyLpPrimalDualEvidence(outcome, state.lp);
        state.round43_lp_g_available = outcome.lp_g_value_available;
        state.round43_lp_g = outcome.lp_g_value;
        state.round43_lp_objective_available =
            outcome.lp_objective_value_available;
        state.round43_lp_objective = outcome.lp_objective_value;
        state.round43_lp_work = outcome.work;
        state.lp_complete = state.lp.terminal_valid;
        state.lp_incumbent_epoch =
            state.lp_complete ? incumbent_epoch : -1;
        state.lp_artifact_sha256 = state.lp_complete
            ? state.artifact.sha256 : std::string{};
        state.lp_gamma_L = leaf.gamma_L;
        state.lp_gamma_U = leaf.gamma_U;
        lp_ledger << leaf.id << ',' << csvField(leaf.parent_id) << ','
                  << leaf.split_depth << ',' << std::setprecision(17)
                  << leaf.gamma_L << ',' << leaf.gamma_U << ','
                  << state.lp.terminal_valid << ',' << state.lp.optimal << ','
                  << state.lp.infeasible << ',' << state.lp.bound_available
                  << ',' << state.lp.lower_bound << ','
                  << csvField(outcome.native_status) << ',' << outcome.work
                  << ',' << elapsedTelemetry() << '\n';
        if (!state.lp_complete) {
            result.external_gini_tree_failure_reason = outcome.failure_reason == "none"
                ? "lp_relaxation_not_terminal_valid:" + leaf.id
                : outcome.failure_reason;
            return false;
        }
        if (state.lp.optimal) {
            std::string reason;
            if (!scheduler.mergeValidLowerBound(
                    leaf.id, state.lp.lower_bound,
                    "optimal_complete_lp_relaxation", &reason)) {
                result.external_gini_tree_failure_reason =
                    "paper_lp_bound_merge_failed:" + reason;
                return false;
            }
        }
        events << elapsedTelemetry() << ",lp_complete," << leaf.id << ','
               << leaf.gamma_L << ',' << leaf.gamma_U << ','
               << (state.lp.infeasible ? "infeasible" : "optimal") << ','
               << scheduler.globalLowerBound() << ',' << verified_ub << ','
               << csvField("complete_lp_relaxation") << '\n';
        const ControllingLeaf* traced_leaf = scheduler.findLeaf(leaf.id);
        const double traced_bound = traced_leaf
            ? traced_leaf->lower_bound : leaf.lower_bound;
        writeGlobalTrace(
            processElapsedSeconds(options), elapsedTelemetry(),
            "parent_lp_completion", leaf.id, traced_bound,
            otherRelevantMinimum(leaf.id),
            state.lp.infeasible
                ? "complete_parent_lp_infeasible"
                : "complete_parent_lp_optimal");
        return true;
    };

    auto solveSpeculativeLp = [&](const ControllingLeaf& leaf,
                                  PaperLeafRuntime& state,
                                  const std::string& event_source) -> bool {
        if (state.lp_complete &&
            state.lp_incumbent_epoch == incumbent_epoch) return true;
        if (!ensureArtifact(leaf, state)) return false;
        const double remaining = globalDeadlineRemaining();
        if (remaining <= 0.0) {
            stopAtDeadline();
            return false;
        }
        FixedIntervalMipRequest request;
        request.interval_mip_policy =
            options.external_gini_interval_mip_policy;
        request.solve_kind = FixedIntervalSolveKind::PaperLpRelaxation;
        request.leaf_id = leaf.id;
        request.gamma_L = leaf.gamma_L;
        request.gamma_U = leaf.gamma_U;
        request.verified_cutoff = verified_ub;
        request.global_deadline_remaining_seconds = remaining;
        request.new_leaf = true;
        request.warm_start_enabled = false;
        request.canonical_model_path = state.artifact.path;
        request.canonical_model_fingerprint = state.artifact.sha256;
        request.canonical_model_scope = state.artifact.model_scope;
        request.canonical_row_signature = state.artifact.row_signature;
        request.native_log_path = artifact_dir / "native_logs" /
            (leaf.id + "_lp.gurobi.log");
        request.incremental_model_reuse_enabled = incremental_model_reuse;
        request.retain_model_after_solve = incremental_model_reuse;
        request.capture_lp_primal_dual_evidence = round49_active;
        const FixedIntervalMipOutcome outcome = solveBudgeted(request);
        optimize << leaf.id << ",LP," << csvField(outcome.native_status)
                 << ',' << outcome.optimize_return_code << ',' << remaining
                 << ',' << outcome.solver_runtime_seconds << ','
                 << outcome.work << ',' << outcome.nodes << ','
                 << outcome.simplex_iterations << ','
                 << outcome.barrier_iterations << ',' << outcome.memory_gb
                 << ',' << request.canonical_model_fingerprint << ','
                 << outcome.in_memory_model_reused << ','
                 << outcome.integer_domain_restored << ','
                 << csvField(outcome.basis_reuse_status) << ','
                 << csvField(outcome.native_log_path) << '\n';
        if (outcome.interrupted) {
            stopAtDeadline();
            return false;
        }
        state.lp.terminal_valid = outcome.lp_terminal_valid &&
            outcome.exact_zero_gap_roundtrip &&
            outcome.model_fingerprint_matches_request &&
            outcome.feasibility_consistency_gate;
        state.lp.optimal = outcome.optimal;
        state.lp.infeasible = outcome.infeasible;
        state.lp.bound_available = outcome.native_bound_available;
        state.lp.lower_bound = outcome.native_bound;
        copyLpPrimalDualEvidence(outcome, state.lp);
        state.lp_complete = state.lp.terminal_valid;
        state.lp_incumbent_epoch =
            state.lp_complete ? incumbent_epoch : -1;
        state.round43_lp_g_available = outcome.lp_g_value_available;
        state.round43_lp_g = outcome.lp_g_value;
        state.round43_lp_objective_available =
            outcome.lp_objective_value_available;
        state.round43_lp_objective = outcome.lp_objective_value;
        state.round43_lp_work = outcome.work;
        lp_ledger << leaf.id << ',' << csvField(leaf.parent_id) << ','
                  << leaf.split_depth << ',' << leaf.gamma_L << ','
                  << leaf.gamma_U << ',' << state.lp.terminal_valid << ','
                  << state.lp.optimal << ',' << state.lp.infeasible << ','
                  << state.lp.bound_available << ',' << state.lp.lower_bound
                  << ',' << csvField(outcome.native_status) << ','
                  << outcome.work << ',' << elapsedTelemetry() << '\n';
        writeGlobalTrace(
            processElapsedSeconds(options), elapsedTelemetry(),
            "child_lp_completion", leaf.id,
            state.lp.infeasible
                ? std::numeric_limits<double>::infinity()
                : state.lp.lower_bound,
            scheduler.globalLowerBound(), event_source);
        if (!state.lp_complete) {
            result.external_gini_tree_failure_reason =
                outcome.failure_reason == "none"
                    ? "round43_lookahead_lp_not_terminal_valid:" + leaf.id
                    : outcome.failure_reason;
            return false;
        }
        return true;
    };

    if (round44_active && !hard_failure && !global_deadline_stop) {
        ControllingLeaf root_lp_leaf;
        root_lp_leaf.id = "R44_ROOT_LP";
        root_lp_leaf.gamma_L = root_gamma_L;
        root_lp_leaf.gamma_U = root_gamma_U;
        root_lp_leaf.base_lower_bound = root_gamma_L;
        root_lp_leaf.lower_bound = root_gamma_L;
        root_lp_leaf.cutoff = verified_ub;
        PaperLeafRuntime& root_lp_state = runtime[root_lp_leaf.id];
        if (!solveSpeculativeLp(
                root_lp_leaf, root_lp_state,
                "round44_complete_root_lp_launch_normalization")) {
            if (!global_deadline_stop) hard_failure = true;
        } else if (root_lp_state.lp.infeasible) {
            round44_root_lower_bound_launch = verified_ub;
        } else if (root_lp_state.lp.optimal &&
                   root_lp_state.lp.bound_available) {
            round44_root_lower_bound_launch = root_lp_state.lp.lower_bound;
        } else {
            hard_failure = true;
            result.external_gini_tree_failure_reason =
                "round44_root_lp_not_complete_optimal_or_infeasible";
        }
        backend->discardLeaf(root_lp_leaf.id);
        runtime.erase(root_lp_leaf.id);
    }

    enum class C6TargetDisposition {
        Requeued,
        Closed,
        Deadline,
        Failed
    };
    auto runC6NativeTarget = [&](
            const ControllingLeaf& bounded,
            PaperLeafRuntime& state,
            double target,
            const std::string& target_kind,
            const std::string& event_source) {
        if (!std::isfinite(target) ||
            target <= bounded.lower_bound +
                scheduler.certificateTolerance()) {
            result.external_gini_tree_failure_reason =
                "c6_invalid_nonincreasing_native_target:" + bounded.id;
            return C6TargetDisposition::Failed;
        }
        const double remaining = globalDeadlineRemaining();
        if (remaining <= 0.0) {
            stopAtDeadline();
            return C6TargetDisposition::Deadline;
        }
        ++state.c6_native_phase_count;
        const int phase_index = state.c6_native_phase_count;
        if (target_kind == "next_leaf") {
            ++result.external_gini_tree_next_leaf_target_phase_count;
            ++result.external_gini_tree_child_lookahead_avoided_count;
        } else {
            ++result.external_gini_tree_child_bound_target_phase_count;
        }
        FixedIntervalMipRequest request;
        request.interval_mip_policy =
            options.external_gini_interval_mip_policy;
        request.solve_kind =
            FixedIntervalSolveKind::PaperPartialBoundTargetMip;
        request.leaf_id = bounded.id;
        request.gamma_L = bounded.gamma_L;
        request.gamma_U = bounded.gamma_U;
        request.verified_cutoff = verified_ub;
        request.global_deadline_remaining_seconds = remaining;
        const bool round44_verified_start = round44_active &&
            adaptive_mip_starts == "verified";
        Verification round44_start_verification;
        bool round44_start_interval_member = false;
        if (round44_verified_start) {
            round44_start_verification = options.round92_handling_activation
                ? round92AdmitWitness(instance, best_routes, options.lambda,
                                        verified_ub)
                : verifySolution(instance, best_routes, options.lambda);
            round44_start_interval_member = verifiedMipStartInInterval(
                round44_start_verification.G,
                {bounded.gamma_L, bounded.gamma_U},
                std::fabs(bounded.gamma_U - root_gamma_U) <=
                    scheduler.certificateTolerance(),
                scheduler.certificateTolerance());
            // Starts are mapped only on a freshly loaded model; no internal
            // native tree or undocumented start state is transferred.
            backend->discardLeaf(bounded.id);
        }
        request.new_leaf = round44_verified_start;
        request.warm_start_enabled = round44_verified_start &&
            round44_start_verification.original_solution_feasible &&
            round44_start_verification.original_objective_recomputed &&
            round44_start_interval_member;
        if (request.warm_start_enabled) {
            request.verified_start_routes = best_routes;
            request.verified_start_source =
                "round44_independently_verified_hga_pool";
        }
        request.canonical_model_path = state.artifact.path;
        request.canonical_model_fingerprint = state.artifact.sha256;
        request.canonical_model_scope = state.artifact.model_scope;
        request.canonical_row_signature = state.artifact.row_signature;
        request.native_log_path = artifact_dir / "native_logs" /
            (bounded.id + "_c6_" + std::to_string(phase_index) + "_" +
             target_kind + "_target_mip.gurobi.log");
        request.incremental_model_reuse_enabled = true;
        request.retain_model_after_solve = true;
        request.native_bound_target_enabled = true;
        request.native_bound_target = target;
        request.round174_trace_target = observe_parent;
        request.round174_shadow_target = observe_parent && target_kind == "child_disjunction" &&
            options.round174_am_parent == "e" &&
            isSchedulableRelevant(bounded) && otherRelevantBounds(bounded.id).empty();
        request.native_bound_target_tolerance =
            scheduler.certificateTolerance();
        request.capture_native_bound_events = true;
        configureRound60CandidateRequest(request);
        const double process_launch = processElapsedSeconds(options);
        const double exact_launch = elapsedTelemetry();
        const double other_bound =
            otherRelevantMinimum(bounded.id);
        const FixedIntervalMipOutcome outcome = solveBudgeted(request);
        mergeRound60CandidateOutcome(outcome);
        if(outcome.round107_scoped&&outcome.round107_open_stop&&!outcome.attempted&&outcome.failure_reason=="none") {
            stopScopedOpen(outcome);return C6TargetDisposition::Deadline;
        }
        if (round44_active) {
            round44_start_ledger << bounded.id << ','
                << csvField(adaptive_mip_starts) << ','
                << (round44_verified_start ? 1 : 0) << ','
                << (request.warm_start_enabled ? 1 : 0) << ',';
            if (round44_verified_start)
                round44_start_ledger << round44_start_verification.G;
            round44_start_ledger << ',' << round44_start_interval_member << ','
                << (round44_verified_start &&
                    round44_start_verification.original_objective_recomputed)
                << ',' << csvField(outcome.warm_start_status) << ',';
            if (round44_verified_start)
                round44_start_ledger << round44_start_verification.objective;
            round44_start_ledger << ','
                << csvField(outcome.warm_start_status) << ',';
            if (outcome.incumbent_available)
                round44_start_ledger << outcome.incumbent_objective;
            round44_start_ledger << '\n';
        }
        optimize << bounded.id << ','
                 << (target_kind == "next_leaf"
                        ? "NEXT_LEAF_TARGET_MIP"
                        : "CHILD_BOUND_TARGET_MIP")
                 << ',' << csvField(outcome.native_status) << ','
                 << outcome.optimize_return_code << ',' << remaining << ','
                 << outcome.solver_runtime_seconds << ',' << outcome.work
                 << ',' << outcome.nodes << ',' << outcome.simplex_iterations
                 << ',' << outcome.barrier_iterations << ','
                 << outcome.memory_gb << ',' << request.canonical_model_fingerprint << ','
                 << outcome.in_memory_model_reused << ','
                 << outcome.integer_domain_restored << ','
                 << csvField(outcome.basis_reuse_status) << ','
                 << csvField(outcome.native_log_path) << '\n';
        for (const FixedIntervalNativeBoundEvent& native_event :
                outcome.native_bound_events) {
            if (!native_event.native_bound_available ||
                (!native_event.bound_improved &&
                 !native_event.target_reached)) {
                continue;
            }
            writeGlobalTrace(
                process_launch + outcome.round103_preparation_seconds + native_event.solver_runtime_seconds,
                exact_launch + outcome.round103_preparation_seconds + native_event.solver_runtime_seconds,
                native_event.target_reached
                    ? (target_kind == "next_leaf"
                        ? "next_leaf_native_bound_target"
                        : "child_native_bound_target")
                    : (native_event.processed_nodes <= 0.0
                        ? "native_root_processing_bound"
                        : "partial_native_mip_bound_improvement"),
                bounded.id,
                std::max(
                    bounded.lower_bound, native_event.native_bound),
                other_bound,
                "gurobi_cb_mip_objbnd_valid_native_bound");
        }
        const bool engineering_valid =
            outcome.attempted && outcome.available &&
            outcome.solver_finalization_reached &&
            outcome.model_fingerprint_matches_request &&
            outcome.exact_zero_gap_roundtrip &&
            outcome.feasibility_consistency_gate &&
            outcome.partial_bound_target_mip;
        if (!engineering_valid) {
            result.external_gini_tree_failure_reason =
                "c6_native_target_engineering_gate_failed:" +
                outcome.failure_reason;
            native_targets << phase_index << ',' << bounded.id << ','
                           << target_kind << ',' << bounded.lower_bound << ','
                           << target << ',' << other_bound << ','
                           << verified_ub << ",engineering_invalid,"
                           << csvField(outcome.native_status) << ','
                           << outcome.native_bound << ",0,0,0,"
                           << outcome.solver_runtime_seconds << ','
                           << outcome.work << ',' << outcome.nodes << ','
                           << csvField(event_source) << '\n';
            return C6TargetDisposition::Failed;
        }
        if (outcome.native_bound_available) {
            std::string reason;
            if (!scheduler.mergeValidLowerBound(
                    bounded.id, outcome.native_bound,
                    target_kind == "next_leaf"
                        ? "valid_next_leaf_target_native_bound"
                        : "valid_child_target_native_bound",
                    &reason)) {
                result.external_gini_tree_failure_reason =
                    "c6_native_target_bound_merge_failed:" + reason;
                return C6TargetDisposition::Failed;
            }
        }
        if (outcome.incumbent_available &&
            outcome.incumbent_independently_verified &&
            outcome.incumbent_objective < verified_ub - 1e-9) {
            verified_ub = outcome.incumbent_objective;
            ++incumbent_epoch;
            best_routes = outcome.incumbent_routes;
            std::string cutoff_reason;
            if (!scheduler.tightenVerifiedCutoff(
                    verified_ub, &cutoff_reason)) {
                result.external_gini_tree_failure_reason =
                    "c6_verified_cutoff_tightening_failed:" + cutoff_reason;
                return C6TargetDisposition::Failed;
            }
            writeGlobalTrace(
                processElapsedSeconds(options), elapsedTelemetry(),
                "incumbent_improvement", bounded.id,
                scheduler.findLeaf(bounded.id)
                    ? scheduler.findLeaf(bounded.id)->lower_bound
                    : bounded.lower_bound,
                otherRelevantMinimum(bounded.id),
                "independently_verified_c6_partial_mip_incumbent");
        }
        mergeRound97Archive(bounded.id);
        if(nativeOptimalPhysicalGapOpen(outcome,scheduler.certificateTolerance())) {
            result.notes.push_back("native_optimal_physical_gap_open");
            native_targets<<phase_index<<','<<bounded.id<<','<<target_kind<<','
                <<bounded.lower_bound<<','<<target<<','<<other_bound<<','<<verified_ub
                <<",qualified_physical_gap_open,"<<csvField(outcome.native_status)<<','
                <<outcome.native_bound<<",0,0,0,"<<outcome.solver_runtime_seconds<<','
                <<outcome.work<<','<<outcome.nodes<<','<<csvField(event_source)<<'\n';
            return C6TargetDisposition::Deadline; // Whole algorithm open, no deadline claim.
        }
        if (outcome.optimal || outcome.infeasible) {
            std::string reason;
            const ControllingLeafStatus close_status =
                outcome.infeasible
                    ? ControllingLeafStatus::Empty
                    : ControllingLeafStatus::Closed;
            if (!scheduler.setStatus(
                    bounded.id, close_status,
                    outcome.infeasible
                        ? "c6_native_target_phase_infeasible"
                        : "c6_native_target_phase_optimal",
                    &reason)) {
                result.external_gini_tree_failure_reason =
                    "c6_native_target_closure_failed:" + reason;
                return C6TargetDisposition::Failed;
            }
            backend->discardLeaf(bounded.id);
            for (const ControllingLeaf& child :
                    state.c6_cached_children) {
                backend->discardLeaf(child.id);
            }
            native_targets << phase_index << ',' << bounded.id << ','
                           << target_kind << ',' << bounded.lower_bound << ','
                           << target << ',' << other_bound << ','
                           << verified_ub << ",exact_closure,"
                           << csvField(outcome.native_status) << ','
                           << outcome.native_bound << ','
                           << outcome.native_bound_target_reached
                           << ",1,0," << outcome.solver_runtime_seconds << ','
                           << outcome.work << ',' << outcome.nodes << ','
                           << csvField(event_source) << '\n';
            writeGlobalTrace(
                processElapsedSeconds(options), elapsedTelemetry(),
                outcome.infeasible
                    ? "infeasible_closure"
                    : "terminal_mip_closure",
                bounded.id, std::numeric_limits<double>::infinity(),
                scheduler.globalLowerBound(),
                "c6_native_target_phase_exact_closure");
            return C6TargetDisposition::Closed;
        }
        if (outcome.round62_external_termination_requested) {
            round62_stopped=true;
            return C6TargetDisposition::Deadline; // stop whole lifecycle, no deadline flag or requeue
        }
        if (outcome.native_bound_target_reached &&
            outcome.native_bound_target_termination_requested &&
            outcome.native_bound_available &&
            outcome.native_bound +
                scheduler.certificateTolerance() >= target) {
            if (target_kind == "next_leaf") {
                ++result.external_gini_tree_next_leaf_target_reached_count;
                state.c6_frontier_milestone_reached = true;
                state.milestones.earned(target,bounded.lower_bound,outcome.native_bound);
            } else {
                ++result.external_gini_tree_child_bound_target_reached_count;
                ++result.external_gini_tree_forced_split_avoided_count;
            }
            ++result.external_gini_tree_native_requeue_count;
            const ControllingLeaf* strengthened =
                scheduler.findLeaf(bounded.id);
            native_targets << phase_index << ',' << bounded.id << ','
                           << target_kind << ',' << bounded.lower_bound << ','
                           << target << ',' << other_bound << ','
                           << verified_ub << ",target_reached_requeue,"
                           << csvField(outcome.native_status) << ','
                           << outcome.native_bound << ",1,0,1,"
                           << outcome.solver_runtime_seconds << ','
                           << outcome.work << ',' << outcome.nodes << ','
                           << csvField(event_source) << '\n';
            events << elapsedTelemetry()
                   << ",native_bound_target_reached," << bounded.id << ','
                   << bounded.gamma_L << ',' << bounded.gamma_U << ",open,"
                   << scheduler.globalLowerBound() << ',' << verified_ub << ','
                   << csvField(event_source) << '\n';
            writeGlobalTrace(
                processElapsedSeconds(options), elapsedTelemetry(),
                target_kind == "next_leaf"
                    ? "next_leaf_native_bound_target"
                    : "child_native_bound_target",
                bounded.id,
                strengthened ? strengthened->lower_bound
                             : outcome.native_bound,
                otherRelevantMinimum(bounded.id),
                event_source);
            return C6TargetDisposition::Requeued;
        }
        if (outcome.interrupted) {
            native_targets << phase_index << ',' << bounded.id << ','
                           << target_kind << ',' << bounded.lower_bound << ','
                           << target << ',' << other_bound << ','
                           << verified_ub << (outcome.round107_open_stop ? ",scoped_open_stop," : ",deadline_open,")
                           << csvField(outcome.native_status) << ','
                           << outcome.native_bound << ",0,0,0,"
                           << outcome.solver_runtime_seconds << ','
                           << outcome.work << ',' << outcome.nodes << ','
                           << csvField(event_source) << '\n';
            if (outcome.round107_open_stop) stopScopedOpen(outcome); else stopAtDeadline();
            return C6TargetDisposition::Deadline;
        }
        result.external_gini_tree_failure_reason =
            "c6_native_target_status_invalid:" + outcome.native_status;
        return C6TargetDisposition::Failed;
    };

    PilotWeakestGiniCellSelection round37_pilot_selection;
    bool round37_pilot_prefinement_pending = false;
    if (round37_pilot_prefine && !hard_failure) {
        std::vector<PilotGiniCellAssessment> assessments;
        assessments.reserve(initial.size());
        for (std::size_t index = 0;
             index < initial.size() && !hard_failure; ++index) {
            const std::string leaf_id = "L" + std::to_string(index);
            const ControllingLeaf* leaf_ptr = scheduler.findLeaf(leaf_id);
            if (!leaf_ptr) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round37_pilot_initial_leaf_missing:" + leaf_id;
                break;
            }
            const ControllingLeaf leaf = *leaf_ptr;
            PaperLeafRuntime& state = runtime[leaf_id];
            if (!solveLp(leaf, state)) {
                if (!global_deadline_stop) hard_failure = true;
                break;
            }
            ++result.round37_pilot_initial_lp_count;
            if (state.lp.infeasible) {
                std::string reason;
                if (!scheduler.setStatus(
                        leaf_id, ControllingLeafStatus::Empty,
                        "round37_pilot_complete_initial_lp_infeasible",
                        &reason)) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round37_pilot_infeasible_closure_failed:" + reason;
                    break;
                }
                backend->discardLeaf(leaf_id);
                writeGlobalTrace(
                    processElapsedSeconds(options), elapsedTelemetry(),
                    "infeasible_closure", leaf_id,
                    std::numeric_limits<double>::infinity(),
                    scheduler.globalLowerBound(),
                    "round37_pilot_complete_initial_lp_infeasible");
            }
        }
        result.round37_pilot_all_initial_lps_complete =
            !hard_failure && !global_deadline_stop &&
            result.round37_pilot_initial_lp_count ==
                static_cast<long long>(initial.size());
        if (result.round37_pilot_all_initial_lps_complete) {
            for (std::size_t index = 0; index < initial.size(); ++index) {
                const std::string leaf_id = "L" + std::to_string(index);
                const ControllingLeaf* leaf = scheduler.findLeaf(leaf_id);
                const PaperLeafRuntime& state = runtime[leaf_id];
                PilotGiniCellAssessment assessment;
                assessment.leaf_id = leaf_id;
                assessment.interval = initial[index];
                assessment.structurally_open = leaf &&
                    (leaf->status == ControllingLeafStatus::Open ||
                     leaf->status == ControllingLeafStatus::Invalid) &&
                    !leaf->parent_replaced;
                assessment.lp_complete = state.lp_complete;
                assessment.lp_optimal = state.lp.optimal;
                assessment.lp_bound_available = state.lp.bound_available;
                assessment.lp_lower_bound = state.lp.lower_bound;
                assessment.verified_cutoff = verified_ub;
                assessments.push_back(assessment);
            }
            round37_pilot_selection = selectPilotWeakestGiniCell(
                assessments, scheduler.certificateTolerance());
            result.round37_pilot_eligible_cell_count =
                round37_pilot_selection.eligible_cell_count;
            if (round37_pilot_selection.valid) {
                result.round37_pilot_weakest_leaf_id =
                    round37_pilot_selection.leaf_id;
                result.round37_pilot_weakest_lower_bound =
                    round37_pilot_selection.lp_lower_bound;
                result.round37_pilot_weakest_gamma_L =
                    round37_pilot_selection.interval.lower;
                result.round37_pilot_weakest_gamma_U =
                    round37_pilot_selection.interval.upper;
                round37_pilot_prefinement_pending = true;
                events << elapsedTelemetry() << ",round37_pilot_selection,"
                       << round37_pilot_selection.leaf_id << ','
                       << round37_pilot_selection.interval.lower << ','
                       << round37_pilot_selection.interval.upper << ",open,"
                       << scheduler.globalLowerBound() << ',' << verified_ub
                       << ',' << csvField(round37_pilot_selection.reason)
                       << '\n';
                writeGlobalTrace(
                    processElapsedSeconds(options), elapsedTelemetry(),
                    "round37_pilot_selection",
                    round37_pilot_selection.leaf_id,
                    round37_pilot_selection.lp_lower_bound,
                    otherRelevantMinimum(round37_pilot_selection.leaf_id),
                    round37_pilot_selection.reason);
            }
        }
    }

    if (round128_requires_chain) runtime.try_emplace("L0");
    while (!hard_failure && !global_deadline_stop &&
           (!scheduler.everyRelevantLeafClosed() ||
            (round128_requires_chain && !runtime.at("L0").terminal_mip_started))) {
        if (round62_passive) {
            const auto d=evaluateRound62Passive(round62_snapshot("",""));
            if (round62_stopped || (round62_cert && d.certified)) {
                round62_stopped=true;
                break;
            }
        }
        if (!first_tree_event_recorded) {
            recordProcessPhase(
                options, "first_external_tree_event", "start",
                "scheduler_select_next");
            first_tree_event_recorded = true;
        }
        if (globalDeadlineRemaining() <= 0.0) {
            stopAtDeadline();
            break;
        }
        if(round154Enabled()){
            const auto proof=round154ProofLedger(scheduler,!native_evidence||native_evidence->proofUsable());
            if(proof.everyRelevantLeafClosed()&&proof.globalLowerBound()>=verified_ub-scheduler.certificateTolerance()){
                round154().stopped=true;break;
            }
        }
        const double global_before = scheduler.globalLowerBound();
        ControllingLeafSelection selection =
            build175.building ? ControllingLeafSelection{} : scheduler.selectNextByBoundOnly();
        if (build175.building) {
            selection.selected_leaf_id=build175.next(scheduler);
            selection.available=!selection.selected_leaf_id.empty();
            if (!selection.available) {
                build175.building=false;
                parent_trace<<"{\"event\":\"partition_frozen\",\"process_s\":"<<processElapsedSeconds(options)
                            <<",\"U\":"<<verified_ub;
                writeRound174Cover(parent_trace,scheduler);
                parent_trace<<"}\n"<<std::flush;
                continue;
            }
        }
        if (round128_requires_chain && !selection.available &&
            !runtime.at("L0").terminal_mip_started) {
            // A numerical relevance threshold cannot waive MD-R's paid chain.
            selection.available = true;
            selection.selected_leaf_id = "L0";
        }
        if (!selection.available) {
            // A terminal-ready leaf is deliberately removed from the normal
            // C6 queue while its exact sibling progresses.  If no selectable
            // work remains, deterministically requeue one such leaf.  This is
            // the fail-closed path for a singleton whose sibling was pruned,
            // closed, or otherwise ceased to be live.
            const ControllingLeaf* pending = nullptr;
            if (round42_sibling_coalescing) {
                for (const ControllingLeaf& leaf : scheduler.leaves()) {
                    if (leaf.status != ControllingLeafStatus::TerminalReady ||
                        leaf.parent_replaced ||
                        leaf.lower_bound >= leaf.cutoff -
                            scheduler.certificateTolerance()) {
                        continue;
                    }
                    if (!pending || leaf.id < pending->id) pending = &leaf;
                }
            }
            if (pending) {
                const std::string pending_id = pending->id;
                const double pending_lower = pending->gamma_L;
                const double pending_upper = pending->gamma_U;
                std::string reason;
                if (!scheduler.setStatus(
                        pending_id, ControllingLeafStatus::Open, "", &reason)) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round42_terminal_ready_requeue_failed:" + reason;
                    break;
                }
                events << elapsedTelemetry()
                       << ",round42_terminal_ready_requeue," << pending_id
                       << ',' << pending_lower << ',' << pending_upper
                       << ",open," << scheduler.globalLowerBound() << ','
                       << verified_ub << ','
                       << csvField("sibling_no_longer_selectable_fail_closed")
                       << '\n';
                continue;
            }
            break;
        }
        const ControllingLeaf* selected_ptr =
            scheduler.findLeaf(selection.selected_leaf_id);
        if (!selected_ptr) {
            hard_failure = true;
            result.external_gini_tree_failure_reason = "paper_selected_leaf_missing";
            break;
        }
        const ControllingLeaf selected = *selected_ptr;
        PaperLeafRuntime& selected_state = runtime[selected.id];
        traceChoice("select", selected, selected_state);
        // A tighter cutoff always invalidates native models and cached LP evidence.
        // Three rechecked primal points may justify going directly to the full MIP.
        bool skip_epoch_lp=false;
        if (r175::research().epoch_reuse && selected_state.artifact_ready &&
            selected_state.artifact_incumbent_epoch+1==incumbent_epoch &&
            selected_state.c6_children_ready && selected_state.c6_cached_children.size()==2 &&
            otherRelevantBounds(selected.id).empty() && native_evidence && native_evidence->proofUsable()) {
            const auto started175=PaperClock::now();
            const auto children175=selected_state.c6_cached_children;
            std::array<ControllingLeaf,3> cells={selected,children175[0],children175[1]};
            std::array<PaidIntervalLp,3> paid;
            std::array<std::filesystem::path,3> paths;
            std::array<std::string,3> digests;
            std::array<r175::FeasiblePoint,3> tests{};
            bool trusted=true;
            for (int j=0;j<3 && trusted;++j) {
                const auto& cell=cells[j];
                const auto it=runtime.find(cell.id);
                if (it==runtime.end()) {trusted=false; break;}
                const auto& state=it->second;
                paid[j]=state.paid_lp;
                paths[j]=r175::vectorPath(state.artifact.path);
                digests[j]=state.primal_digest;
                const auto local=native_evidence->localBound(paid[j].call,paid[j].raw);
                trusted=paid[j].cutoff>verified_ub && state.artifact_ready && state.lp_complete &&
                    state.lp_incumbent_epoch==incumbent_epoch-1 &&
                    state.artifact_incumbent_epoch==incumbent_epoch-1 &&
                    currentPaidLp(paid[j],cell.id,cell.gamma_L,cell.gamma_U,paid[0].cutoff,
                        incumbent_epoch-1,state.artifact_generation,state.artifact.sha256) &&
                    state.lp_gamma_L==cell.gamma_L && state.lp_gamma_U==cell.gamma_U &&
                    state.artifact.gamma_L==cell.gamma_L && state.artifact.gamma_U==cell.gamma_U &&
                    state.lp.lower_bound==paid[j].qualified &&
                    state.lp_artifact_sha256==paid[j].model_sha && local.available &&
                    local.value==paid[j].qualified && fileSha256(state.artifact.path)==paid[j].model_sha;
            }
            double unused=0;
            trusted=trusted && paidCoverFloor(paid[0],paid[1],paid[2],selected.lower_bound,unused);
            if (trusted) {
                for (int j=0;j<3;++j) {
                    auto& state=runtime.at(cells[j].id);
                    if (!ensureArtifact(cells[j],state)) {
                        if (!global_deadline_stop) hard_failure=true;
                        break;
                    }
                    if (state.artifact_incumbent_epoch!=incumbent_epoch ||
                        state.artifact.gamma_L!=paid[j].lower || state.artifact.gamma_U!=paid[j].upper ||
                        fileSha256(state.artifact.path)!=state.artifact.sha256) break;
                    tests[j]=r175::replay(state.artifact.path,paths[j],digests[j],paid[j].raw,
                                          scheduler.certificateTolerance());
                    parent_trace<<"{\"event\":\"primal_check\",\"leaf\":"<<std::quoted(cells[j].id)
                        <<",\"epoch\":"<<incumbent_epoch<<",\"c\":"<<verified_ub
                        <<",\"process_s\":"<<processElapsedSeconds(options)<<",\"old_call\":"<<paid[j].call
                        <<",\"point_sha\":"<<std::quoted(digests[j])<<",\"new_sha\":"<<std::quoted(state.artifact.sha256)
                        <<",\"new_file\":"<<std::quoted(state.artifact.path.filename().string())
                        <<",\"ok\":"<<tests[j].ok<<",\"residual\":"<<tests[j].residual
                        <<",\"objective\":"<<tests[j].objective<<",\"rows\":"<<tests[j].rows
                        <<",\"columns\":"<<tests[j].columns<<"}\n"<<std::flush;
                }
                if (hard_failure || global_deadline_stop) break;
                skip_epoch_lp=r175::noGain(tests,selected.lower_bound,scheduler.certificateTolerance());
            }
            parent_trace<<"{\"event\":\"epoch_check\",\"leaf\":"<<std::quoted(selected.id)
                <<",\"process_s\":"<<processElapsedSeconds(options)<<",\"trusted\":"<<trusted
                <<",\"b\":"<<selected.lower_bound<<",\"skip\":"<<skip_epoch_lp
                <<",\"seconds\":"<<std::chrono::duration<double>(PaperClock::now()-started175).count()<<"}\n"<<std::flush;
        }
        if (!skip_epoch_lp && !solveLp(selected, selected_state)) {
            if (!global_deadline_stop) hard_failure = true;
            break;
        }
        if(round154Enabled()){
            const auto proof=round154ProofLedger(scheduler,!native_evidence||native_evidence->proofUsable());
            if(proof.everyRelevantLeafClosed()&&proof.globalLowerBound()>=verified_ub-scheduler.certificateTolerance()){
                round154().stopped=true;break;
            }
        }
        if (selected_state.lp.infeasible) {
            if (round127Md()) {
                hard_failure=true;
                result.external_gini_tree_failure_reason="round127_md_root_lp_infeasible_despite_own_Start";
                break;
            }
            std::string reason;
            if (!scheduler.setStatus(selected.id, ControllingLeafStatus::Empty,
                    "complete_parent_lp_infeasible", &reason)) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "paper_lp_infeasible_closure_failed:" + reason;
            }
            if (incremental_model_reuse) backend->discardLeaf(selected.id);
            writeGlobalTrace(
                processElapsedSeconds(options), elapsedTelemetry(),
                "infeasible_closure", selected.id,
                std::numeric_limits<double>::infinity(),
                scheduler.globalLowerBound(),
                "complete_parent_lp_infeasible");
            continue;
        }

        const ControllingLeaf* bounded_ptr = scheduler.findLeaf(selected.id);
        if (!bounded_ptr) {
            hard_failure = true;
            result.external_gini_tree_failure_reason =
                "paper_parent_missing_after_lp";
            break;
        }
        const ControllingLeaf bounded = *bounded_ptr;
        if (!round127Md() && incremental_model_reuse &&
            bounded.lower_bound >=
                bounded.cutoff - scheduler.certificateTolerance()) {
            std::string reason;
            if (!scheduler.setStatus(
                    bounded.id, ControllingLeafStatus::Fathomed,
                    "complete_lp_bound_cannot_improve_verified_incumbent",
                    &reason)) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round29_c4_lp_fathom_failed:" + reason;
                break;
            }
            ++result.external_gini_tree_lp_pruned_leaf_count;
            backend->discardLeaf(bounded.id);
            events << elapsedTelemetry() << ",lp_bound_prune," << bounded.id
                   << ',' << bounded.gamma_L << ',' << bounded.gamma_U
                   << ",fathomed," << scheduler.globalLowerBound() << ','
                   << verified_ub << ','
                   << csvField(
                          "complete_lp_bound_ge_verified_cutoff_minus_tolerance")
                   << '\n';
            writeGlobalTrace(
                processElapsedSeconds(options), elapsedTelemetry(),
                "lp_cutoff_pruning", bounded.id,
                std::numeric_limits<double>::infinity(),
                scheduler.globalLowerBound(),
                "complete_lp_bound_vs_verified_incumbent");
            continue;
        }
        if (round44_active) {
            const double tolerance = scheduler.certificateTolerance();
            const GiniIntervalGeometry parent_geometry{
                bounded.gamma_L, bounded.gamma_U};

            std::vector<FrontierBoundEntry> open_frontier;
            for (const ControllingLeaf& leaf : scheduler.leaves()) {
                if (leaf.id == bounded.id || isSchedulableRelevant(leaf)) {
                    open_frontier.push_back({
                        leaf.id, leaf.id == bounded.id
                            ? bounded.lower_bound : leaf.lower_bound, true});
                }
            }
            const NextFrontierTarget frontier = computeNextFrontierTarget(
                bounded.id, bounded.lower_bound, open_frontier,
                verified_ub, tolerance);
            round44_frontier_ledger << bounded.id << ','
                << csvField(bounded.parent_id) << ',' << bounded.split_depth
                << ',' << bounded.gamma_L << ',' << bounded.gamma_U << ','
                << bounded.lower_bound << ','
                << frontier.current_global_lower_bound << ','
                << frontier.frontier_multiplicity << ','
                << frontier.next_distinct_available << ',';
            if (frontier.next_distinct_available)
                round44_frontier_ledger << frontier.next_distinct_bound;
            round44_frontier_ledger << ',' << frontier.cutoff_target << ','
                << frontier.target << ',' << csvField(frontier.source) << ','
                << frontier.already_met << ',' << csvField(frontier.reason)
                << '\n';
            if (!frontier.valid) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round44_frontier_target_invalid:" + bounded.id + ":" +
                    frontier.reason;
                break;
            }
            if (!round44_atlas &&
                adaptive_timing_family != "no-adaptive") {
                const C6FrontierDecision old_frontier =
                    evaluateC6FrontierDecision(
                        bounded.lower_bound,
                        otherRelevantBounds(bounded.id), tolerance,
                        selected_state.c6_frontier_milestone_reached);
                if (!old_frontier.valid) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round44_old_c6_frontier_invalid:" + bounded.id +
                        ":" + old_frontier.reason;
                    break;
                }
                if (old_frontier.requeue_without_native) {
                    ++result.external_gini_tree_parent_lp_requeue_count;
                    round44_old_c6_ledger << bounded.id
                        << ",0,0,0,,,0,"
                        << csvField("frontier-requeue:" +
                                    old_frontier.reason) << '\n';
                    events << elapsedTelemetry()
                        << ",round44_c6_frontier_requeue," << bounded.id
                        << ',' << bounded.gamma_L << ',' << bounded.gamma_U
                        << ",open," << scheduler.globalLowerBound() << ','
                        << verified_ub << ',' << csvField(old_frontier.reason)
                        << '\n';
                    continue;
                }
                if (old_frontier.run_native_target) {
                    round44_old_c6_ledger << bounded.id
                        << ",0,1,0," << old_frontier.native_bound_target
                        << ",,0," << csvField("frontier-native-target:" +
                                               old_frontier.reason) << '\n';
                    const C6TargetDisposition disposition =
                        runC6NativeTarget(
                            bounded, selected_state,
                            old_frontier.native_bound_target, "next_leaf",
                            "round44_unchanged_c6_next_frontier_target");
                    if (disposition == C6TargetDisposition::Failed) {
                        hard_failure = true;
                        break;
                    }
                    if (disposition == C6TargetDisposition::Deadline) break;
                    continue;
                }
                if (!old_frontier.allow_child_lookahead) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round44_old_c6_frontier_no_action:" + bounded.id;
                    break;
                }
            }

            const auto d1_geometry = makeDyadicLookaheadPartition(
                parent_geometry, 1);
            if (d1_geometry.size() != 2 || !exactIntervalCoverage(
                    parent_geometry, d1_geometry, tolerance)) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round44_d1_geometry_invalid:" + bounded.id;
                break;
            }

            std::vector<std::string> speculative_ids;
            std::vector<GiniLookaheadBound> d1_profile;
            std::vector<GiniLookaheadBound> terminal_profile;
            std::vector<std::string> terminal_ids;
            std::vector<double> terminal_work;
            std::vector<PaperLpResult> old_c6_child_lp;
            auto solveRound44Cell = [&](const GiniIntervalGeometry& geometry,
                                        const std::string& cell_id,
                                        int cell_depth,
                                        bool refined_from_d1,
                                        GiniLookaheadBound& profile,
                                        double& work) {
                ControllingLeaf cell;
                cell.id = cell_id;
                cell.parent_id = bounded.id;
                cell.split_depth = bounded.split_depth + cell_depth;
                cell.gamma_L = geometry.lower;
                cell.gamma_U = geometry.upper;
                cell.base_lower_bound = bounded.lower_bound;
                cell.lower_bound = bounded.lower_bound;
                cell.lower_bound_sources = {
                    "round44_inherited_parent_lp_bound"};
                cell.cutoff = bounded.cutoff;
                PaperLeafRuntime& cell_state = runtime[cell.id];
                cell_state.round43_inherited_facets =
                    selected_state.round43_inherited_facets;
                if (!solveSpeculativeLp(
                        cell, cell_state,
                        "round44_complete_bound_driven_lookahead_lp")) {
                    return false;
                }
                profile.interval = geometry;
                profile.terminal_valid = cell_state.lp.terminal_valid;
                profile.optimal = cell_state.lp.optimal;
                profile.infeasible = cell_state.lp.infeasible;
                profile.bound_available = cell_state.lp.bound_available;
                profile.lower_bound = cell_state.lp.lower_bound;
                work = cell_state.round43_lp_work;
                speculative_ids.push_back(cell.id);
                round44_lookahead_ledger << bounded.id << ','
                    << csvField(bounded.parent_id) << ','
                    << bounded.split_depth << ',' << bounded.gamma_L << ','
                    << bounded.gamma_U << ',' << adaptive_initial_k0
                    << ',' << csvField(adaptive_lookahead)
                    << ',' << frontier.target << ',' << csvField(cell.id)
                    << ',' << cell.split_depth << ',' << cell.gamma_L << ','
                    << cell.gamma_U << ',' << profile.terminal_valid << ','
                    << profile.optimal << ',' << profile.infeasible << ','
                    << profile.bound_available << ',' << profile.lower_bound
                    << ',' << refined_from_d1 << ',' << work << ','
                    << elapsedTelemetry() << '\n';
                return true;
            };

            for (std::size_t index = 0; index < d1_geometry.size(); ++index) {
                GiniLookaheadBound profile;
                double work = 0.0;
                const std::string id = bounded.id + ".r44d1." +
                    std::to_string(index);
                if (!solveRound44Cell(
                        d1_geometry[index], id, 1, false, profile, work)) {
                    if (!global_deadline_stop) hard_failure = true;
                    break;
                }
                d1_profile.push_back(profile);
                const PaperLeafRuntime& state = runtime[id];
                old_c6_child_lp.push_back(state.lp);
            }
            if (hard_failure || global_deadline_stop) break;

            if (adaptive_lookahead == "fixed-d1") {
                terminal_profile = d1_profile;
                for (std::size_t index = 0; index < 2; ++index) {
                    terminal_ids.push_back(
                        bounded.id + ".r44d1." + std::to_string(index));
                    terminal_work.push_back(runtime[terminal_ids.back()].
                        round43_lp_work);
                }
            } else {
                for (std::size_t d1_index = 0; d1_index < 2; ++d1_index) {
                    bool refine =
                        adaptive_lookahead == "fixed-d2";
                    if (!refine) {
                        const FrontierLookaheadStop stop =
                            evaluateFrontierD2Stop(
                                d1_profile[d1_index], frontier.target,
                                1, 2, tolerance);
                        if (!stop.valid) {
                            hard_failure = true;
                            result.external_gini_tree_failure_reason =
                                "round44_frontier_d2_stop_invalid:" +
                                bounded.id + ":" + stop.reason;
                            break;
                        }
                        refine = stop.refine;
                    }
                    if (!refine) {
                        terminal_profile.push_back(d1_profile[d1_index]);
                        terminal_ids.push_back(
                            bounded.id + ".r44d1." +
                            std::to_string(d1_index));
                        terminal_work.push_back(runtime[terminal_ids.back()].
                            round43_lp_work);
                        continue;
                    }
                    const auto d2_geometry = makeDyadicLookaheadPartition(
                        d1_geometry[d1_index], 1);
                    if (d2_geometry.size() != 2 || !exactIntervalCoverage(
                            d1_geometry[d1_index], d2_geometry, tolerance)) {
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "round44_d2_geometry_invalid:" + bounded.id;
                        break;
                    }
                    for (std::size_t child = 0; child < 2; ++child) {
                        GiniLookaheadBound profile;
                        double work = 0.0;
                        const std::string id = bounded.id + ".r44d2." +
                            std::to_string(d1_index) + "." +
                            std::to_string(child);
                        if (!solveRound44Cell(
                                d2_geometry[child], id, 2, true,
                                profile, work)) {
                            if (!global_deadline_stop) hard_failure = true;
                            break;
                        }
                        terminal_profile.push_back(profile);
                        terminal_ids.push_back(id);
                        terminal_work.push_back(work);
                    }
                    if (hard_failure || global_deadline_stop) break;
                }
            }
            if (hard_failure || global_deadline_stop) break;
            std::vector<GiniIntervalGeometry> terminal_geometry;
            for (const GiniLookaheadBound& cell : terminal_profile)
                terminal_geometry.push_back(cell.interval);
            if (!exactIntervalCoverage(
                    parent_geometry, terminal_geometry, tolerance)) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round44_terminal_lookahead_coverage_invalid:" +
                    bounded.id;
                break;
            }

            GiniEnvelopeInput envelope_input;
            envelope_input.parent = parent_geometry;
            envelope_input.parent_lower_bound = selected_state.lp.lower_bound;
            envelope_input.verified_upper_bound = verified_ub;
            envelope_input.lookahead = terminal_profile;
            envelope_input.certificate_tolerance = tolerance;
            const GiniEnvelopeResult envelope =
                constructGiniLowerBoundEnvelope(envelope_input);
            if (!envelope.valid ||
                !selected_state.round43_lp_g_available ||
                !selected_state.round43_lp_objective_available) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round44_envelope_or_parent_solution_invalid:" +
                    bounded.id + ":" + envelope.status;
                break;
            }
            const EnvelopeFacetSelection facet_selection =
                selectEnvelopeFacets(
                    envelope.facets, adaptive_injection,
                    selected_state.round43_lp_g,
                    selected_state.round43_lp_objective, tolerance);
            if (!facet_selection.valid) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round44_facet_selection_invalid:" + bounded.id;
                break;
            }
            auto appendUniqueFacet = [&](std::vector<GiniEnvelopeFacet>& target,
                                         const GiniEnvelopeFacet& candidate) {
                const std::string signature =
                    canonicalEnvelopeFacetSignature(candidate);
                for (const GiniEnvelopeFacet& existing : target) {
                    if (canonicalEnvelopeFacetSignature(existing) == signature)
                        return false;
                }
                target.push_back(candidate);
                return true;
            };
            std::vector<GiniEnvelopeFacet> parent_facets =
                selected_state.round43_inherited_facets;
            for (const GiniEnvelopeFacet& facet : facet_selection.selected)
                appendUniqueFacet(parent_facets, facet);

            double strengthened_lower = selected_state.lp.lower_bound;
            if (!facet_selection.selected.empty()) {
                ControllingLeaf strengthened = bounded;
                strengthened.id = bounded.id + ".r44E";
                PaperLeafRuntime& strengthened_state = runtime[strengthened.id];
                strengthened_state.round43_inherited_facets = parent_facets;
                if (!solveSpeculativeLp(
                        strengthened, strengthened_state,
                        "round44_single_strengthened_parent_lp")) {
                    if (!global_deadline_stop) hard_failure = true;
                    break;
                }
                if (strengthened_state.lp.infeasible) {
                    std::string close_reason;
                    if (!scheduler.setStatus(
                            bounded.id, ControllingLeafStatus::Empty,
                            "round44_strengthened_parent_lp_infeasible",
                            &close_reason)) {
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "round44_strengthened_infeasible_close_failed:" +
                            close_reason;
                    }
                    backend->discardLeaf(strengthened.id);
                    runtime.erase(strengthened.id);
                    for (const std::string& id : speculative_ids) {
                        backend->discardLeaf(id);
                        runtime.erase(id);
                    }
                    if (hard_failure) break;
                    continue;
                }
                strengthened_lower = strengthened_state.lp.lower_bound;
                std::string merge_reason;
                if (!scheduler.mergeValidLowerBound(
                        bounded.id, strengthened_lower,
                        "round44_single_strengthened_parent_lp",
                        &merge_reason)) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round44_strengthened_bound_merge_failed:" +
                        merge_reason;
                    break;
                }
                backend->discardLeaf(strengthened.id);
                runtime.erase(strengthened.id);
            }

            FrontierTailScoresInput score_input;
            score_input.root = {root_gamma_L, root_gamma_U};
            score_input.current = parent_geometry;
            score_input.root_lower_bound = round44_root_lower_bound_launch;
            score_input.launch_upper_bound = proof_incumbent_launch;
            score_input.current_lower_bound = selected_state.lp.lower_bound;
            score_input.strengthened_lower_bound = strengthened_lower;
            score_input.frontier_target = frontier.target;
            score_input.V_local = envelope.V_local;
            score_input.V_envelope = envelope.V_envelope;
            score_input.V_residual = envelope.V_residual;
            score_input.terminal_lookahead = terminal_profile;
            score_input.certificate_tolerance = tolerance;
            const FrontierTailScores scores =
                evaluateFrontierTailScores(score_input);
            if (!scores.valid) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round44_score_invalid:" + bounded.id + ":" +
                    scores.reason;
                break;
            }

            const C6CurrentSplitDecision old_c6 =
                evaluateC6CurrentSplitDecision(
                    bounded.lower_bound, verified_ub,
                    old_c6_child_lp[0], old_c6_child_lp[1],
                    kRound31C6NormalizedSplitThreshold, tolerance);
            if (!old_c6.valid) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round44_old_c6_action_invalid:" + bounded.id + ":" +
                    old_c6.reason;
                break;
            }
            round44_old_c6_ledger << bounded.id << ','
                << old_c6.split_immediately << ','
                << old_c6.run_child_bound_target << ','
                << old_c6.launch_exact_closure << ',';
            if (old_c6.run_child_bound_target)
                round44_old_c6_ledger << old_c6.child_bound_target;
            round44_old_c6_ledger << ',' << old_c6.post_split_lower_bound
                << ',' << old_c6.normalized_disjunction_gain << ','
                << csvField(old_c6.reason) << '\n';

            auto childLower = [](const PaperLpResult& child) {
                return child.infeasible
                    ? std::numeric_limits<double>::infinity()
                    : child.lower_bound;
            };
            const GammaSumResult gamma = evaluateGammaSum({
                parent_geometry, d1_geometry[0], d1_geometry[1],
                strengthened_lower, childLower(old_c6_child_lp[0]),
                childLower(old_c6_child_lp[1]), frontier.target,
                scores.M0, tolerance});
            if (!gamma.valid) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round45_gamma_sum_invalid:" + bounded.id + ":" +
                    gamma.reason;
                break;
            }

            TailRefinementDecision decision;
            if (round45_active) {
                AdaptiveTimingInput timing;
                timing.family = options.round45_timing_rule;
                timing.old_c6_split = old_c6.split_immediately;
                timing.D_R43 = scores.D_R43;
                timing.F = scores.F;
                timing.M_root = scores.M_root;
                timing.H = scores.H;
                timing.Gamma_sum = gamma.gamma_sum;
                timing.epsilon_gamma = gamma.epsilon_gamma;
                timing.decisive_frontier = scores.decisive_frontier;
                timing.rho_D = 0.10;
                timing.rho_F = 0.50;
                timing.rho_M = adaptive_rho_m;
                timing.rho_H = adaptive_rho_h;
                timing.rho_gamma = options.round45_rho_gamma;
                timing.certificate_tolerance = tolerance;
                const AdaptiveTimingDecision adaptive =
                    evaluateAdaptiveTimingDecision(timing);
                decision.valid = adaptive.valid;
                decision.split = adaptive.split;
                decision.run_native_target = false;
                decision.exact_closure = false;
                decision.old_c6_action = old_c6.split_immediately
                    ? "split" : (old_c6.run_child_bound_target
                        ? "native-target" : (old_c6.launch_exact_closure
                            ? "exact-closure" : "retain"));
                decision.final_action = adaptive.action;
                decision.reason = adaptive.reason;
                if (options.round45_counterfactual_mode != "off") {
                    const bool root_parent = bounded.split_depth == 0;
                    const bool force_split = root_parent &&
                        options.round45_counterfactual_mode != "retain";
                    decision.split = force_split;
                    decision.run_native_target = false;
                    decision.exact_closure = false;
                    decision.final_action = force_split ? "split" : "retain";
                    decision.reason = root_parent
                        ? (force_split
                            ? "round45_counterfactual_forced_single_split"
                            : "round45_counterfactual_forced_retain")
                        : "round45_counterfactual_descendant_split_forbidden";
                }
            } else {
                TailRefinementInput decision_input;
                decision_input.family = adaptive_timing_family;
                decision_input.old_c6_split = old_c6.split_immediately;
                decision_input.old_c6_run_target =
                    old_c6.run_child_bound_target;
                decision_input.old_c6_exact_closure =
                    old_c6.launch_exact_closure;
                decision_input.F = scores.F;
                decision_input.M_root = scores.M_root;
                decision_input.H = scores.H;
                decision_input.decisive_frontier =
                    scores.decisive_frontier;
                decision_input.rho_F = adaptive_rho_f;
                decision_input.rho_M = adaptive_rho_m;
                decision_input.rho_H = adaptive_rho_h;
                decision_input.certificate_tolerance = tolerance;
                decision = evaluateTailRefinementDecision(decision_input);
            }
            if (!decision.valid) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "adaptive_refinement_decision_invalid:" + bounded.id;
                break;
            }

            for (std::size_t index = 0; index < envelope.facets.size(); ++index) {
                const GiniEnvelopeFacet& facet = envelope.facets[index];
                const bool selected_facet = std::any_of(
                    facet_selection.selected.begin(),
                    facet_selection.selected.end(),
                    [&](const GiniEnvelopeFacet& selected_f) {
                        return canonicalEnvelopeFacetSignature(selected_f) ==
                            canonicalEnvelopeFacetSignature(facet);
                    });
                const double violation = index <
                        facet_selection.violations.size()
                    ? facet_selection.violations[index] : 0.0;
                round44_facet_ledger << bounded.id << ',' << index << ','
                    << facet.alpha << ',' << facet.beta << ','
                    << facet.source_lower << ',' << facet.source_upper << ','
                    << csvField(facet.construction) << ',' << violation << ','
                    << selected_facet << ','
                    << csvField(adaptive_scope) << ','
                    << csvField(canonicalEnvelopeFacetSignature(facet)) << ','
                    << csvField(selected_facet
                        ? "selected_by_uniform_injection_policy"
                        : "not_selected_by_uniform_injection_policy") << '\n';
                round44_cut_scope_ledger << bounded.id
                    << ",envelope," << csvField(
                           canonicalEnvelopeFacetSignature(facet)) << ','
                    << csvField("source-interval") << ','
                    << facet.source_lower << ',' << facet.source_upper << ','
                    << bounded.gamma_L << ',' << bounded.gamma_U << ','
                    << (selected_facet &&
                        adaptive_scope == "nested")
                    << ",0," << csvField(selected_facet
                        ? "valid_on_source_parent_domain"
                        : "not_injected") << '\n';
            }
            round44_envelope_ledger << bounded.id << ','
                << csvField(adaptive_injection) << ','
                << csvField(adaptive_scope) << ','
                << envelope.valid << ',' << csvField(envelope.status) << ','
                << envelope.generated_facet_count << ','
                << envelope.duplicate_facet_count << ','
                << envelope.dominated_facet_count << ','
                << envelope.accepted_facet_count << ','
                << facet_selection.selected.size() << ','
                << envelope.V_local << ',' << envelope.V_envelope << ','
                << envelope.V_residual << ',' << envelope.tau_d << ','
                << scores.D_R43 << ',' << scores.P_profile << ','
                << scores.M_root << ','
                << envelope.integral_identity_residual << ','
                << envelope.max_endpoint_violation << '\n';
            const std::string decision_hash_input =
                bounded.id + "|" + adaptive_lookahead + "|" +
                adaptive_injection + "|" + adaptive_scope + "|" +
                adaptive_timing_family + "|" +
                std::to_string(frontier.target) + "|" +
                std::to_string(strengthened_lower) + "|" +
                std::to_string(scores.L_D) + "|" +
                std::to_string(scores.F) + "|" +
                std::to_string(scores.M_root) + "|" +
                std::to_string(scores.H) + "|" +
                std::to_string(gamma.gamma_sum) + "|" +
                std::to_string(options.round45_rho_gamma);
            round44_decision_ledger << bounded.id << ','
                << csvField(bounded.parent_id) << ',' << bounded.split_depth
                << ',' << bounded.gamma_L << ',' << bounded.gamma_U << ','
                << adaptive_initial_k0 << ','
                << csvField(adaptive_lookahead) << ','
                << csvField(adaptive_injection) << ','
                << csvField(adaptive_scope) << ','
                << csvField(adaptive_timing_family) << ','
                << csvField(decision.old_c6_action) << ',' << frontier.target
                << ',' << selected_state.lp.lower_bound << ','
                << strengthened_lower << ',' << scores.L_D << ','
                << csvField(joinIntervals(terminal_geometry)) << ','
                << envelope.V_local << ',' << envelope.V_envelope << ','
                << envelope.V_residual << ',' << envelope.tau_d << ','
                << scores.D_R43 << ',' << scores.P_profile << ','
                << scores.M_root << ',' << scores.F << ',' << scores.H << ','
                << scores.decisive_frontier << ',' << adaptive_rho_f
                << ',' << adaptive_rho_m << ',' << adaptive_rho_h << ','
                << facet_selection.selected.size() << ','
                << gamma.gamma_sum << ',' << gamma.epsilon_gamma << ','
                << (round45_active ? options.round45_rho_gamma : 0.0) << ','
                << csvField(decision.final_action) << ','
                << csvField(decision.reason) << ','
                << csvField(decision_hash_input) << '\n';
            if (round45_active) {
                round45_timing_score_ledger << bounded.id << ','
                    << csvField(bounded.parent_id) << ','
                    << bounded.split_depth << ',' << bounded.gamma_L << ','
                    << bounded.gamma_U << ',' << adaptive_initial_k0 << ','
                    << selected_state.lp.lower_bound << ','
                    << strengthened_lower << ','
                    << childLower(old_c6_child_lp[0]) << ','
                    << childLower(old_c6_child_lp[1]) << ','
                    << verified_ub << ',' << proof_incumbent_launch << ','
                    << round44_root_lower_bound_launch << ','
                    << frontier.target << ','
                    << old_c6.normalized_disjunction_gain << ','
                    << scores.D_R43 << ',' << scores.F << ','
                    << scores.M_root << ',' << scores.H << ','
                    << gamma.gamma_sum << ',' << gamma.epsilon_gamma << ','
                    << scores.decisive_frontier << ",0.1,0.5,"
                    << options.round45_rho_gamma << ','
                    << csvField(options.round45_timing_rule) << ','
                    << csvField(decision.final_action) << ','
                    << csvField(decision.reason) << ','
                    << csvField(decision_hash_input) << '\n';
            }

            if (adaptive_rank1 == "off") {
                round44_cglp_ledger << bounded.id << ",off,"
                    << bounded.gamma_L << ',' << bounded.gamma_U << ','
                    << 0.5 * (bounded.gamma_L + bounded.gamma_U)
                    << ",0,0,0,0,0,0,0,,"
                    << csvField("rank1_separation_disabled") << '\n';
            } else {
                round44_cglp_ledger << bounded.id << ",on,"
                    << bounded.gamma_L << ',' << bounded.gamma_U << ','
                    << 0.5 * (bounded.gamma_L + bounded.gamma_U)
                    << ",0,0,0,0,0,0,0,,"
                    << csvField(
                        "external_full_matrix_cglp_pilot_certificate_required")
                    << '\n';
            }

            if (round44_atlas) {
                for (const std::string& id : speculative_ids) {
                    backend->discardLeaf(id);
                    runtime.erase(id);
                }
                backend->discardLeaf(bounded.id);
                std::string atlas_reason;
                if (!scheduler.setStatus(
                        bounded.id, ControllingLeafStatus::Closed,
                        "round44_diagnostic_structural_atlas_only",
                        &atlas_reason)) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round44_atlas_status_failed:" + atlas_reason;
                    break;
                }
                continue;
            }

            std::vector<GiniIntervalGeometry> child_geometry =
                makeDyadicLookaheadPartition(parent_geometry, 1);
            std::vector<GiniLookaheadBound> selected_point_profile;
            bool point_certified = true;
            std::string point_reason = "certified_midpoint";
            double selected_point = 0.5 *
                (parent_geometry.lower + parent_geometry.upper);
            double maximizer_lower = selected_point;
            double maximizer_upper = selected_point;
            bool point_plateau = false;
            bool point_boundary = false;
            bool point_both_children = true;
            bool point_left_monotone = true;
            bool point_right_monotone = true;
            if (round45_active && decision.split &&
                options.round45_point_rule != "midpoint") {
                const double minimum_width = std::max(
                    options.round45_minimum_child_width, tolerance);
                const GiniIntervalGeometry admissible{
                    parent_geometry.lower + minimum_width,
                    parent_geometry.upper - minimum_width};
                struct RootQuery {
                    ParametricRootSample audit;
                    GiniLookaheadBound left;
                    GiniLookaheadBound right;
                };
                std::vector<RootQuery> queries;
                auto queryPoint = [&](double point, int iteration,
                                      RootQuery& query) {
                    for (const RootQuery& cached : queries) {
                        if (std::fabs(cached.audit.point - point) <=
                            tolerance) {
                            query = cached;
                            return true;
                        }
                    }
                    GiniLookaheadBound left, right;
                    double left_work = 0.0, right_work = 0.0;
                    const std::string prefix = bounded.id + ".r45p." +
                        std::to_string(queries.size());
                    if (!solveRound44Cell(
                            {parent_geometry.lower, point}, prefix + ".L",
                            1, false, left, left_work) ||
                        !solveRound44Cell(
                            {point, parent_geometry.upper}, prefix + ".R",
                            1, false, right, right_work)) return false;
                    query.audit.point = point;
                    query.audit.left_value = left.lower_bound;
                    query.audit.right_value = right.lower_bound;
                    query.audit.left_infeasible = left.infeasible;
                    query.audit.right_infeasible = right.infeasible;
                    query.audit.left_optimal = left.infeasible ||
                        (left.terminal_valid && left.optimal &&
                         left.bound_available);
                    query.audit.right_optimal = right.infeasible ||
                        (right.terminal_valid && right.optimal &&
                         right.bound_available);
                    query.left = left;
                    query.right = right;
                    queries.push_back(query);
                    auto writeSide = [&](const char* side,
                                         const GiniLookaheadBound& value) {
                        round45_segment_ledger << bounded.id << ','
                            << queries.size() - 1 << ',' << side
                            << ",monotone-root-solver," << admissible.lower
                            << ',' << admissible.upper << ',' << point << ',';
                        if (value.infeasible)
                            round45_segment_ledger << "inf";
                        else round45_segment_ledger << value.lower_bound;
                        round45_segment_ledger << ',' << value.infeasible
                            << ',' << (value.infeasible || value.optimal)
                            << ",unavailable-root-solver,,,,0,0,"
                            << (value.terminal_valid &&
                                (value.infeasible ||
                                 (value.optimal && value.bound_available)))
                            << ',' << csvField(
                                "basis_sensitivity_unavailable_direct_root_solver")
                            << '\n';
                    };
                    writeSide("left", left);
                    writeSide("right", right);
                    (void)iteration;
                    return true;
                };
                auto value = [](const GiniLookaheadBound& profile) {
                    return profile.infeasible
                        ? std::numeric_limits<double>::infinity()
                        : profile.lower_bound;
                };
                auto difference = [&](const RootQuery& query) {
                    const double left = value(query.left);
                    const double right = value(query.right);
                    if (std::isinf(left) && std::isinf(right))
                        return std::numeric_limits<double>::quiet_NaN();
                    if (std::isinf(left))
                        return std::numeric_limits<double>::infinity();
                    if (std::isinf(right))
                        return -std::numeric_limits<double>::infinity();
                    return left - right;
                };
                RootQuery selected_query;
                const bool admissible_valid =
                    std::isfinite(admissible.lower) &&
                    std::isfinite(admissible.upper) &&
                    admissible.upper > admissible.lower;
                if (!admissible_valid) {
                    point_certified = false;
                    point_reason = "minimum_child_width_exhausts_parent_retain";
                } else {
                    RootQuery low_query, high_query;
                    if (!queryPoint(admissible.lower, 0, low_query) ||
                        !queryPoint(admissible.upper, 0, high_query)) {
                        point_certified = false;
                        point_reason =
                            "certified_parametric_point_unavailable_retain_parent";
                    } else {
                        double lower = admissible.lower;
                        double upper = admissible.upper;
                        RootQuery lower_query = low_query;
                        RootQuery upper_query = high_query;
                        const double d_lower = difference(lower_query);
                        const double d_upper = difference(upper_query);
                        if (std::isnan(d_lower) || std::isnan(d_upper)) {
                            point_certified = false;
                            point_reason = "both_children_infeasible_at_root_query";
                        } else if (d_lower <= 0.0) {
                            upper = lower;
                            upper_query = lower_query;
                        } else if (d_upper >= 0.0) {
                            lower = upper;
                            lower_query = upper_query;
                        } else {
                            const double point_tolerance = std::max(
                                tolerance, (admissible.upper -
                                    admissible.lower) * 1e-8);
                            for (int iteration = 0;
                                 iteration < 28 &&
                                 upper - lower > point_tolerance;
                                 ++iteration) {
                                const double probe = 0.5 * (lower + upper);
                                RootQuery probe_query;
                                if (!queryPoint(
                                        probe, iteration + 1, probe_query)) {
                                    point_certified = false;
                                    point_reason =
                                        "certified_parametric_point_unavailable_retain_parent";
                                    break;
                                }
                                const double d_probe = difference(probe_query);
                                const double capped = options.round45_point_rule ==
                                        "fpmm"
                                    ? std::min({value(probe_query.left),
                                                value(probe_query.right),
                                                frontier.target})
                                    : std::min(value(probe_query.left),
                                               value(probe_query.right));
                                round45_breakpoint_ledger << bounded.id << ','
                                    << iteration << ",monotone-root-solver,"
                                    << lower << ',' << upper << ',' << probe
                                    << ',' << value(probe_query.left) << ','
                                    << value(probe_query.right) << ',' << capped
                                    << ',' << (d_probe > 0.0 ? "right" : "left")
                                    << ',' << csvField(
                                        "deterministic_difference_bisection")
                                    << '\n';
                                if (std::isnan(d_probe)) {
                                    point_certified = false;
                                    point_reason =
                                        "both_children_infeasible_at_probe";
                                    break;
                                }
                                if (d_probe > 0.0) {
                                    lower = probe;
                                    lower_query = probe_query;
                                } else {
                                    upper = probe;
                                    upper_query = probe_query;
                                }
                            }
                        }
                        if (point_certified) {
                            maximizer_lower = lower;
                            maximizer_upper = upper;
                            if (options.round45_point_rule == "fpmm") {
                                auto rightReachesTarget = [&](double point) {
                                    RootQuery query;
                                    return queryPoint(point, 29, query) &&
                                        value(query.right) >=
                                            frontier.target - tolerance;
                                };
                                auto leftReachesTarget = [&](double point) {
                                    RootQuery query;
                                    return queryPoint(point, 30, query) &&
                                        value(query.left) >=
                                            frontier.target - tolerance;
                                };
                                if (rightReachesTarget(admissible.upper) &&
                                    leftReachesTarget(admissible.lower)) {
                                    double lo = admissible.lower;
                                    double hi = admissible.upper;
                                    for (int i = 0; i < 24; ++i) {
                                        const double probe = 0.5 * (lo + hi);
                                        if (rightReachesTarget(probe)) hi = probe;
                                        else lo = probe;
                                    }
                                    const double plateau_lower = hi;
                                    lo = admissible.lower;
                                    hi = admissible.upper;
                                    for (int i = 0; i < 24; ++i) {
                                        const double probe = 0.5 * (lo + hi);
                                        if (leftReachesTarget(probe)) lo = probe;
                                        else hi = probe;
                                    }
                                    const double plateau_upper = lo;
                                    if (plateau_lower <=
                                        plateau_upper + tolerance) {
                                        maximizer_lower = plateau_lower;
                                        maximizer_upper = plateau_upper;
                                        point_plateau = plateau_upper -
                                            plateau_lower > tolerance;
                                    }
                                }
                            }
                            selected_point = 0.5 *
                                (maximizer_lower + maximizer_upper);
                            if (!queryPoint(selected_point, 31,
                                            selected_query)) {
                                point_certified = false;
                                point_reason =
                                    "certified_parametric_point_unavailable_retain_parent";
                            }
                        }
                    }
                }
                if (point_certified) {
                    std::vector<ParametricRootSample> audit_samples;
                    for (const RootQuery& query : queries)
                        audit_samples.push_back(query.audit);
                    const ParametricRootAudit point_audit =
                        auditParametricRootSamples(
                            audit_samples, 10.0 * tolerance);
                    point_both_children = point_audit.both_child_coverage;
                    point_left_monotone =
                        point_audit.left_monotonicity_residual <=
                            10.0 * tolerance;
                    point_right_monotone =
                        point_audit.right_monotonicity_residual <=
                            10.0 * tolerance;
                    point_certified = point_audit.valid &&
                        selected_point >= admissible.lower - tolerance &&
                        selected_point <= admissible.upper + tolerance;
                    point_reason = point_certified
                        ? "certified_direct_parametric_root_solver"
                        : "certified_parametric_point_unavailable_retain_parent";
                    if (point_certified) {
                        selected_point_profile = {
                            selected_query.left, selected_query.right};
                        child_geometry = {
                            {parent_geometry.lower, selected_point},
                            {selected_point, parent_geometry.upper}};
                    }
                }
                point_boundary = point_certified &&
                    (std::fabs(selected_point - admissible.lower) <= tolerance ||
                     std::fabs(selected_point - admissible.upper) <= tolerance);
                round45_choice_ledger << bounded.id << ','
                    << csvField(options.round45_point_rule) << ','
                    << parent_geometry.lower << ',' << parent_geometry.upper
                    << ',' << admissible.lower << ',' << admissible.upper
                    << ',' << 0.5 * (parent_geometry.lower +
                                     parent_geometry.upper) << ','
                    << maximizer_lower << ',' << maximizer_upper << ','
                    << selected_point << ',' << frontier.target << ','
                    << point_plateau << ',' << point_boundary
                    << ",plateau-midpoint," << point_certified << ','
                    << csvField(point_reason) << '\n';
                const bool exact_point_cover = point_certified &&
                    exactIntervalCoverage(
                        parent_geometry, child_geometry, tolerance);
                round45_validity_ledger << bounded.id << ','
                    << csvField(options.round45_point_rule) << ','
                    << admissible_valid << ',' << exact_point_cover
                    << ',' << point_both_children << ','
                    << point_left_monotone << ',' << point_right_monotone
                    << ',' << (selected_point >= admissible.lower - tolerance &&
                               selected_point <= admissible.upper + tolerance)
                    << ',' << point_certified << ','
                    << csvField(point_certified ? "none" : point_reason)
                    << '\n';
                if (!point_certified) {
                    decision.split = false;
                    decision.final_action = "retain";
                    decision.reason = point_reason;
                }
            } else if (round45_active) {
                selected_point_profile = d1_profile;
                round45_choice_ledger << bounded.id << ",midpoint,"
                    << parent_geometry.lower << ',' << parent_geometry.upper
                    << ',' << parent_geometry.lower << ','
                    << parent_geometry.upper << ',' << selected_point << ','
                    << selected_point << ',' << selected_point << ','
                    << selected_point << ',' << frontier.target
                    << ",0,0,midpoint," << point_certified << ','
                    << csvField(point_reason) << '\n';
                round45_validity_ledger << bounded.id
                    << ",midpoint,1,1,1,1,1,1,1,none\n";
            }
            if (decision.split) {
                const ControllingLeaf* authoritative_parent =
                    scheduler.findLeaf(bounded.id);
                if (!authoritative_parent) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round44_split_parent_missing:" + bounded.id;
                    break;
                }
                const double inherited_parent_lower =
                    authoritative_parent->lower_bound;
                std::vector<ControllingLeaf> children;
                std::vector<AggregatedLookaheadBound> child_bounds;
                for (std::size_t index = 0; index < 2; ++index) {
                    AggregatedLookaheadBound aggregated;
                    if (round45_active &&
                        options.round45_point_rule != "midpoint") {
                        const GiniLookaheadBound& direct =
                            selected_point_profile[index];
                        aggregated.valid = direct.terminal_valid &&
                            (direct.infeasible ||
                             (direct.optimal && direct.bound_available));
                        aggregated.infeasible = direct.infeasible;
                        aggregated.lower_bound = direct.infeasible
                            ? std::numeric_limits<double>::infinity()
                            : std::max(inherited_parent_lower,
                                       direct.lower_bound);
                        aggregated.contributing_cell_count = 1;
                        aggregated.reason = aggregated.valid
                            ? "direct_parametric_child_lp_bound"
                            : "invalid_direct_parametric_child_lp";
                    } else {
                        aggregated = aggregateLookaheadBoundForInterval(
                            child_geometry[index], inherited_parent_lower,
                            terminal_profile, tolerance);
                    }
                    if (!aggregated.valid) {
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "round44_child_bound_aggregation_failed:" +
                            aggregated.reason;
                        break;
                    }
                    child_bounds.push_back(aggregated);
                    ControllingLeaf child;
                    child.id = bounded.id + "." + std::to_string(index);
                    child.parent_id = bounded.id;
                    child.child_index = static_cast<int>(index);
                    child.split_depth = bounded.split_depth + 1;
                    child.gamma_L = child_geometry[index].lower;
                    child.gamma_U = child_geometry[index].upper;
                    child.base_lower_bound = aggregated.lower_bound;
                    child.lower_bound = aggregated.lower_bound;
                    child.lower_bound_sources = {
                        "round44_complete_lookahead_partition_bound"};
                    child.cutoff = bounded.cutoff;
                    children.push_back(child);
                    PaperLeafRuntime& child_state = runtime[child.id];
                    child_state = PaperLeafRuntime{};
                    child_state.round43_inherited_facets =
                        adaptive_scope == "nested"
                            ? parent_facets
                            : selected_state.round43_inherited_facets;
                }
                if (hard_failure) break;
                for (std::size_t index = 0;
                     index < terminal_ids.size(); ++index) {
                    const int child_index =
                        terminal_profile[index].interval.upper <=
                                child_geometry[0].upper + tolerance ? 0 : 1;
                    round44_reuse_ledger << bounded.id << ','
                        << csvField(terminal_ids[index]) << ','
                        << csvField(children[child_index].id)
                        << ",1,0,0,0,1,0,"
                        << csvField("safe_scalar_aggregate_reused") << '\n';
                }
                std::string split_reason;
                if (!scheduler.splitLeafAtomically(
                        bounded.id, children, &split_reason)) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round44_atomic_split_failed:" + split_reason;
                    break;
                }
                ++result.external_gini_tree_split_count;
                backend->discardLeaf(bounded.id);
                for (const std::string& id : speculative_ids) {
                    backend->discardLeaf(id);
                    runtime.erase(id);
                }
                for (std::size_t index = 0; index < children.size(); ++index) {
                    if (!child_bounds[index].infeasible) continue;
                    std::string close_reason;
                    if (!scheduler.setStatus(
                            children[index].id, ControllingLeafStatus::Empty,
                            "round44_complete_lookahead_infeasible",
                            &close_reason)) {
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "round44_infeasible_child_close_failed:" +
                            close_reason;
                        break;
                    }
                }
                events << elapsedTelemetry() << ",round44_atomic_split,"
                    << bounded.id << ',' << bounded.gamma_L << ','
                    << bounded.gamma_U << ",replaced,"
                    << scheduler.globalLowerBound() << ',' << verified_ub
                    << ',' << csvField(decision.reason) << '\n';
                continue;
            }

            ++result.external_gini_tree_declined_split_count;
            for (const std::string& id : speculative_ids) {
                backend->discardLeaf(id);
                runtime.erase(id);
            }
            if (!facet_selection.selected.empty()) {
                backend->discardLeaf(bounded.id);
                selected_state.artifact_ready = false;
                selected_state.artifact = CanonicalCompactModelArtifact{};
                selected_state.artifact_incumbent_epoch = -1;
                selected_state.lp_complete = false;
                selected_state.lp_incumbent_epoch = -1;
                selected_state.round43_inherited_facets = parent_facets;
                if (!ensureArtifact(bounded, selected_state)) {
                    if (!global_deadline_stop) hard_failure = true;
                    break;
                }
            }
            if (decision.run_native_target) {
                const C6TargetDisposition disposition = runC6NativeTarget(
                    bounded, selected_state, old_c6.child_bound_target,
                    "child_disjunction",
                    "round44_c6_native_target_preserved_after_retain");
                if (disposition == C6TargetDisposition::Failed) {
                    hard_failure = true;
                    break;
                }
                if (disposition == C6TargetDisposition::Deadline) break;
                continue;
            }
            events << elapsedTelemetry()
                << ",round44_exact_parent_selected," << bounded.id << ','
                << bounded.gamma_L << ',' << bounded.gamma_U << ",open,"
                << scheduler.globalLowerBound() << ',' << verified_ub << ','
                << csvField(decision.reason) << '\n';
        }

        if (round43_active) {
            const GiniIntervalGeometry parent_geometry{
                bounded.gamma_L, bounded.gamma_U};
            const std::vector<GiniIntervalGeometry> lookahead_geometry =
                makeDyadicLookaheadPartition(
                    parent_geometry, options.round43_lookahead_depth);
            if (lookahead_geometry.size() !=
                    static_cast<std::size_t>(
                        1 << options.round43_lookahead_depth) ||
                !exactIntervalCoverage(
                    parent_geometry, lookahead_geometry,
                    scheduler.certificateTolerance())) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round43_lookahead_geometry_invalid:" + bounded.id;
                break;
            }

            std::vector<GiniLookaheadBound> lookahead_profile;
            std::vector<std::string> lookahead_ids;
            std::vector<double> lookahead_work;
            std::ostringstream lookahead_bounds_text;
            std::ostringstream lookahead_infeasible_text;
            double total_lookahead_work = 0.0;
            lookahead_profile.reserve(lookahead_geometry.size());
            for (std::size_t index = 0;
                 index < lookahead_geometry.size(); ++index) {
                const std::string lookahead_id =
                    options.round43_lookahead_depth == 1
                        ? bounded.id + "." + std::to_string(index)
                        : bounded.id + ".look" +
                            std::to_string(options.round43_lookahead_depth) +
                            "." + std::to_string(index);
                lookahead_ids.push_back(lookahead_id);
                ControllingLeaf cell;
                cell.id = lookahead_id;
                cell.parent_id = bounded.id;
                cell.child_index = static_cast<int>(index);
                cell.split_depth = bounded.split_depth +
                    options.round43_lookahead_depth;
                cell.gamma_L = lookahead_geometry[index].lower;
                cell.gamma_U = lookahead_geometry[index].upper;
                cell.base_lower_bound = bounded.lower_bound;
                cell.lower_bound = bounded.lower_bound;
                cell.lower_bound_sources = {
                    "round43_inherited_parent_lp_bound"};
                cell.cutoff = bounded.cutoff;
                PaperLeafRuntime& cell_state = runtime[cell.id];
                cell_state.round43_inherited_facets =
                    selected_state.round43_inherited_facets;
                if (!solveSpeculativeLp(
                        cell, cell_state,
                        "round43_complete_speculative_lookahead_lp")) {
                    if (!global_deadline_stop) hard_failure = true;
                    break;
                }
                GiniLookaheadBound profile_cell;
                profile_cell.interval = lookahead_geometry[index];
                profile_cell.terminal_valid = cell_state.lp.terminal_valid;
                profile_cell.optimal = cell_state.lp.optimal;
                profile_cell.infeasible = cell_state.lp.infeasible;
                profile_cell.bound_available =
                    cell_state.lp.bound_available;
                profile_cell.lower_bound = cell_state.lp.lower_bound;
                lookahead_profile.push_back(profile_cell);
                lookahead_work.push_back(cell_state.round43_lp_work);
                total_lookahead_work += cell_state.round43_lp_work;
                if (index) {
                    lookahead_bounds_text << ';';
                    lookahead_infeasible_text << ';';
                }
                if (cell_state.lp.bound_available) {
                    lookahead_bounds_text << cell_state.lp.lower_bound;
                }
                lookahead_infeasible_text << cell_state.lp.infeasible;
            }
            if (hard_failure || global_deadline_stop) break;

            GiniEnvelopeInput envelope_input;
            envelope_input.parent = parent_geometry;
            envelope_input.parent_lower_bound =
                selected_state.lp.lower_bound;
            envelope_input.verified_upper_bound = verified_ub;
            envelope_input.lookahead = lookahead_profile;
            envelope_input.certificate_tolerance =
                scheduler.certificateTolerance();
            const GiniEnvelopeResult envelope =
                constructGiniLowerBoundEnvelope(envelope_input);
            if (!envelope.valid) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round43_envelope_invalid:" + bounded.id + ":" +
                    envelope.status;
                break;
            }

            const long long width_components =
                round43WidthComponentCount(instance);
            FormulationContractionInput contraction_input;
            contraction_input.parent = parent_geometry;
            contraction_input.parent_A = round43WidthMeasure(
                parent_geometry, {root_gamma_L, root_gamma_U},
                width_components);
            contraction_input.lookahead_intervals = lookahead_geometry;
            for (const GiniIntervalGeometry& cell : lookahead_geometry) {
                contraction_input.lookahead_A.push_back(
                    round43WidthMeasure(
                        cell, {root_gamma_L, root_gamma_U},
                        width_components));
            }
            contraction_input.epsilon_width = 1e-12;
            const FormulationContractionResult contraction =
                evaluateFormulationContraction(contraction_input);
            if (!contraction.valid) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round43_contraction_invalid:" + bounded.id + ":" +
                    contraction.reason;
                break;
            }
            const double expected_contraction = 1.0 -
                1.0 / static_cast<double>(
                    1 << options.round43_lookahead_depth);
            const bool contraction_constant =
                std::fabs(contraction.C_d - expected_contraction) <= 1e-10;

            double post_disjunction_bound =
                std::numeric_limits<double>::infinity();
            for (double clipped : envelope.clipped_bounds) {
                post_disjunction_bound = std::min(
                    post_disjunction_bound, clipped);
            }
            const double old_denominator = std::max(
                verified_ub - selected_state.lp.lower_bound,
                scheduler.certificateTolerance());
            const double old_score = std::max(0.0, std::min(
                1.0, (post_disjunction_bound -
                    selected_state.lp.lower_bound) / old_denominator));

            EnvelopeRefinementDecision refinement;
            if (options.round43_score == "no-adaptive") {
                refinement.valid = true;
                refinement.split = false;
                refinement.score = 0.0;
                refinement.score_mode = "no-adaptive";
                refinement.reason = "round43_frozen_no_adaptive_split";
            } else if (options.round43_score == "old") {
                refinement.valid = true;
                refinement.score = old_score;
                refinement.score_mode = "old";
                refinement.split = old_score >= options.round43_rho;
                refinement.reason = refinement.split
                    ? "old_score_greater_than_or_equal_to_frozen_rho"
                    : "old_score_strictly_below_frozen_rho";
            } else {
                refinement = evaluateEnvelopeRefinementDecision(
                    envelope.D_d, contraction.C_d,
                    options.round43_score, options.round43_rho,
                    scheduler.certificateTolerance());
            }
            if (!refinement.valid) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round43_refinement_decision_invalid:" + bounded.id +
                    ":" + refinement.reason;
                break;
            }

            std::vector<GiniEnvelopeFacet> current_facets;
            if (options.round43_envelope_mode == "constant") {
                current_facets.push_back({
                    post_disjunction_bound, 0.0,
                    parent_geometry.lower, parent_geometry.upper, true,
                    "round43_constant_descendant_bound"});
            } else if (options.round43_envelope_mode == "single") {
                current_facets = envelope.facets;
            }
            auto appendUniqueFacet = [&](std::vector<GiniEnvelopeFacet>& target,
                                         const GiniEnvelopeFacet& candidate) {
                for (const GiniEnvelopeFacet& existing : target) {
                    const double lower_difference = std::fabs(
                        evaluateGiniEnvelopeFacet(existing,
                            parent_geometry.lower) -
                        evaluateGiniEnvelopeFacet(candidate,
                            parent_geometry.lower));
                    const double upper_difference = std::fabs(
                        evaluateGiniEnvelopeFacet(existing,
                            parent_geometry.upper) -
                        evaluateGiniEnvelopeFacet(candidate,
                            parent_geometry.upper));
                    if (lower_difference <=
                            scheduler.certificateTolerance() &&
                        upper_difference <=
                            scheduler.certificateTolerance()) {
                        return false;
                    }
                }
                target.push_back(candidate);
                return true;
            };
            std::vector<GiniEnvelopeFacet> propagated_facets =
                selected_state.round43_inherited_facets;
            for (const GiniEnvelopeFacet& facet : current_facets) {
                appendUniqueFacet(propagated_facets, facet);
            }

            if (options.round43_envelope_mode == "iterated" &&
                !round43_atlas) {
                GiniEnvelopeResult fixed_point_envelope = envelope;
                bool fixed_point_reached = false;
                bool current_g_available =
                    selected_state.round43_lp_g_available;
                bool current_objective_available =
                    selected_state.round43_lp_objective_available;
                double current_g = selected_state.round43_lp_g;
                double current_objective =
                    selected_state.round43_lp_objective;
                long long iteration = 0;
                while (!fixed_point_reached && !hard_failure &&
                       !global_deadline_stop) {
                    if (globalDeadlineRemaining() <= 0.0) {
                        stopAtDeadline();
                        break;
                    }
                    ++iteration;
                    if (!current_g_available ||
                        !current_objective_available) {
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "round43_iterated_parent_lp_solution_unavailable:" +
                            bounded.id;
                        break;
                    }
                    std::vector<GiniEnvelopeFacet> violated_new_facets;
                    for (std::size_t facet_index = 0;
                         facet_index < fixed_point_envelope.facets.size();
                         ++facet_index) {
                        const GiniEnvelopeFacet& facet =
                            fixed_point_envelope.facets[facet_index];
                        const double facet_value =
                            evaluateGiniEnvelopeFacet(facet, current_g);
                        const double violation =
                            facet_value - current_objective;
                        const double violation_tolerance =
                            scheduler.certificateTolerance() *
                            std::max({1.0, std::fabs(facet_value),
                                      std::fabs(current_objective)});
                        bool accepted = false;
                        if (violation > violation_tolerance) {
                            accepted = appendUniqueFacet(
                                propagated_facets, facet);
                            if (accepted) {
                                current_facets.push_back(facet);
                                violated_new_facets.push_back(facet);
                            }
                        }
                        round43_facet_ledger << bounded.id << ','
                            << iteration << ',' << facet_index << ','
                            << facet.alpha << ',' << facet.beta << ','
                            << facet.source_lower << ',' << facet.source_upper
                            << ',' << facet.constant_parent_candidate << ','
                            << csvField(facet.construction) << ','
                            << accepted << ',' << accepted << ','
                            << csvField(accepted
                                ? "violated_at_current_parent_lp_and_unique"
                                : (violation > violation_tolerance
                                    ? "violated_but_duplicate_existing_facet"
                                    : "not_violated_at_current_parent_lp"))
                            << '\n';
                    }
                    if (violated_new_facets.empty()) {
                        fixed_point_reached = true;
                        break;
                    }

                    ControllingLeaf fixed_parent = bounded;
                    fixed_parent.id = bounded.id + ".fp_parent." +
                        std::to_string(iteration);
                    PaperLeafRuntime& fixed_parent_state =
                        runtime[fixed_parent.id];
                    fixed_parent_state.round43_inherited_facets =
                        propagated_facets;
                    if (!solveSpeculativeLp(
                            fixed_parent, fixed_parent_state,
                            "round43_iterated_strengthened_parent_lp")) {
                        if (!global_deadline_stop) hard_failure = true;
                        break;
                    }
                    if (fixed_parent_state.lp.infeasible) {
                        backend->discardLeaf(fixed_parent.id);
                        runtime.erase(fixed_parent.id);
                        fixed_point_reached = true;
                        break;
                    }
                    if (fixed_parent_state.lp.optimal) {
                        std::string merge_reason;
                        if (!scheduler.mergeValidLowerBound(
                                bounded.id,
                                fixed_parent_state.lp.lower_bound,
                                "round43_iterated_strengthened_parent_lp",
                                &merge_reason)) {
                            hard_failure = true;
                            result.external_gini_tree_failure_reason =
                                "round43_iterated_parent_bound_merge_failed:" +
                                merge_reason;
                            break;
                        }
                    }
                    current_g_available =
                        fixed_parent_state.round43_lp_g_available;
                    current_objective_available =
                        fixed_parent_state.round43_lp_objective_available;
                    current_g = fixed_parent_state.round43_lp_g;
                    current_objective =
                        fixed_parent_state.round43_lp_objective;

                    std::vector<GiniLookaheadBound> fixed_profile;
                    for (std::size_t cell_index = 0;
                         cell_index < lookahead_geometry.size(); ++cell_index) {
                        ControllingLeaf fixed_cell;
                        fixed_cell.id = bounded.id + ".fp" +
                            std::to_string(iteration) + ".look." +
                            std::to_string(cell_index);
                        fixed_cell.parent_id = bounded.id;
                        fixed_cell.split_depth = bounded.split_depth +
                            options.round43_lookahead_depth;
                        fixed_cell.child_index =
                            static_cast<int>(cell_index);
                        fixed_cell.gamma_L =
                            lookahead_geometry[cell_index].lower;
                        fixed_cell.gamma_U =
                            lookahead_geometry[cell_index].upper;
                        fixed_cell.base_lower_bound =
                            fixed_parent_state.lp.lower_bound;
                        fixed_cell.lower_bound = fixed_cell.base_lower_bound;
                        fixed_cell.cutoff = bounded.cutoff;
                        PaperLeafRuntime& fixed_cell_state =
                            runtime[fixed_cell.id];
                        fixed_cell_state.round43_inherited_facets =
                            propagated_facets;
                        if (!solveSpeculativeLp(
                                fixed_cell, fixed_cell_state,
                                "round43_iterated_strengthened_lookahead_lp")) {
                            if (!global_deadline_stop) hard_failure = true;
                            break;
                        }
                        fixed_profile.push_back({
                            lookahead_geometry[cell_index],
                            fixed_cell_state.lp.terminal_valid,
                            fixed_cell_state.lp.optimal,
                            fixed_cell_state.lp.infeasible,
                            fixed_cell_state.lp.bound_available,
                            fixed_cell_state.lp.lower_bound});
                    }
                    if (hard_failure || global_deadline_stop) break;
                    GiniEnvelopeInput fixed_input;
                    fixed_input.parent = parent_geometry;
                    fixed_input.parent_lower_bound =
                        fixed_parent_state.lp.lower_bound;
                    fixed_input.verified_upper_bound = verified_ub;
                    fixed_input.lookahead = fixed_profile;
                    fixed_input.certificate_tolerance =
                        scheduler.certificateTolerance();
                    fixed_point_envelope =
                        constructGiniLowerBoundEnvelope(fixed_input);
                    round43_envelope_ledger << bounded.id << ','
                        << iteration << ','
                        << csvField(options.round43_envelope_mode) << ','
                        << fixed_point_envelope.valid << ','
                        << csvField(fixed_point_envelope.status) << ','
                        << fixed_point_envelope.generated_facet_count << ','
                        << fixed_point_envelope.duplicate_facet_count << ','
                        << fixed_point_envelope.dominated_facet_count << ','
                        << fixed_point_envelope.
                            numerically_adjusted_facet_count << ','
                        << fixed_point_envelope.
                            numerically_rejected_facet_count << ','
                        << fixed_point_envelope.accepted_facet_count << ','
                        << fixed_point_envelope.V_local << ','
                        << fixed_point_envelope.V_envelope << ','
                        << fixed_point_envelope.V_residual << ','
                        << fixed_point_envelope.tau_d << ','
                        << fixed_point_envelope.D_d << ','
                        << fixed_point_envelope.integral_identity_residual
                        << ',' << fixed_point_envelope.max_endpoint_violation
                        << '\n';
                    backend->discardLeaf(fixed_parent.id);
                    runtime.erase(fixed_parent.id);
                    for (std::size_t cell_index = 0;
                         cell_index < lookahead_geometry.size(); ++cell_index) {
                        const std::string fixed_cell_id = bounded.id + ".fp" +
                            std::to_string(iteration) + ".look." +
                            std::to_string(cell_index);
                        backend->discardLeaf(fixed_cell_id);
                        runtime.erase(fixed_cell_id);
                    }
                    if (!fixed_point_envelope.valid) {
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "round43_iterated_envelope_invalid:" +
                            bounded.id + ":" + fixed_point_envelope.status;
                        break;
                    }
                }
                if (hard_failure || global_deadline_stop) break;
            }

            round43_envelope_ledger << bounded.id << ",0,"
                << csvField(options.round43_envelope_mode) << ','
                << envelope.valid << ',' << csvField(envelope.status) << ','
                << envelope.generated_facet_count << ','
                << envelope.duplicate_facet_count << ','
                << envelope.dominated_facet_count << ','
                << envelope.numerically_adjusted_facet_count << ','
                << envelope.numerically_rejected_facet_count << ','
                << envelope.accepted_facet_count << ','
                << envelope.V_local << ',' << envelope.V_envelope << ','
                << envelope.V_residual << ',' << envelope.tau_d << ','
                << envelope.D_d << ','
                << envelope.integral_identity_residual << ','
                << envelope.max_endpoint_violation << '\n';
            if (options.round43_envelope_mode != "iterated")
            for (std::size_t facet_index = 0;
                 facet_index < current_facets.size(); ++facet_index) {
                const GiniEnvelopeFacet& facet =
                    current_facets[facet_index];
                round43_facet_ledger << bounded.id << ",0,"
                    << facet_index << ',' << facet.alpha << ',' << facet.beta
                    << ',' << facet.source_lower << ',' << facet.source_upper
                    << ',' << facet.constant_parent_candidate << ','
                    << csvField(facet.construction)
                    << ",true,true,accepted_by_frozen_envelope_mode\n";
            }
            round43_atlas_ledger << bounded.id << ',' << bounded.split_depth
                << ',' << options.round43_initial_k0 << ','
                << options.round43_lookahead_depth << ','
                << options.round43_rho << ','
                << csvField(options.round43_score) << ','
                << csvField(options.round43_envelope_mode) << ','
                << parent_geometry.lower << ',' << parent_geometry.upper
                << ',' << selected_state.lp.lower_bound << ',';
            if (selected_state.round43_lp_g_available) {
                round43_atlas_ledger << selected_state.round43_lp_g;
            }
            round43_atlas_ledger << ',';
            if (selected_state.round43_lp_objective_available) {
                round43_atlas_ledger <<
                    selected_state.round43_lp_objective;
            }
            round43_atlas_ledger << ',' << contraction_input.parent_A << ','
                << contraction.weighted_child_A << ',' << contraction.C_d
                << ',' << contraction_constant << ','
                << csvField(joinIntervals(lookahead_geometry)) << ','
                << csvField(lookahead_bounds_text.str()) << ','
                << csvField(lookahead_infeasible_text.str()) << ','
                << csvField(joinDoubles(lookahead_work)) << ','
                << (selected_state.round43_lp_work + total_lookahead_work)
                << ',' << envelope.V_local << ',' << envelope.V_envelope
                << ',' << envelope.V_residual << ',' << envelope.tau_d
                << ',' << envelope.D_d << ',' << old_score << ','
                << refinement.score << ',' << refinement.split << ','
                << csvField(refinement.reason) << '\n';
            round43_atlas_ledger.flush();
            round43_envelope_ledger.flush();
            round43_facet_ledger.flush();

            if (round43_atlas) {
                for (const std::string& lookahead_id : lookahead_ids) {
                    backend->discardLeaf(lookahead_id);
                }
                backend->discardLeaf(bounded.id);
                std::string atlas_reason;
                if (!scheduler.setStatus(
                        bounded.id, ControllingLeafStatus::Closed,
                        "round43_diagnostic_atlas_only", &atlas_reason)) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round43_atlas_status_failed:" + atlas_reason;
                    break;
                }
                continue;
            }

            const std::vector<GiniIntervalGeometry> child_geometry =
                makeEnvelopeInitialPartition(parent_geometry, 2);
            const bool midpoint_splittable = child_geometry.size() == 2 &&
                child_geometry[0].upper > child_geometry[0].lower &&
                child_geometry[1].upper > child_geometry[1].lower &&
                exactIntervalCoverage(
                    parent_geometry, child_geometry,
                    scheduler.certificateTolerance());
            if (refinement.split && midpoint_splittable) {
                std::vector<ControllingLeaf> children;
                children.reserve(2);
                std::vector<AggregatedLookaheadBound> child_bounds;
                for (std::size_t index = 0; index < 2; ++index) {
                    const AggregatedLookaheadBound aggregated =
                        aggregateLookaheadBoundForInterval(
                            child_geometry[index], bounded.lower_bound,
                            lookahead_profile,
                            scheduler.certificateTolerance());
                    if (!aggregated.valid) {
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "round43_child_bound_aggregation_failed:" +
                            bounded.id + ":" + aggregated.reason;
                        break;
                    }
                    child_bounds.push_back(aggregated);
                    ControllingLeaf child;
                    child.id = bounded.id + "." + std::to_string(index);
                    child.parent_id = bounded.id;
                    child.child_index = static_cast<int>(index);
                    child.split_depth = bounded.split_depth + 1;
                    child.gamma_L = child_geometry[index].lower;
                    child.gamma_U = child_geometry[index].upper;
                    child.base_lower_bound = aggregated.lower_bound;
                    child.lower_bound = aggregated.lower_bound;
                    child.lower_bound_sources = {
                        "round43_complete_lookahead_partition_bound"};
                    child.cutoff = bounded.cutoff;
                    children.push_back(child);
                }
                if (hard_failure) break;
                const bool exact_row_match =
                    options.round43_lookahead_depth == 1 &&
                    current_facets.empty();
                for (std::size_t index = 0;
                     index < lookahead_ids.size(); ++index) {
                    const std::string target_child = index < 2
                        ? bounded.id + "." + std::to_string(index) : "";
                    const bool domain_match =
                        options.round43_lookahead_depth == 1 && index < 2;
                    const bool reused = domain_match && exact_row_match;
                    round43_reuse_ledger << bounded.id << ','
                        << csvField(lookahead_ids[index]) << ','
                        << csvField(target_child) << ',' << domain_match << ','
                        << exact_row_match << ',' << reused << ','
                        << (reused ? 1 : 0) << ','
                        << (reused ? lookahead_work[index] : 0.0) << ','
                        << csvField(reused
                            ? "exact_domain_and_inherited_row_signature_match"
                            : (domain_match
                                ? "new_parent_envelope_changes_child_rows"
                                : "depth_d_cell_is_not_immediate_child"))
                        << '\n';
                    if (!reused) {
                        backend->discardLeaf(lookahead_ids[index]);
                        runtime.erase(lookahead_ids[index]);
                    }
                }
                for (ControllingLeaf& child : children) {
                    PaperLeafRuntime& child_state = runtime[child.id];
                    if (!exact_row_match) {
                        child_state = PaperLeafRuntime{};
                    }
                    child_state.round43_inherited_facets =
                        propagated_facets;
                }
                std::string split_reason;
                if (!scheduler.splitLeafAtomically(
                        bounded.id, children, &split_reason)) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round43_atomic_split_failed:" + split_reason;
                    break;
                }
                ++result.external_gini_tree_split_count;
                backend->discardLeaf(bounded.id);
                for (std::size_t index = 0; index < children.size(); ++index) {
                    if (!child_bounds[index].infeasible) continue;
                    std::string close_reason;
                    if (!scheduler.setStatus(
                            children[index].id,
                            ControllingLeafStatus::Empty,
                            "round43_complete_lookahead_partition_infeasible",
                            &close_reason)) {
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "round43_infeasible_child_close_failed:" +
                            close_reason;
                        break;
                    }
                    backend->discardLeaf(children[index].id);
                }
                events << elapsedTelemetry() << ",round43_atomic_split,"
                    << bounded.id << ',' << bounded.gamma_L << ','
                    << bounded.gamma_U << ",replaced,"
                    << scheduler.globalLowerBound() << ',' << verified_ub
                    << ',' << csvField(refinement.reason) << '\n';
                round43_reuse_ledger.flush();
                continue;
            }

            ++result.external_gini_tree_declined_split_count;
            for (const std::string& lookahead_id : lookahead_ids) {
                backend->discardLeaf(lookahead_id);
                runtime.erase(lookahead_id);
            }
            if (!current_facets.empty()) {
                backend->discardLeaf(bounded.id);
                selected_state.artifact_ready = false;
                selected_state.artifact = CanonicalCompactModelArtifact{};
                selected_state.artifact_incumbent_epoch = -1;
                selected_state.lp_complete = false;
                selected_state.lp_incumbent_epoch = -1;
                selected_state.round43_inherited_facets =
                    propagated_facets;
                if (!ensureArtifact(bounded, selected_state)) {
                    if (!global_deadline_stop) hard_failure = true;
                    break;
                }
            }
            events << elapsedTelemetry()
                << ",round43_exact_parent_selected," << bounded.id << ','
                << bounded.gamma_L << ',' << bounded.gamma_U << ",open,"
                << scheduler.globalLowerBound() << ',' << verified_ub << ','
                << csvField(refinement.split && !midpoint_splittable
                    ? "numeric_midpoint_terminal_exact_parent"
                    : refinement.reason) << '\n';
        }

        const bool retained175 = options.round174_am_parent == "s" &&
            r175::retainAm(selected_state.retained_am_generation,selected_state.artifact_generation,
                selected_state.artifact_incumbent_epoch,incumbent_epoch,
                selected_state.artifact.gamma_L==bounded.gamma_L && selected_state.artifact.gamma_U==bounded.gamma_U);
        bool defer175=false;
        const bool round37_force_prefinement =
            round37_pilot_prefinement_pending &&
            bounded.id == round37_pilot_selection.leaf_id;
        if (!round127Md() && !(options.round65_budget && selected_state.round65_core_due) && !options.round59_single_mip && c6_nonblocking && !round43_active && !round44_active &&
            !round37_force_prefinement && !build175.building && !r175::rootOnly(schedule175)) {
            traceChoice("frontier", bounded, selected_state);
            const C6FrontierDecision frontier =
                evaluateC6FrontierDecision(
                    bounded.lower_bound,
                    otherRelevantBounds(bounded.id),
                    scheduler.certificateTolerance(),
                    schedule175==r175::Schedule::repeat ? false : selected_state.c6_frontier_milestone_reached);
            if (!frontier.valid) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "c6_frontier_decision_invalid:" + frontier.reason;
                break;
            }
            if (frontier.requeue_without_native) {
                ++result.external_gini_tree_parent_lp_requeue_count;
                ++result.external_gini_tree_child_lookahead_avoided_count;
                events << elapsedTelemetry() << ",parent_lp_requeue,"
                       << bounded.id << ',' << bounded.gamma_L << ','
                       << bounded.gamma_U << ",open,"
                       << scheduler.globalLowerBound() << ',' << verified_ub
                       << ',' << csvField(frontier.reason) << '\n';
                writeGlobalTrace(
                    processElapsedSeconds(options), elapsedTelemetry(),
                    "parent_lp_requeue", bounded.id, bounded.lower_bound,
                    otherRelevantMinimum(bounded.id),
                    "c6_selected_leaf_no_longer_controlling");
                continue;
            }
            bool launch175=frontier.run_native_target;
            if (launch175 && schedule175!=r175::Schedule::original) {
                const bool can_probe=!retained175 && !build175.frozen() &&
                    legacyAdaptiveSplitEligible(bounded.gamma_L,bounded.gamma_U,bounded.split_depth,
                                                controller_maximum_split_depth,controller_minimum_interval_width);
                launch175=r175::permitNext(schedule175,can_probe,selected_state.milestones,
                                           frontier.native_bound_target,scheduler.certificateTolerance());
                defer175=!launch175 && schedule175==r175::Schedule::am_first;
                parent_trace<<"{\"event\":\"competition\",\"process_s\":"<<processElapsedSeconds(options)
                            <<",\"leaf\":"<<std::quoted(bounded.id)<<",\"epoch\":"<<incumbent_epoch
                            <<",\"target\":"<<frontier.native_bound_target<<",\"can_probe\":"<<can_probe
                            <<",\"launch\":"<<launch175<<",\"defer\":"<<defer175
                            <<",\"successes\":"<<selected_state.milestones.count<<"}\n"<<std::flush;
            }
            if (launch175) {
                const C6TargetDisposition disposition =
                    runC6NativeTarget(
                        bounded, selected_state,
                        frontier.native_bound_target, "next_leaf",
                        "c6_next_strict_frontier_bound_reached_requeue");
                if (disposition == C6TargetDisposition::Failed) {
                    hard_failure = true;
                    break;
                }
                if (disposition == C6TargetDisposition::Deadline) break;
                continue;
            }
            if (!frontier.allow_child_lookahead && !frontier.run_native_target) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "c6_frontier_decision_has_no_action";
                break;
            }
        }
        if (c5_bound_target && selected_state.c5_split_pending) {
            std::string reason;
            if (!scheduler.splitLeafAtomically(
                    bounded.id, selected_state.c5_pending_children, &reason)) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "c5_delayed_atomic_split_failed:" + reason;
                break;
            }
            ++result.external_gini_tree_split_count;
            backend->discardLeaf(bounded.id);
            for (const ControllingLeaf& child :
                    selected_state.c5_pending_children) {
                if (runtime[child.id].lp.infeasible) {
                    if (!scheduler.setStatus(
                            child.id, ControllingLeafStatus::Empty,
                            "complete_child_lp_infeasible", &reason)) {
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "c5_delayed_infeasible_child_closure_failed:" +
                            reason;
                        break;
                    }
                    backend->discardLeaf(child.id);
                }
            }
            if (hard_failure) break;
            selected_state.c5_split_pending = false;
            events << elapsedTelemetry() << ",atomic_split," << bounded.id
                   << ',' << bounded.gamma_L << ',' << bounded.gamma_U
                   << ",replaced," << scheduler.globalLowerBound() << ','
                   << verified_ub << ','
                   << csvField(
                          "c5_parent_native_target_reached_delayed_split")
                   << '\n';
            writeGlobalTrace(
                processElapsedSeconds(options), elapsedTelemetry(),
                "split", bounded.id,
                std::numeric_limits<double>::infinity(),
                scheduler.globalLowerBound(),
                "c5_parent_native_target_reached_delayed_atomic_split");
            continue;
        }
        const bool current_am_retained = retained175 || build175.frozen() || skip_epoch_lp || schedule175==r175::Schedule::flat;
        const bool eligible = !current_am_retained && !round127Md() && !(options.round65_budget && selected_state.round65_core_due) &&
            !options.round59_single_mip && !round43_active && !round44_active &&
            ((!round40_coarse_start ||
             round40_geometry.adaptive_refinement) &&
            legacyAdaptiveSplitEligible(
                bounded.gamma_L, bounded.gamma_U, bounded.split_depth,
                controller_maximum_split_depth,
                controller_minimum_interval_width));
        bool split_parent = false;
        if (eligible) {
            Round90LpGSplitGeometry round90_choice;
            std::string round90_fallback_reason = "not_candidate";
            if (options.round90_lp_g_split) {
                const auto expected_parent_path = artifact_dir / "models" /
                    (bounded.id + "_epoch_" + std::to_string(incumbent_epoch) +
                     "_generation_" + std::to_string(selected_state.artifact_generation) + ".lp");
                if (!selected_state.artifact_ready ||
                    !selected_state.artifact.written ||
                    selected_state.artifact_incumbent_epoch != incumbent_epoch ||
                    selected_state.artifact.gamma_L != bounded.gamma_L ||
                    selected_state.artifact.gamma_U != bounded.gamma_U ||
                    selected_state.artifact.path != expected_parent_path ||
                    selected_state.artifact.sha256.empty() ||
                    !std::filesystem::exists(selected_state.artifact.path) ||
                    fileSha256(selected_state.artifact.path) !=
                        selected_state.artifact.sha256 ||
                    (selected_state.lp_complete &&
                     (selected_state.lp_incumbent_epoch != incumbent_epoch ||
                      selected_state.lp_artifact_sha256 !=
                          selected_state.artifact.sha256 ||
                      selected_state.lp_gamma_L != bounded.gamma_L ||
                      selected_state.lp_gamma_U != bounded.gamma_U))) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round90_parent_lp_artifact_identity_mismatch:" + bounded.id;
                    break;
                }
                const bool current_optimal_parent_g =
                    selected_state.lp_complete &&
                    selected_state.lp.terminal_valid &&
                    selected_state.lp.optimal &&
                    !selected_state.lp.infeasible &&
                    selected_state.round43_lp_g_available &&
                    selected_state.lp_incumbent_epoch == incumbent_epoch;
                round90_choice = selectRound90LpGSplitGeometry(
                    bounded.gamma_L, bounded.gamma_U,
                    current_optimal_parent_g, selected_state.round43_lp_g);
                round90_fallback_reason = !current_optimal_parent_g
                    ? "parent_lp_g_not_current_optimal_available"
                    : (!std::isfinite(selected_state.round43_lp_g)
                        ? "nonfinite_parent_lp_g"
                        : (!(bounded.gamma_L < selected_state.round43_lp_g &&
                             selected_state.round43_lp_g < bounded.gamma_U)
                            ? "parent_lp_g_not_strict_interior" : "none"));
            }
            const auto geometry = options.round90_lp_g_split
                ? round90_choice.children
                : splitLegacyFrontierInterval(
                    bounded.gamma_L, bounded.gamma_U,
                    controller_split_factor);
            if (options.round90_lp_g_split &&
                (!round90_choice.valid || geometry.size() != 2 ||
                 !std::isfinite(bounded.gamma_L) ||
                 !std::isfinite(round90_choice.split_point) ||
                 !std::isfinite(bounded.gamma_U) ||
                 !(bounded.gamma_L < round90_choice.split_point &&
                   round90_choice.split_point < bounded.gamma_U) ||
                 geometry[0].lower != bounded.gamma_L ||
                 geometry[0].upper != round90_choice.split_point ||
                 geometry[1].lower != round90_choice.split_point ||
                 geometry[1].upper != bounded.gamma_U)) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round90_exact_child_geometry_invalid:" + bounded.id;
                break;
            }
            if (geometry.size() != 2 || !exactIntervalCoverage(
                    {bounded.gamma_L, bounded.gamma_U}, geometry,
                    scheduler.certificateTolerance())) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    options.round90_lp_g_split
                        ? "round90_child_interval_coverage_failed"
                        : "paper_midpoint_child_coverage_failed";
                break;
            }
            std::vector<ControllingLeaf> children;
            children.reserve(2);
            for (std::size_t index = 0; index < geometry.size(); ++index) {
                ControllingLeaf child;
                child.id = bounded.id + "." + std::to_string(index);
                child.parent_id = bounded.id;
                child.child_index = static_cast<int>(index);
                child.split_depth = bounded.split_depth + 1;
                child.gamma_L = geometry[index].lower;
                child.gamma_U = geometry[index].upper;
                child.base_lower_bound = bounded.lower_bound;
                child.lower_bound = bounded.lower_bound;
                child.lower_bound_sources = {"inherited_parent_lp_bound"};
                child.cutoff = bounded.cutoff;
                children.push_back(child);
            }
            const long long round90_choice_epoch = incumbent_epoch;
            const long long round90_parent_lp_epoch =
                selected_state.lp_incumbent_epoch;
            const long long round90_parent_artifact_epoch =
                selected_state.artifact_incumbent_epoch;
            const std::string round90_parent_lp_sha =
                selected_state.lp_artifact_sha256;
            const std::string round90_parent_artifact_sha =
                selected_state.artifact.sha256;
            auto writeRound90Choice = [&](const std::string& phase,
                                          const std::string& cache_verdict,
                                          const std::string& completion_status) {
                if (!options.round90_lp_g_split) return;
                round90_split_ledger
                    << csvField(phase) << ',' << csvField(bounded.id) << ','
                    << bounded.gamma_L << ',' << bounded.gamma_U << ','
                    << bounded.split_depth << ',' << round90_choice_epoch << ','
                    << round90_parent_lp_epoch << ','
                    << round90_parent_artifact_epoch << ','
                    << csvField(round90_parent_lp_sha) << ','
                    << csvField(round90_parent_artifact_sha) << ','
                    << selected_state.lp_complete << ','
                    << selected_state.lp.terminal_valid << ','
                    << selected_state.lp.optimal << ','
                    << selected_state.lp.infeasible << ','
                    << selected_state.round43_lp_g_available << ',';
                if (selected_state.round43_lp_g_available)
                    round90_split_ledger << selected_state.round43_lp_g;
                round90_split_ledger << ',' << round90_choice.midpoint << ','
                    << round90_choice.split_point << ','
                    << csvField(round90_choice.used_parent_g
                        ? "current_optimal_parent_lp_g"
                        : "legacy_midpoint_fallback") << ','
                    << csvField(round90_fallback_reason) << ','
                    << csvField(children[0].id) << ','
                    << children[0].gamma_L << ',' << children[0].gamma_U << ','
                    << csvField(children[1].id) << ','
                    << children[1].gamma_L << ',' << children[1].gamma_U << ','
                    << csvField(cache_verdict);
                for (const ControllingLeaf& child : children) {
                    const auto it = runtime.find(child.id);
                    if (it == runtime.end()) {
                        round90_split_ledger << ",,,,,,";
                        continue;
                    }
                    const PaperLeafRuntime& state = it->second;
                    round90_split_ledger << ',' << state.lp_incumbent_epoch
                        << ',' << csvField(state.lp_artifact_sha256)
                        << ',' << state.lp.terminal_valid
                        << ',' << state.lp.optimal
                        << ',' << state.lp.infeasible << ',';
                    if (state.lp.bound_available)
                        round90_split_ledger << state.lp.lower_bound;
                }
                round90_split_ledger << ',' << csvField(completion_status)
                                     << '\n';
                round90_split_ledger.flush();
                if (!round90_split_ledger) {
                    throw std::runtime_error(
                        "round90_split_choice_ledger_write_failed");
                }
            };
            if (options.round90_lp_g_split && !round90_split_ledger) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "round90_split_choice_ledger_unavailable";
                break;
            }
            writeRound90Choice("proposal", "pending", "child_lp_not_started");
            const bool reuse_c6_children =
                c6_nonblocking && selected_state.c6_children_ready;
            std::string round90_cache_verdict = reuse_c6_children
                ? "identity_check_pending" : "new_child_lp_required";
            if (reuse_c6_children) {
                if (selected_state.c6_cached_children.size() != 2) {
                    writeRound90Choice("cache_check", "invalid_count",
                                       "identity_failure");
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "c6_cached_child_count_invalid:" + bounded.id;
                    break;
                }
                if (options.round90_lp_g_split) {
                    bool cache_identity_valid = true;
                    std::string cache_identity_reason = "none";
                    for (std::size_t index = 0; index < 2; ++index) {
                        const ControllingLeaf& cached =
                            selected_state.c6_cached_children[index];
                        const ControllingLeaf& proposed = children[index];
                        const auto state_it = runtime.find(proposed.id);
                        if (state_it == runtime.end()) {
                            cache_identity_valid = false;
                            cache_identity_reason = "cached_child_runtime_missing";
                            break;
                        }
                        const PaperLeafRuntime& state = state_it->second;
                        const auto expected_child_path = artifact_dir / "models" /
                            (proposed.id + "_epoch_" + std::to_string(incumbent_epoch) +
                             "_generation_" + std::to_string(state.artifact_generation) + ".lp");
                        if (state.artifact.path != expected_child_path) {
                            cache_identity_valid = false;
                            cache_identity_reason = "cached_child_model_path_mismatch";
                            break;
                        }
                        Round90LpGCachedChildIdentity identity;
                        identity.id = cached.id;
                        identity.parent_id = cached.parent_id;
                        identity.child_index = cached.child_index;
                        identity.split_depth = cached.split_depth;
                        identity.leaf_interval = {cached.gamma_L, cached.gamma_U};
                        identity.artifact_interval = {
                            state.artifact.gamma_L, state.artifact.gamma_U};
                        identity.lp_interval = {state.lp_gamma_L, state.lp_gamma_U};
                        identity.artifact_epoch = state.artifact_incumbent_epoch;
                        identity.lp_epoch = state.lp_incumbent_epoch;
                        identity.artifact_ready = state.artifact_ready;
                        identity.artifact_written = state.artifact.written;
                        identity.lp_complete = state.lp_complete;
                        identity.lp_terminal_valid = state.lp.terminal_valid;
                        identity.lp_optimal = state.lp.optimal;
                        identity.lp_infeasible = state.lp.infeasible;
                        identity.artifact_sha256 = state.artifact.sha256;
                        identity.lp_artifact_sha256 = state.lp_artifact_sha256;
                        if (state.artifact_ready &&
                            std::filesystem::exists(state.artifact.path)) {
                            identity.observed_file_sha256 =
                                fileSha256(state.artifact.path);
                        }
                        if (!validRound90LpGCachedChild(
                                identity, proposed.id, bounded.id,
                                proposed.child_index, proposed.split_depth,
                                {proposed.gamma_L, proposed.gamma_U},
                                incumbent_epoch, &cache_identity_reason)) {
                            cache_identity_valid = false;
                            break;
                        }
                    }
                    if (!cache_identity_valid) {
                        writeRound90Choice("cache_check", "identity_mismatch",
                                           "identity_failure");
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "round90_cached_child_identity_mismatch:" +
                            bounded.id + ":" + cache_identity_reason;
                        break;
                    }
                    round90_cache_verdict = "reused_identity_verified";
                }
                children = selected_state.c6_cached_children;
                for (ControllingLeaf& child : children) {
                    child.base_lower_bound = std::max(
                        child.base_lower_bound, bounded.lower_bound);
                    child.lower_bound = std::max(
                        child.lower_bound, bounded.lower_bound);
                    child.cutoff = bounded.cutoff;
                    child.lower_bound_sources.push_back(
                        "inherited_requeued_parent_native_bound");
                }
                ++result.external_gini_tree_child_lookahead_reuse_count;
                events << elapsedTelemetry() << ",child_lp_reuse,"
                       << bounded.id << ',' << bounded.gamma_L << ','
                       << bounded.gamma_U << ",open,"
                       << scheduler.globalLowerBound() << ',' << verified_ub
                       << ',' << csvField(
                              "c6_cached_complete_child_lp_pair_reused")
                       << '\n';
            }
            // Child LPs are structural lookahead events. They are evaluated
            // completely before the scheduler sees either child, preserving
            // atomic parent replacement.
            bool round65_unknown_child = false;
            if (!reuse_c6_children) for (ControllingLeaf& child : children) {
                if (options.round65_budget && !proof_budget.grant(globalDeadlineRemaining()).allowed()) {
                    round65_unknown_child = true;
                    break;
                }
                std::string add_reason;
                ControllingLeafScheduler isolated(
                    scheduler.certificateTolerance());
                if (!isolated.addLeaf(child, &add_reason)) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "paper_child_precheck_failed:" + add_reason;
                    break;
                }
                // solveLp merges into the supplied scheduler, so evaluate a
                // child copy directly here and defer the inherited merge until
                // the atomic split below.
                PaperLeafRuntime& child_state = runtime[child.id];
                if (options.round90_lp_g_split &&
                    child_state.artifact_ready &&
                    child_state.artifact_incumbent_epoch == incumbent_epoch &&
                    (child_state.artifact.gamma_L != child.gamma_L ||
                     child_state.artifact.gamma_U != child.gamma_U ||
                     child_state.artifact.path != artifact_dir / "models" /
                         (child.id + "_epoch_" + std::to_string(incumbent_epoch) +
                          "_generation_" + std::to_string(child_state.artifact_generation) + ".lp") ||
                     (child_state.lp_complete &&
                      (child_state.lp_incumbent_epoch != incumbent_epoch ||
                       child_state.lp_gamma_L != child.gamma_L ||
                       child_state.lp_gamma_U != child.gamma_U ||
                       child_state.lp_artifact_sha256 !=
                           child_state.artifact.sha256)))) {
                    writeRound90Choice("child_artifact_check",
                                       "same_epoch_geometry_mismatch",
                                       "identity_failure");
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round90_existing_child_artifact_geometry_mismatch:" +
                        child.id;
                    break;
                }
                if (!ensureArtifact(child, child_state)) {
                    if (options.round90_lp_g_split && !global_deadline_stop)
                        hard_failure = true;
                    break;
                }
                const double remaining = globalDeadlineRemaining();
                if (remaining <= 0.0) {
                    stopAtDeadline();
                    break;
                }
                FixedIntervalMipRequest request;
                request.interval_mip_policy =
                    options.external_gini_interval_mip_policy;
                request.solve_kind =
                    FixedIntervalSolveKind::PaperLpRelaxation;
                request.leaf_id = child.id;
                request.gamma_L = child.gamma_L;
                request.gamma_U = child.gamma_U;
                request.verified_cutoff =
                    c6_nonblocking ? verified_ub : verified_seed.objective;
                request.global_deadline_remaining_seconds = remaining;
                request.new_leaf = true;
                request.canonical_model_path = child_state.artifact.path;
                request.canonical_model_fingerprint = child_state.artifact.sha256;
                request.canonical_model_scope = child_state.artifact.model_scope;
                request.canonical_row_signature = child_state.artifact.row_signature;
                request.native_log_path = artifact_dir / "native_logs" /
                    (child.id + "_lp.gurobi.log");
                request.incremental_model_reuse_enabled =
                    incremental_model_reuse;
                request.retain_model_after_solve =
                    incremental_model_reuse;
                request.capture_lp_primal_dual_evidence = round49_active;
                const FixedIntervalMipOutcome outcome = solveBudgeted(request);
                if (outcome.attempted) optimize << child.id << ",LP," << csvField(outcome.native_status)
                         << ',' << outcome.optimize_return_code << ',' << remaining
                         << ',' << outcome.solver_runtime_seconds << ','
                         << outcome.work << ',' << outcome.nodes << ','
                         << outcome.simplex_iterations << ','
                         << outcome.barrier_iterations << ',' << outcome.memory_gb
                         << ',' << child_state.artifact.sha256 << ','
                         << outcome.in_memory_model_reused << ','
                         << outcome.integer_domain_restored << ','
                         << csvField(outcome.basis_reuse_status) << ','
                         << csvField(outcome.native_log_path) << '\n';
                if (outcome.optional_unknown) {
                    round65_unknown_child = true;
                    child_state.lp = PaperLpResult{};
                    child_state.lp.lower_bound = bounded.lower_bound;
                    break;
                }
                if (outcome.interrupted) {
                    stopAtDeadline();
                    break;
                }
                child_state.lp.terminal_valid = outcome.lp_terminal_valid &&
                    outcome.exact_zero_gap_roundtrip &&
                    outcome.model_fingerprint_matches_request &&
                    outcome.feasibility_consistency_gate;
                child_state.lp.optimal = outcome.optimal;
                child_state.lp.infeasible = outcome.infeasible;
                child_state.lp.bound_available = outcome.native_bound_available;
                child_state.lp.lower_bound = outcome.native_bound;
                copyLpPrimalDualEvidence(outcome, child_state.lp);
                child_state.lp_complete = child_state.lp.terminal_valid;
                child_state.lp_incumbent_epoch =
                    child_state.lp_complete ? incumbent_epoch : -1;
                child_state.lp_artifact_sha256 = child_state.lp_complete
                    ? child_state.artifact.sha256 : std::string{};
                child_state.lp_gamma_L = child.gamma_L;
                child_state.lp_gamma_U = child.gamma_U;
                lp_ledger << child.id << ',' << csvField(child.parent_id) << ','
                          << child.split_depth << ',' << child.gamma_L << ','
                          << child.gamma_U << ',' << child_state.lp.terminal_valid
                          << ',' << child_state.lp.optimal << ','
                          << child_state.lp.infeasible << ','
                          << child_state.lp.bound_available << ','
                          << child_state.lp.lower_bound << ','
                          << csvField(outcome.native_status) << ',' << outcome.work
                          << ',' << elapsedTelemetry() << '\n';
                writeGlobalTrace(
                    processElapsedSeconds(options), elapsedTelemetry(),
                    "child_lp_completion", child.id,
                    child_state.lp.infeasible
                        ? std::numeric_limits<double>::infinity()
                        : std::max(
                            bounded.lower_bound, child_state.lp.lower_bound),
                    scheduler.globalLowerBound(),
                    child_state.lp.infeasible
                        ? "complete_speculative_child_lp_infeasible"
                        : "complete_speculative_child_lp_optimal");
                if (!child_state.lp_complete) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        outcome.failure_reason == "none"
                            ? "child_lp_not_terminal_valid:" + child.id
                            : outcome.failure_reason;
                    break;
                }
                if (child_state.lp.optimal) {
                    child.base_lower_bound = std::max(
                        bounded.lower_bound, child_state.lp.lower_bound);
                    child.lower_bound = child.base_lower_bound;
                    child.lower_bound_sources.push_back(
                        "optimal_complete_child_lp_relaxation");
                }
            }
            if (options.round90_lp_g_split) {
                bool complete_pair = true;
                for (const ControllingLeaf& child : children) {
                    const auto it = runtime.find(child.id);
                    complete_pair = complete_pair && it != runtime.end() &&
                        it->second.lp_complete &&
                        it->second.lp_incumbent_epoch == round90_choice_epoch &&
                        it->second.lp.terminal_valid;
                }
                writeRound90Choice(
                    "child_lp_status", round90_cache_verdict,
                    hard_failure ? "failure" :
                    global_deadline_stop ? "deadline_unknown" :
                    round65_unknown_child ? "optional_unknown" :
                    complete_pair ? "complete_pair" : "incomplete_unknown");
            }
            if (hard_failure || global_deadline_stop) break;
            if (round65_unknown_child) {
                // No replacement transaction occurred: the complete parent is
                // still authoritative, even if one child has an empty proof.
                // Force its exact MIP on re-entry, without repeating lookahead.
                selected_state.round65_core_due = true;
                for (const auto& child : children) backend->discardLeaf(child.id);
                events << elapsedTelemetry() << ",optional_unknown_parent_retained," << bounded.id
                    << ',' << bounded.gamma_L << ',' << bounded.gamma_U << ",open,"
                    << scheduler.globalLowerBound() << ',' << verified_ub << ",core_due\n";
                continue;
            }
            if (c6_nonblocking && !reuse_c6_children) {
                selected_state.c6_children_ready = true;
                selected_state.c6_cached_children = children;
            }
            const PaperLpSplitDecision split = evaluatePaperLpSplitDecision(
                bounded.lower_bound, runtime[children[0].id].lp,
                runtime[children[1].id].lp,
                scheduler.certificateTolerance());
            const C5BoundTargetSplitDecision c5_split = c5_bound_target
                ? evaluateC5BoundTargetSplitDecision(
                      bounded.lower_bound, verified_ub,
                      runtime[children[0].id].lp,
                      runtime[children[1].id].lp,
                      kRound30C5NormalizedSplitThreshold,
                      scheduler.certificateTolerance())
                : C5BoundTargetSplitDecision{};
            C6CurrentSplitDecision c6_split = c6_nonblocking
                ? (round47_active
                    ? evaluateC6AdaptiveMassSplitDecision(
                          bounded.lower_bound, verified_ub,
                          runtime[children[0].id].lp,
                          runtime[children[1].id].lp,
                          controller_split_threshold,
                          scheduler.certificateTolerance(),
                          round47_contraction)
                    : (round36_causal
                    ? evaluateC6CurrentSplitDecision(
                          bounded.lower_bound, verified_ub,
                          decomposition_anchor_launch,
                          options.round36_c6_split_normalization,
                          runtime[children[0].id].lp,
                          runtime[children[1].id].lp,
                          options.c6_normalized_split_threshold,
                          scheduler.certificateTolerance())
                    : evaluateC6CurrentSplitDecision(
                          bounded.lower_bound, verified_ub,
                          runtime[children[0].id].lp,
                          runtime[children[1].id].lp,
                          options.c6_normalized_split_threshold,
                          scheduler.certificateTolerance())))
                : C6CurrentSplitDecision{};
            AMFFormulationProfile round48_profile;
            K1AMFDecision round48_decision;
            bool round48_decision_available = false;
            Round49RCDomainProfile round49_profile;
            K1AMRCDecision round49_decision;
            bool round49_decision_available = false;
            if (round48_active && c6_split.valid &&
                !runtime[children[0].id].lp.infeasible &&
                !runtime[children[1].id].lp.infeasible) {
                round48_profile = buildRound48AMFFormulationProfile(
                    selected_state.artifact.path,
                    runtime[children[0].id].artifact.path,
                    runtime[children[1].id].artifact.path,
                    scheduler.certificateTolerance());
                round48_decision = evaluateK1AMFDecision(
                    c6_split, round48_profile, kRound48K1AMFTau);
                round48_decision_available = true;
                if (!round48_decision.valid) {
                    c6_split.valid = false;
                    c6_split.reason = round48_decision.reason;
                } else {
                    applyK1AMFDecision(c6_split, round48_decision);
                    ++result.round48_amf_decision_count;
                    result.round48_amf_max_eligible_variable_count = std::max(
                        result.round48_amf_max_eligible_variable_count,
                        round48_profile.eligible_variable_count);
                    if (round48_decision.rescue_activated) {
                        ++result.round48_amf_rescue_count;
                    }
                    if (round48_decision.fallback_to_am) {
                        ++result.round48_amf_invalid_profile_fallback_count;
                    }
                }
            }
            if (round49_active && c6_split.valid &&
                !runtime[children[0].id].lp.infeasible &&
                !runtime[children[1].id].lp.infeasible) {
                round49_profile = buildRound49RCDomainProfile(
                    selected_state.lp,
                    runtime[children[0].id].lp,
                    runtime[children[1].id].lp,
                    verified_ub, scheduler.certificateTolerance());
                round49_decision = evaluateK1AMRCDecision(
                    c6_split, round49_profile, options.round49_k1_am_rc,
                    scheduler.certificateTolerance());
                round49_decision_available = true;
                if (!round49_decision.valid) {
                    c6_split.valid = false;
                    c6_split.reason = round49_decision.reason;
                } else {
                    applyK1AMRCDecision(c6_split, round49_decision);
                    ++result.round49_rc_decision_count;
                    if (round49_profile.valid) {
                        ++result.round49_rc_valid_decision_count;
                    }
                    result.round49_rc_max_primitive_variable_count = std::max(
                        result.round49_rc_max_primitive_variable_count,
                        round49_profile.primitive_variable_count);
                    if (round49_decision.rescue_activated) {
                        ++result.round49_rc_rescue_count;
                    }
                    if (round49_decision.fallback_to_am) {
                        ++result.round49_rc_invalid_profile_fallback_count;
                    }
                }
            }
            if (round48_counterfactual_active && c6_split.valid) {
                const bool target_state =
                    bounded.id == options.round48_counterfactual_interval;
                const std::string descendant_prefix =
                    options.round48_counterfactual_interval + ".";
                const bool target_descendant = bounded.id.rfind(
                    descendant_prefix, 0) == 0;
                if (target_state && !round48_counterfactual_forced) {
                    if (runtime[children[0].id].lp.infeasible ||
                        runtime[children[1].id].lp.infeasible) {
                        c6_split.valid = false;
                        c6_split.reason =
                            "round48_counterfactual_target_has_infeasible_child";
                    } else if (options.round48_counterfactual_mode ==
                               "midpoint") {
                        c6_split.split_immediately = true;
                        c6_split.run_child_bound_target = false;
                        c6_split.launch_exact_closure = false;
                        c6_split.child_infeasibility_trigger = false;
                        c6_split.reason =
                            "round48_counterfactual_forced_single_midpoint";
                    } else {
                        const double child_target = std::min(
                            runtime[children[0].id].lp.lower_bound,
                            runtime[children[1].id].lp.lower_bound);
                        const bool strict = child_target >
                            bounded.lower_bound +
                                scheduler.certificateTolerance();
                        c6_split.split_immediately = false;
                        c6_split.run_child_bound_target = strict;
                        c6_split.launch_exact_closure = !strict;
                        c6_split.child_bound_target = child_target;
                        c6_split.child_infeasibility_trigger = false;
                        c6_split.reason = strict
                            ? "round48_counterfactual_forced_retain_native_target"
                            : "round48_counterfactual_forced_retain_exact_close";
                    }
                    round48_counterfactual_forced = c6_split.valid;
                    result.round48_counterfactual_performed = c6_split.valid;
                } else if (round48_counterfactual_forced &&
                           options.round48_counterfactual_mode == "midpoint" &&
                           target_descendant) {
                    c6_split.split_immediately = false;
                    c6_split.run_child_bound_target = false;
                    c6_split.launch_exact_closure = true;
                    c6_split.contract_single_child = false;
                    c6_split.close_parent_infeasible = false;
                    c6_split.child_infeasibility_trigger = false;
                    c6_split.reason =
                        "round48_counterfactual_descendant_split_forbidden";
                    ++result.
                        round48_counterfactual_descendant_split_suppression_count;
                }
            }
            if (c6_nonblocking &&
                controller_coarse_policy == "k1-adaptive-decisive" &&
                c6_split.valid) {
                const bool decisive_child_evidence =
                    c6_split.child_infeasibility_trigger ||
                    c6_split.post_split_lower_bound >=
                        verified_ub - scheduler.certificateTolerance();
                c6_split.split_immediately = decisive_child_evidence;
                c6_split.run_child_bound_target = false;
                c6_split.launch_exact_closure = !decisive_child_evidence;
                c6_split.reason = decisive_child_evidence
                    ? "round40_decisive_child_infeasibility_or_cutoff_split"
                    : "round40_nondecisive_child_evidence_close_parent";
            }
            const bool decision_valid =
                round37_force_prefinement
                    ? c6_split.valid
                    : (c6_nonblocking
                    ? c6_split.valid
                    : (c5_bound_target ? c5_split.valid : split.valid));
            const bool split_immediately =
                round37_force_prefinement ||
                (c6_nonblocking
                    ? c6_split.split_immediately
                    : (c5_bound_target ? c5_split.split_immediately
                                       : split.should_split));
            const bool contract_single_child = c6_nonblocking &&
                c6_split.contract_single_child;
            const bool close_parent_infeasible = c6_nonblocking &&
                c6_split.close_parent_infeasible;
            const bool child_infeasibility_trigger =
                c6_nonblocking
                    ? c6_split.child_infeasibility_trigger
                    : (c5_bound_target
                        ? c5_split.child_infeasibility_trigger
                        : split.child_infeasibility_trigger);
            const double post_split_bound =
                c6_nonblocking
                    ? c6_split.post_split_lower_bound
                    : (c5_bound_target ? c5_split.post_split_lower_bound
                                       : split.post_split_lower_bound);
            const std::string split_reason =
                round37_force_prefinement
                    ? "round37_pilot_weakest_midpoint_prefinement"
                    : (c6_nonblocking
                    ? c6_split.reason
                    : (c5_bound_target ? c5_split.reason : split.reason));
            bound_ledger << bounded.id << ',' << bounded.lower_bound << ','
                         << children[0].id << ','
                         << runtime[children[0].id].lp.lower_bound << ','
                         << runtime[children[0].id].lp.infeasible << ','
                         << children[1].id << ','
                         << runtime[children[1].id].lp.lower_bound << ','
                         << runtime[children[1].id].lp.infeasible << ','
                         << post_split_bound << ','
                         << scheduler.certificateTolerance() << ','
                         << csvField(split_reason) << '\n';
            split_ledger << bounded.id << ",true," << decision_valid << ','
                         << split_immediately << ','
                         << child_infeasibility_trigger << ','
                         << (!c5_bound_target && !c6_nonblocking &&
                             split.strict_bound_improvement_trigger)
                         << ',';
            if (c6_nonblocking &&
                std::isfinite(c6_split.normalized_disjunction_gain)) {
                split_ledger << c6_split.normalized_disjunction_gain;
            } else if (c5_bound_target &&
                       std::isfinite(
                           c5_split.normalized_disjunction_gain)) {
                split_ledger << c5_split.normalized_disjunction_gain;
            }
            split_ledger << ',';
            if (c6_nonblocking &&
                c6_split.run_child_bound_target) {
                split_ledger << c6_split.child_bound_target;
            } else if (c5_bound_target &&
                       c5_split.run_parent_bound_target_phase) {
                split_ledger << c5_split.parent_native_bound_target;
            }
            split_ledger << ','
                         << ((c6_nonblocking &&
                              c6_split.run_child_bound_target) ||
                             (c5_bound_target &&
                              c5_split.run_parent_bound_target_phase))
                         << ',' << csvField(split_reason) << ',';
            if (c6_nonblocking && std::isfinite(c6_split.b_plus)) {
                split_ledger << c6_split.b_plus;
            }
            split_ledger << ',';
            if (c6_nonblocking && std::isfinite(c6_split.eta_proof)) {
                split_ledger << c6_split.eta_proof;
            }
            split_ledger << ',';
            if (c6_nonblocking && std::isfinite(c6_split.eta_anchor)) {
                split_ledger << c6_split.eta_anchor;
            }
            split_ledger << ',';
            if (c6_nonblocking) {
                split_ledger << csvField(c6_split.normalization_source)
                             << ',' << c6_split.normalization_upper_bound;
            } else {
                split_ledger << ',';
            }
            split_ledger << '\n';
            if (c6_nonblocking && c6_split.valid) {
                ++c6_decision_sequence;
                const int c6_initial_k0 = round40_coarse_start
                    ? controller_initial_interval_count : 4;
                const std::string rho_source =
                    options.c6_normalized_split_threshold_explicit
                        ? "explicit" : "implicit-default";
                const std::string threshold_comparison =
                    c6_split.child_infeasibility_trigger
                        ? (round47_active
                            ? (c6_split.contract_single_child
                                ? "strict_one_child_infeasibility_contraction"
                                : (c6_split.close_parent_infeasible
                                    ? "both_children_strictly_infeasible"
                                    : "original_infeasibility_split_preserved"))
                            : "child_infeasibility_independent_of_rho")
                        : (c6_split.launch_exact_closure
                            ? "no_strict_gain"
                            : ((round49_active && round49_decision_available &&
                                round49_decision.rescue_activated)
                                ? "parameter_free_rc_domain_dominance_rescue"
                            : (((round48_active && round48_decision_available)
                                ? round48_decision.s_amf +
                                    round48_decision.score_tolerance >=
                                        kRound48K1AMFTau
                                : (round47_active
                                ? c6_split.adaptive_mass_score +
                                    c6_split.adaptive_score_tolerance >=
                                        controller_split_threshold
                                : c6_split.normalized_disjunction_gain + 1e-15 >=
                                    options.c6_normalized_split_threshold))
                                ? "gain_greater_than_or_equal_to_rho"
                                : "gain_below_rho")));
                const std::string selected_action =
                    c6_split.contract_single_child
                        ? "contract"
                        : (c6_split.close_parent_infeasible
                            ? "infeasible-close"
                    : (c6_split.split_immediately
                        ? "split"
                        : (c6_split.run_child_bound_target
                            ? "native-target" : "exact-close")));
                const std::string coverage_update =
                    c6_split.contract_single_child
                        ? "atomic_parent_replaced_by_feasible_child"
                        : (c6_split.close_parent_infeasible
                            ? "parent_closed_both_children_infeasible"
                            : (c6_split.split_immediately
                                ? "atomic_parent_replaced_by_two_children"
                                : "parent_coverage_retained"));
                c6_split_ledger
                    << c6_decision_sequence << ',' << c6_initial_k0 << ','
                    << options.c6_normalized_split_threshold << ','
                    << csvField(rho_source) << ',' << csvField(bounded.id)
                    << ',' << csvField(bounded.parent_id) << ','
                    << bounded.split_depth << ',' << bounded.gamma_L << ','
                    << bounded.gamma_U << ',' << bounded.lower_bound << ','
                    << csvField(children[0].id) << ',';
                if (!runtime[children[0].id].lp.infeasible) {
                    c6_split_ledger
                        << runtime[children[0].id].lp.lower_bound;
                }
                c6_split_ledger << ','
                    << runtime[children[0].id].lp.infeasible << ','
                    << csvField(children[1].id) << ',';
                if (!runtime[children[1].id].lp.infeasible) {
                    c6_split_ledger
                        << runtime[children[1].id].lp.lower_bound;
                }
                c6_split_ledger << ','
                    << runtime[children[1].id].lp.infeasible << ','
                    << verified_ub << ',';
                if (std::isfinite(
                        c6_split.normalized_disjunction_gain)) {
                    c6_split_ledger
                        << c6_split.normalized_disjunction_gain;
                }
                c6_split_ledger << ','
                    << c6_split.child_infeasibility_trigger << ','
                    << csvField(threshold_comparison) << ','
                    << csvField(selected_action) << ',';
                if (c6_split.run_child_bound_target) {
                    c6_split_ledger << c6_split.child_bound_target;
                }
                c6_split_ledger << ',' << csvField(c6_split.reason) << ','
                    << csvField(coverage_update) << '\n';
                if (round48_active && round48_decision_available) {
                    const std::string run_id =
                        artifact_dir.parent_path().filename().string();
                    std::ostringstream family_counts;
                    for (const auto& item : round48_profile.family_counts) {
                        if (family_counts.tellp() > 0) family_counts << ';';
                        family_counts << item.first << '=' << item.second;
                    }
                    round48_amf_ledger
                        << csvField(run_id) << ',' << csvField(instance.name)
                        << ',' << c6_decision_sequence << ','
                        << csvField(bounded.id) << ','
                        << csvField(bounded.parent_id) << ','
                        << bounded.split_depth << ',' << bounded.gamma_L << ','
                        << bounded.gamma_U << ',' << bounded.lower_bound << ','
                        << runtime[children[0].id].lp.lower_bound << ','
                        << runtime[children[1].id].lp.lower_bound << ','
                        << verified_ub << ',' << round48_decision.g_left << ','
                        << round48_decision.g_right << ','
                        << round48_decision.eta << ',' << round48_decision.mu
                        << ',' << round48_decision.s_am << ','
                        << round48_profile.eligible_variable_count << ','
                        << round48_profile.excluded_gini_variable_count << ','
                        << round48_profile.invalid_variable_count << ','
                        << csvField(family_counts.str()) << ','
                        << round48_decision.phi_left << ','
                        << round48_decision.phi_right << ','
                        << round48_profile.left_min_contraction << ','
                        << round48_profile.left_mean_contraction << ','
                        << round48_profile.left_max_contraction << ','
                        << round48_profile.right_min_contraction << ','
                        << round48_profile.right_mean_contraction << ','
                        << round48_profile.right_max_contraction << ','
                        << round48_profile.fixed_left_count << ','
                        << round48_profile.fixed_right_count << ','
                        << round48_decision.gtilde_left << ','
                        << round48_decision.gtilde_right << ','
                        << round48_decision.eta_hat << ','
                        << round48_decision.s_amf << ','
                        << round48_decision.tau << ','
                        << (round48_decision.s_amf - round48_decision.tau)
                        << ',' << csvField(round48_decision.am_action) << ','
                        << csvField(round48_decision.amf_action) << ','
                        << round48_decision.rescue_activated << ',';
                    if (c6_split.run_child_bound_target) {
                        round48_amf_ledger << c6_split.child_bound_target;
                    }
                    round48_amf_ledger << ',' << csvField(round48_decision.reason)
                        << ',' << round48_decision.profile_valid << ','
                        << csvField(round48_decision.fallback_reason) << ','
                        << csvField(round48_decision.decision_hash) << '\n';
                    round48_strength_ledger
                        << csvField(run_id) << ',' << csvField(instance.name)
                        << ',' << c6_decision_sequence << ','
                        << csvField(bounded.id) << ','
                        << csvField(round48_profile.profile_version) << ','
                        << round48_profile.valid << ','
                        << csvField(round48_profile.failure_reason) << ','
                        << round48_profile.eligible_variable_count << ','
                        << round48_profile.excluded_gini_variable_count << ','
                        << round48_profile.invalid_variable_count << ','
                        << round48_profile.phi_left << ','
                        << round48_profile.phi_right << ','
                        << round48_profile.left_min_contraction << ','
                        << round48_profile.left_mean_contraction << ','
                        << round48_profile.left_max_contraction << ','
                        << round48_profile.right_min_contraction << ','
                        << round48_profile.right_mean_contraction << ','
                        << round48_profile.right_max_contraction << ','
                        << round48_profile.fixed_left_count << ','
                        << round48_profile.fixed_right_count << ','
                        << fileSha256(selected_state.artifact.path) << ','
                        << fileSha256(runtime[children[0].id].artifact.path)
                        << ','
                        << fileSha256(runtime[children[1].id].artifact.path)
                        << '\n';
                    for (const AMFVariableContraction& variable :
                         round48_profile.variables) {
                        round48_registry_ledger
                            << csvField(run_id) << ',' << csvField(instance.name)
                            << ',' << c6_decision_sequence << ','
                            << csvField(bounded.id) << ','
                            << csvField(variable.variable) << ','
                            << csvField(variable.family) << ','
                            << variable.parent_lower << ','
                            << variable.parent_upper << ','
                            << variable.parent_width << ','
                            << variable.width_tolerance << ','
                            << variable.left_lower << ','
                            << variable.left_upper << ','
                            << variable.left_width << ',' << variable.c_left
                            << ',' << variable.right_lower << ','
                            << variable.right_upper << ','
                            << variable.right_width << ',' << variable.c_right
                            << ',' << variable.fixed_left << ','
                            << variable.fixed_right << ",1\n";
                    }
                    round48_model_size_ledger
                        << csvField(run_id) << ',' << csvField(instance.name)
                        << ',' << c6_decision_sequence << ','
                        << csvField(bounded.id) << ','
                        << selected_state.artifact.rows << ','
                        << selected_state.artifact.columns << ','
                        << selected_state.artifact.nonzeros << ','
                        << runtime[children[0].id].artifact.rows << ','
                        << runtime[children[0].id].artifact.columns << ','
                        << runtime[children[0].id].artifact.nonzeros << ','
                        << runtime[children[1].id].artifact.rows << ','
                        << runtime[children[1].id].artifact.columns << ','
                        << runtime[children[1].id].artifact.nonzeros
                        << ",0,0,0\n";
                    round48_amf_ledger.flush();
                    round48_strength_ledger.flush();
                    round48_registry_ledger.flush();
                    round48_model_size_ledger.flush();
                }
                if (round49_active && round49_decision_available) {
                    const std::string run_id =
                        artifact_dir.parent_path().filename().string();
                    const PaperLpResult& left_lp =
                        runtime[children[0].id].lp;
                    const PaperLpResult& right_lp =
                        runtime[children[1].id].lp;
                    const std::string rc_predicted_action =
                        round49_decision.rescue_activated ? "split" : "retain";
                    round49_rc_decision_ledger
                        << csvField(run_id) << ',' << csvField(instance.name)
                        << ',' << c6_decision_sequence << ','
                        << csvField(bounded.id) << ','
                        << csvField(bounded.parent_id) << ','
                        << bounded.split_depth << ',' << bounded.gamma_L << ','
                        << bounded.gamma_U << ','
                        << csvField(selected_state.lp.model_fingerprint) << ','
                        << csvField(left_lp.model_fingerprint) << ','
                        << csvField(right_lp.model_fingerprint) << ','
                        << verified_ub << ',' << bounded.lower_bound << ','
                        << left_lp.lower_bound << ',' << right_lp.lower_bound
                        << ',' << verified_ub << ',' << c6_split.g_left << ','
                        << c6_split.g_right << ',' << c6_split.adaptive_eta
                        << ',' << c6_split.adaptive_mu << ','
                        << c6_split.adaptive_mass_score << ','
                        << selected_state.lp.terminal_valid << ','
                        << selected_state.lp.optimal << ','
                        << left_lp.terminal_valid << ',' << left_lp.optimal
                        << ',' << right_lp.terminal_valid << ','
                        << right_lp.optimal << ','
                        << selected_state.lp.primal_values_available << ','
                        << selected_state.lp.reduced_costs_available << ','
                        << selected_state.lp.basis_status_available << ','
                        << left_lp.primal_values_available << ','
                        << left_lp.reduced_costs_available << ','
                        << left_lp.basis_status_available << ','
                        << right_lp.primal_values_available << ','
                        << right_lp.reduced_costs_available << ','
                        << right_lp.basis_status_available << ','
                        << round49_profile.primitive_variable_count << ','
                        << round49_profile.rc_valid_variable_count << ','
                        << round49_profile.parent.fixed_count << ','
                        << round49_profile.left.fixed_count << ','
                        << round49_profile.right.fixed_count << ','
                        << round49_profile.parent.tightened_count << ','
                        << round49_profile.left.tightened_count << ','
                        << round49_profile.right.tightened_count << ','
                        << round49_profile.parent.D << ','
                        << round49_profile.left.D << ','
                        << round49_profile.right.D << ','
                        << round49_profile.parent.H << ','
                        << round49_profile.left.H << ','
                        << round49_profile.right.H << ','
                        << round49_profile.disjoint_domain_count << ','
                        << csvField(round49_decision.am_action) << ','
                        << csvField(rc_predicted_action) << ','
                        << csvField(round49_decision.final_action) << ','
                        << round49_decision.rescue_activated << ','
                        << round49_profile.valid << ','
                        << csvField(round49_profile.failure_reason) << ','
                        << csvField(round49_decision.rule) << ','
                        << csvField(round49_decision.decision_hash) << '\n';
                    for (const Round49RCVariableDomain& variable :
                         round49_profile.variables) {
                        round49_rc_variable_domain_ledger
                            << csvField(run_id) << ','
                            << csvField(instance.name) << ','
                            << c6_decision_sequence << ','
                            << csvField(bounded.id) << ','
                            << csvField(variable.variable) << ','
                            << csvField(variable.family) << ','
                            << variable.parent.effective_lower << ','
                            << variable.parent.effective_upper << ','
                            << variable.parent.rc_lower << ','
                            << variable.parent.rc_upper << ','
                            << variable.parent.effective_count << ','
                            << variable.parent.rc_count << ','
                            << variable.parent.primal_value << ','
                            << variable.parent.reduced_cost << ','
                            << variable.parent.variable_basis_status << ','
                            << variable.left.effective_lower << ','
                            << variable.left.effective_upper << ','
                            << variable.left.rc_lower << ','
                            << variable.left.rc_upper << ','
                            << variable.left.effective_count << ','
                            << variable.left.rc_count << ','
                            << variable.left.primal_value << ','
                            << variable.left.reduced_cost << ','
                            << variable.left.variable_basis_status << ','
                            << variable.right.effective_lower << ','
                            << variable.right.effective_upper << ','
                            << variable.right.rc_lower << ','
                            << variable.right.rc_upper << ','
                            << variable.right.effective_count << ','
                            << variable.right.rc_count << ','
                            << variable.right.primal_value << ','
                            << variable.right.reduced_cost << ','
                            << variable.right.variable_basis_status << ','
                            << variable.exact_child_disjoint << '\n';
                    }
                    auto write_lp_evidence = [&](const std::string& state,
                                                 const std::string& state_id,
                                                 const PaperLpResult& lp) {
                        round49_lp_primal_dual_ledger
                            << csvField(run_id) << ','
                            << csvField(instance.name) << ','
                            << c6_decision_sequence << ','
                            << csvField(bounded.id) << ',' << csvField(state)
                            << ',' << csvField(state_id) << ','
                            << csvField(lp.model_fingerprint) << ','
                            << lp.verified_cutoff << ',' << lp.objective_sense
                            << ',' << lp.terminal_valid << ',' << lp.optimal
                            << ',' << lp.infeasible << ',' << lp.bound_available
                            << ',' << lp.lower_bound << ','
                            << lp.primal_values_available << ','
                            << lp.reduced_costs_available << ','
                            << lp.basis_status_available << ','
                            << lp.primal_dual_evidence_available << ','
                            << lp.primal_dual_variables.size() << '\n';
                    };
                    write_lp_evidence("P", bounded.id, selected_state.lp);
                    write_lp_evidence("L", children[0].id, left_lp);
                    write_lp_evidence("R", children[1].id, right_lp);
                    round49_model_size_ledger
                        << csvField(run_id) << ',' << csvField(instance.name)
                        << ',' << c6_decision_sequence << ','
                        << csvField(bounded.id) << ','
                        << selected_state.artifact.rows << ','
                        << selected_state.artifact.columns << ','
                        << selected_state.artifact.nonzeros << ','
                        << runtime[children[0].id].artifact.rows << ','
                        << runtime[children[0].id].artifact.columns << ','
                        << runtime[children[0].id].artifact.nonzeros << ','
                        << runtime[children[1].id].artifact.rows << ','
                        << runtime[children[1].id].artifact.columns << ','
                        << runtime[children[1].id].artifact.nonzeros
                        << ",0,0,0\n";
                    round49_rc_decision_ledger.flush();
                    round49_rc_variable_domain_ledger.flush();
                    round49_lp_primal_dual_ledger.flush();
                    round49_model_size_ledger.flush();
                }
                if (round47_active &&
                    !runtime[children[0].id].lp.infeasible &&
                    !runtime[children[1].id].lp.infeasible) {
                    ++result.round47_adaptive_mass_finite_decision_count;
                    const double proof_gap = std::max(
                        verified_ub - bounded.lower_bound,
                        std::max(scheduler.certificateTolerance(), 1e-12));
                    round47_adaptive_mass_ledger
                        << c6_decision_sequence << ',' << c6_initial_k0 << ','
                        << controller_split_threshold << ','
                        << csvField(bounded.id) << ','
                        << csvField(bounded.parent_id) << ','
                        << bounded.split_depth << ',' << bounded.gamma_L << ','
                        << bounded.gamma_U << ',' << bounded.lower_bound << ','
                        << runtime[children[0].id].lp.lower_bound << ','
                        << runtime[children[1].id].lp.lower_bound << ','
                        << verified_ub << ',' << proof_gap << ','
                        << c6_split.g_left_raw << ',' << c6_split.g_right_raw
                        << ',' << c6_split.g_left << ',' << c6_split.g_right
                        << ',' << c6_split.adaptive_eta << ','
                        << c6_split.adaptive_mu << ','
                        << c6_split.adaptive_mass_score << ','
                        << c6_split.adaptive_rho << ','
                        << c6_split.adaptive_score_tolerance << ','
                        << csvField(selected_action) << ',';
                    if (c6_split.run_child_bound_target) {
                        round47_adaptive_mass_ledger
                            << c6_split.child_bound_target;
                    }
                    round47_adaptive_mass_ledger << ','
                        << csvField(c6_split.reason) << ','
                        << csvField(coverage_update) << '\n';
                }
            }
            if (!decision_valid) {
                writeRound90Choice("am_decision", round90_cache_verdict,
                                   "invalid_decision");
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "paper_split_decision_invalid:" + split_reason;
                break;
            }
            writeRound90Choice(
                "am_decision", round90_cache_verdict,
                close_parent_infeasible ? "proposed_infeasible_close" :
                contract_single_child ? "proposed_single_child_contraction" :
                split_immediately ? "proposed_atomic_split" :
                (c6_nonblocking && c6_split.run_child_bound_target)
                    ? "proposed_native_target"
                    : "proposed_exact_parent_closure");
            if (close_parent_infeasible) {
                std::string reason;
                if (!scheduler.setStatus(
                        bounded.id, ControllingLeafStatus::Empty,
                        "round47_both_complete_child_lps_infeasible", &reason)) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round47_both_child_parent_closure_failed:" + reason;
                    break;
                }
                ++result.round47_both_child_infeasible_closure_count;
                backend->discardLeaf(bounded.id);
                backend->discardLeaf(children[0].id);
                backend->discardLeaf(children[1].id);
                ++round47_contraction_sequence;
                round47_contraction_ledger
                    << round47_contraction_sequence << ','
                    << csvField(bounded.id) << ','
                    << (options.round90_lp_g_split
                        ? round90_choice.split_point
                        : (bounded.gamma_L + bounded.gamma_U) / 2.0)
                    << ",both,strict_complete_lp_infeasible,,,"
                    << csvField(bounded.id) << ",empty,parent-infeasible-close,"
                       "false,false,false,0,infinity,"
                    << (options.round90_lp_g_split
                        ? "exact_shared_endpoint_partition_valid"
                        : "midpoint_partition_valid")
                    << ",exact_both_child_lp_infeasibility\n";
                events << elapsedTelemetry()
                       << ",round47_both_child_infeasible_close,"
                       << bounded.id << ',' << bounded.gamma_L << ','
                       << bounded.gamma_U << ",empty,"
                       << scheduler.globalLowerBound() << ',' << verified_ub
                       << ',' << csvField(c6_split.reason) << '\n';
                writeGlobalTrace(
                    processElapsedSeconds(options), elapsedTelemetry(),
                    "infeasible_closure", bounded.id,
                    std::numeric_limits<double>::infinity(),
                    scheduler.globalLowerBound(),
                    "round47_both_child_lp_infeasible_parent_close");
                selected_state.c6_children_ready = false;
                selected_state.c6_cached_children.clear();
                writeRound90Choice("realized", round90_cache_verdict,
                                   "complete_parent_infeasible_closure");
                split_parent = true;
            } else if (contract_single_child) {
                const int feasible_index = c6_split.feasible_child_index;
                const int infeasible_index = c6_split.infeasible_child_index;
                const ControllingLeaf feasible_child = children[feasible_index];
                const ControllingLeaf infeasible_child = children[infeasible_index];
                std::string reason;
                if (!scheduler.contractLeafAtomically(
                        bounded.id, feasible_child,
                        infeasible_child.gamma_L, infeasible_child.gamma_U,
                        runtime[infeasible_child.id].lp.terminal_valid &&
                            runtime[infeasible_child.id].lp.infeasible,
                        &reason)) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round47_single_child_contraction_failed:" + reason;
                    break;
                }
                ++result.round47_single_child_contraction_count;
                backend->discardLeaf(bounded.id);
                backend->discardLeaf(infeasible_child.id);
                ++round47_contraction_sequence;
                round47_contraction_ledger
                    << round47_contraction_sequence << ','
                    << csvField(bounded.id) << ','
                    << (options.round90_lp_g_split
                        ? round90_choice.split_point
                        : (bounded.gamma_L + bounded.gamma_U) / 2.0) << ','
                    << (infeasible_index == 0 ? "left" : "right")
                    << ",strict_complete_lp_infeasible,"
                    << csvField(feasible_child.id) << ','
                    << runtime[feasible_child.id].lp.lower_bound << ','
                    << csvField(bounded.id) << ','
                    << csvField(feasible_child.id)
                    << ",single-child-contraction,true,false,true,0,"
                    << std::max(bounded.lower_bound,
                                runtime[feasible_child.id].lp.lower_bound)
                    << ',' << (options.round90_lp_g_split
                        ? "exact_shared_endpoint_partition_valid"
                        : "midpoint_partition_valid")
                    << ",exact_infeasible_half_removed\n";
                events << elapsedTelemetry()
                       << ",round47_single_child_contraction,"
                       << bounded.id << ',' << bounded.gamma_L << ','
                       << bounded.gamma_U << ",replaced,"
                       << scheduler.globalLowerBound() << ',' << verified_ub
                       << ',' << csvField(c6_split.reason) << '\n';
                writeGlobalTrace(
                    processElapsedSeconds(options), elapsedTelemetry(),
                    "single_child_contraction", feasible_child.id,
                    std::max(bounded.lower_bound,
                             runtime[feasible_child.id].lp.lower_bound),
                    scheduler.globalLowerBound(),
                    "round47_strict_infeasible_half_removed");
                selected_state.c6_children_ready = false;
                selected_state.c6_cached_children.clear();
                writeRound90Choice("realized", round90_cache_verdict,
                                   "atomic_single_child_contraction");
                split_parent = true;
            } else if (split_immediately) {
                std::string reason;
                if (!scheduler.splitLeafAtomically(
                        bounded.id, children, &reason)) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "paper_atomic_split_failed:" + reason;
                    break;
                }
                ++result.external_gini_tree_split_count;
                if (round37_force_prefinement) {
                    round37_pilot_prefinement_pending = false;
                    result.round37_pilot_prefinement_performed = true;
                    ++result.round37_pilot_prefinement_count;
                }
                if (incremental_model_reuse) {
                    backend->discardLeaf(bounded.id);
                }
                for (const ControllingLeaf& child : children) {
                    if (runtime[child.id].lp.infeasible) {
                        if (!scheduler.setStatus(
                                child.id, ControllingLeafStatus::Empty,
                                "complete_child_lp_infeasible", &reason)) {
                            hard_failure = true;
                            result.external_gini_tree_failure_reason =
                                "paper_infeasible_child_closure_failed:" + reason;
                            break;
                        }
                        if (incremental_model_reuse) {
                            backend->discardLeaf(child.id);
                        }
                    }
                }
                if (round47_active && child_infeasibility_trigger) {
                    const bool left_infeasible =
                        runtime[children[0].id].lp.infeasible;
                    const bool right_infeasible =
                        runtime[children[1].id].lp.infeasible;
                    ++round47_contraction_sequence;
                    round47_contraction_ledger
                        << round47_contraction_sequence << ','
                        << csvField(bounded.id) << ','
                        << (options.round90_lp_g_split
                            ? round90_choice.split_point
                            : (bounded.gamma_L + bounded.gamma_U) / 2.0) << ','
                        << (left_infeasible && right_infeasible ? "both" :
                            (left_infeasible ? "left" : "right"))
                        << ",strict_complete_lp_infeasible,"
                        << csvField(left_infeasible
                            ? children[1].id : children[0].id) << ',';
                    if (!(left_infeasible && right_infeasible)) {
                        round47_contraction_ledger
                            << (left_infeasible
                                ? runtime[children[1].id].lp.lower_bound
                                : runtime[children[0].id].lp.lower_bound);
                    }
                    round47_contraction_ledger
                        << ',' << csvField(bounded.id) << ','
                        << csvField(children[0].id + "|" + children[1].id)
                        << ",original-two-child-split,true,false,true,0,"
                        << post_split_bound
                        << ',' << (options.round90_lp_g_split
                            ? "exact_shared_endpoint_partition_valid"
                            : "midpoint_partition_valid")
                        << ",existing_exact_c6_infeasibility_behavior\n";
                }
                events << elapsedTelemetry() << ",atomic_split," << bounded.id
                       << ',' << bounded.gamma_L << ',' << bounded.gamma_U
                       << ",replaced," << scheduler.globalLowerBound() << ','
                       << verified_ub << ',' << csvField(split_reason) << '\n';
                writeGlobalTrace(
                    processElapsedSeconds(options), elapsedTelemetry(),
                    "split", bounded.id,
                    std::numeric_limits<double>::infinity(),
                    scheduler.globalLowerBound(),
                    c6_nonblocking
                        ? (round37_force_prefinement
                            ? "round37_pilot_weakest_midpoint_prefinement"
                            : "c6_current_gain_atomic_split")
                        : (c5_bound_target
                            ? "c5_immediate_atomic_split"
                            : "c4_atomic_split"));
                if (c6_nonblocking) {
                    selected_state.c6_children_ready = false;
                    selected_state.c6_cached_children.clear();
                }
                writeRound90Choice("realized", round90_cache_verdict,
                                   "atomic_two_child_split");
                split_parent = true;
            } else if (c6_nonblocking &&
                       c6_split.run_child_bound_target) {
                if (observe_parent) {
                    const auto& left = runtime.at(children.at(0).id);
                    const auto& right = runtime.at(children.at(1).id);
                    const bool register_credit = options.round174_am_parent == "s";
                    double updated = bounded.lower_bound;
                    if (register_credit) {
                        auto matches = [&](const ControllingLeaf& leaf, const PaperLeafRuntime& state) {
                            const auto& lp = state.paid_lp;
                            const auto local = native_evidence->localBound(lp.call, lp.raw);
                            return state.artifact_ready && state.artifact_incumbent_epoch == incumbent_epoch &&
                                state.lp_complete && state.lp_incumbent_epoch == incumbent_epoch &&
                                state.lp_artifact_sha256 == state.artifact.sha256 &&
                                state.lp_gamma_L == leaf.gamma_L && state.lp_gamma_U == leaf.gamma_U &&
                                state.artifact.gamma_L == leaf.gamma_L && state.artifact.gamma_U == leaf.gamma_U &&
                                currentPaidLp(lp, leaf.id, leaf.gamma_L, leaf.gamma_U, verified_ub, incumbent_epoch,
                                              state.artifact_generation, state.artifact.sha256) &&
                                local.available && local.value == lp.qualified &&
                                state.lp.lower_bound == lp.qualified &&
                                fileSha256(state.artifact.path) == lp.model_sha;
                        };
                        std::string reason;
                        if (!matches(bounded, selected_state) || !matches(children[0], left) ||
                            !matches(children[1], right) ||
                            !paidCoverFloor(selected_state.paid_lp, left.paid_lp, right.paid_lp,
                                            bounded.lower_bound, updated) ||
                            !scheduler.mergeValidLowerBound(bounded.id, updated, "paid_complete_child_LP_cover", &reason)) {
                            native_evidence->failure("round174_paid_cover_or_source_invalid:" + reason);
                            hard_failure = true;
                            break;
                        }
                        selected_state.retained_am_generation = selected_state.artifact_generation;
                        if (updated >= bounded.cutoff - scheduler.certificateTolerance()) {
                            if (!scheduler.setStatus(bounded.id, ControllingLeafStatus::Fathomed,
                                                     "paid_child_cover_reaches_cutoff", &reason)) {
                                native_evidence->failure("round174_credit_fathom_failed:" + reason);
                                hard_failure = true;
                                break;
                            }
                            backend->discardLeaf(bounded.id);
                        }
                    }
                    parent_trace << "{\"event\":\"am_retain\",\"process_s\":" << processElapsedSeconds(options)
                                 << ",\"leaf\":" << std::quoted(bounded.id) << ",\"before\":" << bounded.lower_bound
                                 << ",\"U\":" << verified_ub << ",\"old_target\":" << c6_split.child_bound_target
                                 << ",\"score\":" << c6_split.adaptive_mass_score
                                 << ",\"registered\":" << register_credit << ",\"floor\":" << updated
                                 << ",\"next_used\":" << selected_state.c6_frontier_milestone_reached << ",\"parent\":";
                    writePaidIntervalLp(parent_trace, selected_state.paid_lp);
                    parent_trace << ",\"left\":"; writePaidIntervalLp(parent_trace, left.paid_lp);
                    parent_trace << ",\"right\":"; writePaidIntervalLp(parent_trace, right.paid_lp);
                    writeFrontier(parent_trace, observeFrontier(scheduler, bounded.id, verified_ub,
                        selected_state.c6_frontier_milestone_reached));
                    writeRound174Cover(parent_trace, scheduler);
                    parent_trace << "}\n" << std::flush;
                    if (register_credit) {
                        writeGlobalTrace(processElapsedSeconds(options), elapsedTelemetry(), "paid_child_cover",
                                         bounded.id, scheduler.findLeaf(bounded.id)->lower_bound, otherRelevantMinimum(bounded.id),
                                         "qualified_complete_child_cover_outer_registration");
                        if (build175.building) build175.terminal.insert(bounded.id);
                        continue; // Prune and reselect from the registered cover.
                    }
                }
                const C6TargetDisposition disposition =
                    runC6NativeTarget(
                        bounded, selected_state,
                        c6_split.child_bound_target,
                        "child_disjunction",
                        "c6_child_bound_reached_parent_requeued_no_forced_split");
                if (disposition == C6TargetDisposition::Failed) {
                    writeRound90Choice("native_target_result",
                                       round90_cache_verdict, "failure");
                    hard_failure = true;
                    break;
                }
                if (disposition == C6TargetDisposition::Deadline) {
                    writeRound90Choice("native_target_result",
                                       round90_cache_verdict,
                                       "deadline_unknown");
                    break;
                }
                writeRound90Choice("native_target_result",
                                   round90_cache_verdict,
                                   disposition == C6TargetDisposition::Requeued
                                       ? "parent_requeued_no_split"
                                       : "parent_exactly_closed");
                split_parent = true;
            } else if (c5_bound_target &&
                       c5_split.run_parent_bound_target_phase) {
                const double remaining = globalDeadlineRemaining();
                if (remaining <= 0.0) {
                    stopAtDeadline();
                    break;
                }
                selected_state.c5_partial_target_started = true;
                selected_state.c5_native_target =
                    c5_split.parent_native_bound_target;
                FixedIntervalMipRequest request;
                request.interval_mip_policy =
                    options.external_gini_interval_mip_policy;
                request.solve_kind =
                    FixedIntervalSolveKind::PaperPartialBoundTargetMip;
                request.leaf_id = bounded.id;
                request.gamma_L = bounded.gamma_L;
                request.gamma_U = bounded.gamma_U;
                request.verified_cutoff = verified_seed.objective;
                request.global_deadline_remaining_seconds = remaining;
                request.new_leaf = false;
                request.warm_start_enabled = false;
                request.canonical_model_path =
                    selected_state.artifact.path;
                request.canonical_model_fingerprint =
                    selected_state.artifact.sha256;
                request.canonical_model_scope =
                    selected_state.artifact.model_scope;
                request.canonical_row_signature =
                    selected_state.artifact.row_signature;
                request.native_log_path = artifact_dir / "native_logs" /
                    (bounded.id + "_partial_target_mip.gurobi.log");
                request.incremental_model_reuse_enabled = true;
                request.retain_model_after_solve = true;
                request.native_bound_target_enabled = true;
                request.native_bound_target =
                    c5_split.parent_native_bound_target;
                request.native_bound_target_tolerance =
                    scheduler.certificateTolerance();
                request.capture_native_bound_events = true;
                configureRound60CandidateRequest(request);
                const double process_launch =
                    processElapsedSeconds(options);
                const double exact_launch = elapsedTelemetry();
                const double other_bound =
                    otherRelevantMinimum(bounded.id);
                const FixedIntervalMipOutcome outcome =
                    solveBudgeted(request);
                mergeRound60CandidateOutcome(outcome);
                optimize << bounded.id << ",PARTIAL_MIP_TARGET,"
                         << csvField(outcome.native_status) << ','
                         << outcome.optimize_return_code << ',' << remaining
                         << ',' << outcome.solver_runtime_seconds << ','
                         << outcome.work << ',' << outcome.nodes << ','
                         << outcome.simplex_iterations << ','
                         << outcome.barrier_iterations << ','
                         << outcome.memory_gb << ','
                         << request.canonical_model_fingerprint << ','
                         << outcome.in_memory_model_reused << ','
                         << outcome.integer_domain_restored << ','
                         << csvField(outcome.basis_reuse_status) << ','
                         << csvField(outcome.native_log_path) << '\n';
                for (const FixedIntervalNativeBoundEvent& native_event :
                        outcome.native_bound_events) {
                    if (!native_event.native_bound_available ||
                        (!native_event.bound_improved &&
                         !native_event.target_reached)) {
                        continue;
                    }
                    writeGlobalTrace(
                        process_launch + outcome.round103_preparation_seconds +
                            native_event.solver_runtime_seconds,
                        exact_launch + outcome.round103_preparation_seconds +
                            native_event.solver_runtime_seconds,
                        native_event.target_reached
                            ? "partial_native_bound_target"
                            : (native_event.processed_nodes <= 0.0
                                ? "native_root_processing_bound"
                                : "partial_native_mip_bound_improvement"),
                        bounded.id,
                        std::max(
                            bounded.lower_bound,
                            native_event.native_bound),
                        other_bound,
                        "gurobi_cb_mip_objbnd_valid_native_bound");
                }
                const bool engineering_valid =
                    outcome.attempted && outcome.available &&
                    outcome.solver_finalization_reached &&
                    outcome.model_fingerprint_matches_request &&
                    outcome.exact_zero_gap_roundtrip &&
                    outcome.feasibility_consistency_gate &&
                    outcome.partial_bound_target_mip;
                if (!engineering_valid) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "c5_partial_bound_target_engineering_gate_failed:" +
                        outcome.failure_reason;
                    break;
                }
                if (outcome.native_bound_available) {
                    std::string reason;
                    if (!scheduler.mergeValidLowerBound(
                            bounded.id, outcome.native_bound,
                            "valid_partial_native_mip_bound", &reason)) {
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "c5_partial_native_bound_merge_failed:" + reason;
                        break;
                    }
                }
                if (outcome.incumbent_available &&
                    outcome.incumbent_independently_verified &&
                    outcome.incumbent_objective < verified_ub - 1e-9) {
                    verified_ub = outcome.incumbent_objective;
                    ++incumbent_epoch;
                    best_routes = outcome.incumbent_routes;
                    const ControllingLeaf* improved_leaf =
                        scheduler.findLeaf(bounded.id);
                    writeGlobalTrace(
                        processElapsedSeconds(options), elapsedTelemetry(),
                        "incumbent_improvement", bounded.id,
                        improved_leaf ? improved_leaf->lower_bound
                                      : bounded.lower_bound,
                        otherRelevantMinimum(bounded.id),
                        "independently_verified_partial_mip_incumbent");
                }
                if (outcome.optimal || outcome.infeasible) {
                    std::string reason;
                    const ControllingLeafStatus close_status =
                        outcome.infeasible
                            ? ControllingLeafStatus::Empty
                            : ControllingLeafStatus::Closed;
                    if (!scheduler.setStatus(
                            bounded.id, close_status,
                            outcome.infeasible
                                ? "c5_partial_phase_native_infeasible"
                                : "c5_partial_phase_native_optimal",
                            &reason)) {
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "c5_partial_phase_closure_failed:" + reason;
                        break;
                    }
                    backend->discardLeaf(bounded.id);
                    backend->discardLeaf(children[0].id);
                    backend->discardLeaf(children[1].id);
                    writeGlobalTrace(
                        processElapsedSeconds(options), elapsedTelemetry(),
                        outcome.infeasible
                            ? "infeasible_closure"
                            : "terminal_mip_closure",
                        bounded.id,
                        std::numeric_limits<double>::infinity(),
                        scheduler.globalLowerBound(),
                        "c5_partial_phase_exact_native_closure");
                    split_parent = true;
                } else if (outcome.native_bound_target_reached &&
                           outcome.native_bound_target_termination_requested &&
                           outcome.native_bound_available &&
                           outcome.native_bound +
                                scheduler.certificateTolerance() >=
                                c5_split.parent_native_bound_target) {
                    const ControllingLeaf* strengthened =
                        scheduler.findLeaf(bounded.id);
                    if (!strengthened) {
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "c5_strengthened_parent_missing";
                        break;
                    }
                    for (ControllingLeaf& child : children) {
                        child.base_lower_bound = std::max(
                            child.base_lower_bound,
                            strengthened->lower_bound);
                        child.lower_bound = std::max(
                            child.lower_bound,
                            strengthened->lower_bound);
                        child.lower_bound_sources.push_back(
                            "inherited_parent_partial_native_bound");
                    }
                    selected_state.c5_partial_target_reached = true;
                    selected_state.c5_split_pending = true;
                    selected_state.c5_pending_children = children;
                    events << elapsedTelemetry()
                           << ",partial_native_bound_target_reached,"
                           << bounded.id << ',' << bounded.gamma_L << ','
                           << bounded.gamma_U << ",open,"
                           << scheduler.globalLowerBound() << ','
                           << verified_ub << ','
                           << csvField(
                                  "backend_certified_parent_bound_requeued")
                           << '\n';
                    writeGlobalTrace(
                        processElapsedSeconds(options), elapsedTelemetry(),
                        "partial_native_bound_target", bounded.id,
                        strengthened->lower_bound,
                        otherRelevantMinimum(bounded.id),
                        "c5_target_reached_parent_requeued_before_split");
                    split_parent = true;
                } else if (outcome.interrupted) {
                    stopAtDeadline();
                    break;
                } else {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "c5_partial_bound_target_status_invalid:" +
                        outcome.native_status;
                    break;
                }
            } else if (incremental_model_reuse) {
                ++result.external_gini_tree_declined_split_count;
                backend->discardLeaf(children[0].id);
                backend->discardLeaf(children[1].id);
                if (c6_nonblocking && !defer175) {
                    selected_state.c6_children_ready = false;
                    selected_state.c6_cached_children.clear();
                }
                writeGlobalTrace(
                    processElapsedSeconds(options), elapsedTelemetry(),
                    "declined_split", bounded.id, bounded.lower_bound,
                    otherRelevantMinimum(bounded.id),
                    c6_nonblocking
                        ? "c6_current_child_gain_not_strict_exact_closure"
                        : (c5_bound_target
                            ? "c5_no_strict_child_disjunction_gain"
                            : "c4_no_certified_one_level_lp_benefit"));
            }
        } else if (!current_am_retained) {
            split_ledger << bounded.id
                         << ",false,true,false,false,false,,,false,"
                         << csvField("structurally_terminal")
                         << ",,,,,\n";
        }
        if (hard_failure || global_deadline_stop || split_parent) continue;

        if (build175.building) {
            build175.terminal.insert(bounded.id);
            traceChoice("terminal_in_partition",bounded,selected_state);
            continue;
        }
        if (defer175) {
            // If the gain was not strict, increasing b cannot turn it strict
            // on this same pair. A cutoff change clears the generation.
            selected_state.retained_am_generation=selected_state.artifact_generation;
            traceChoice("deferred_next_after_no_gain",bounded,selected_state);
            continue;
        }
        PaperLeafRuntime& terminal_state = runtime[bounded.id];
        terminal_state.terminal_ready = true;
        if (round44_active &&
            options.round44_frontier_consolidation == "singleton") {
            round44_consolidation_ledger << bounded.id << ",singleton,"
                << csvField(bounded.id) << ",1," << bounded.gamma_L << ','
                << bounded.gamma_U << ',' << bounded.lower_bound << ",,1,,"
                << csvField("not_launched") << ",,0,0,0,0,0,"
                << csvField("ordinary_singleton_exact_closure") << '\n';
        }
        if (round44_active &&
            (options.round44_frontier_consolidation == "pair" ||
             options.round44_frontier_consolidation == "block")) {
            auto consolidationLive = [&](const ControllingLeaf& leaf) {
                return (leaf.status == ControllingLeafStatus::Open ||
                        leaf.status == ControllingLeafStatus::TerminalReady) &&
                    !leaf.parent_replaced &&
                    leaf.gamma_L < leaf.cutoff -
                        scheduler.certificateTolerance() &&
                    leaf.lower_bound < leaf.cutoff -
                        scheduler.certificateTolerance();
            };
            std::vector<ControllingLeaf> live;
            for (const ControllingLeaf& leaf : scheduler.leaves()) {
                if (consolidationLive(leaf)) live.push_back(leaf);
            }
            std::sort(live.begin(), live.end(),
                [](const ControllingLeaf& left,
                   const ControllingLeaf& right) {
                    if (left.gamma_L != right.gamma_L)
                        return left.gamma_L < right.gamma_L;
                    return left.id < right.id;
                });
            std::size_t focus = live.size();
            for (std::size_t index = 0; index < live.size(); ++index) {
                if (live[index].id == bounded.id) {
                    focus = index;
                    break;
                }
            }
            std::vector<ControllingLeaf> members;
            if (focus < live.size()) {
                if (options.round44_frontier_consolidation == "pair") {
                    std::vector<std::size_t> adjacent;
                    if (focus > 0 && std::fabs(
                            live[focus - 1].gamma_U -
                            live[focus].gamma_L) <=
                            scheduler.certificateTolerance()) {
                        adjacent.push_back(focus - 1);
                    }
                    if (focus + 1 < live.size() && std::fabs(
                            live[focus].gamma_U -
                            live[focus + 1].gamma_L) <=
                            scheduler.certificateTolerance()) {
                        adjacent.push_back(focus + 1);
                    }
                    if (!adjacent.empty()) {
                        const std::size_t neighbor = *std::min_element(
                            adjacent.begin(), adjacent.end(),
                            [&](std::size_t left, std::size_t right) {
                                if (live[left].lower_bound !=
                                    live[right].lower_bound) {
                                    return live[left].lower_bound <
                                        live[right].lower_bound;
                                }
                                if (live[left].gamma_L != live[right].gamma_L)
                                    return live[left].gamma_L <
                                        live[right].gamma_L;
                                return live[left].id < live[right].id;
                            });
                        members = {live[focus], live[neighbor]};
                        std::sort(members.begin(), members.end(),
                            [](const ControllingLeaf& left,
                               const ControllingLeaf& right) {
                                return left.gamma_L < right.gamma_L;
                            });
                    }
                } else {
                    std::size_t first = focus;
                    std::size_t last = focus;
                    while (first > 0 && std::fabs(
                            live[first - 1].gamma_U -
                            live[first].gamma_L) <=
                            scheduler.certificateTolerance()) {
                        --first;
                    }
                    while (last + 1 < live.size() && std::fabs(
                            live[last].gamma_U -
                            live[last + 1].gamma_L) <=
                            scheduler.certificateTolerance()) {
                        ++last;
                    }
                    members.assign(live.begin() + first,
                                   live.begin() + last + 1);
                }
            }
            std::string member_ids;
            std::string member_file_ids;
            for (const ControllingLeaf& member : members) {
                if (!member_ids.empty()) member_ids += '|';
                if (!member_file_ids.empty()) member_file_ids += "__";
                member_ids += member.id;
                member_file_ids += member.id;
            }
            const std::string signature =
                options.round44_frontier_consolidation + ":" + member_ids;
            if (members.size() >= 2 &&
                !round44_consolidation_targets_used.count(signature)) {
                round44_consolidation_targets_used.insert(signature);
                const GiniIntervalGeometry union_interval{
                    members.front().gamma_L, members.back().gamma_U};
                std::vector<GiniIntervalGeometry> block_segments;
                double initial_union_bound =
                    std::numeric_limits<double>::infinity();
                std::set<std::string> member_set;
                for (const ControllingLeaf& member : members) {
                    block_segments.push_back(
                        {member.gamma_L, member.gamma_U});
                    initial_union_bound = std::min(
                        initial_union_bound, member.lower_bound);
                    member_set.insert(member.id);
                }
                double target = verified_ub;
                for (const ControllingLeaf& leaf : scheduler.leaves()) {
                    if (member_set.count(leaf.id) ||
                        !consolidationLive(leaf)) continue;
                    if (leaf.lower_bound > initial_union_bound +
                            scheduler.certificateTolerance()) {
                        target = std::min(target, leaf.lower_bound);
                    }
                }
                if (target <= initial_union_bound +
                        scheduler.certificateTolerance()) {
                    target = verified_ub;
                }
                SolveOptions block_options = options;
                block_options.interval_row_factory_round19 = true;
                const StaticSegmentedBlockSpec block_spec =
                    makeStaticSegmentedBlockSpec(
                        instance, block_options, union_interval,
                        block_segments, verified_ub, 0.0,
                        "st-k2-p-core", false, false,
                        scheduler.certificateTolerance());
                CanonicalCompactModelSpec block_model_spec;
                block_model_spec.round51_subset_duration_big_m =
                    parseRound50IntervalMipPolicy(
                        options.external_gini_interval_mip_policy)
                        .subset_duration_big_m;
                block_model_spec.sparse_family_removal =
                    parseRound50IntervalMipPolicy(
                        options.external_gini_interval_mip_policy)
                        .sparse_family_removal;
                block_model_spec.strengthened = true;
                block_model_spec.interval_restricted = true;
                block_model_spec.gamma_L = union_interval.lower;
                block_model_spec.gamma_U = union_interval.upper;
                block_model_spec.add_verified_incumbent_row = true;
                block_model_spec.verified_incumbent = verified_ub;
                block_model_spec.incumbent_epsilon = 0.0;
                block_model_spec.static_segmented_gini = "st-k2-p-core";
                block_model_spec.static_segments = block_segments;
                block_model_spec.static_common_row_factoring = false;
                block_model_spec.static_model_identity =
                    block_spec.deterministic_model_identity;
                const std::string block_id = "R44C_" + member_file_ids;
                const std::filesystem::path block_model_path =
                    artifact_dir / "models" / (block_id + ".lp");
                CanonicalCompactModelArtifact block_artifact;
                if (block_spec.valid) {
                    const auto build_started = PaperClock::now();
                    block_artifact = writeCanonicalCompactModel(
                        instance, block_options, block_model_path,
                        block_model_spec);
                    total_model_build_seconds +=
                        std::chrono::duration<double>(
                            PaperClock::now() - build_started).count();
                    ++result.external_gini_tree_canonical_artifact_generation_count;
                }
                if (!block_spec.valid || !block_artifact.written) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round44_consolidation_model_invalid:" +
                        (block_spec.valid ? block_artifact.failure_reason
                                          : block_spec.reason);
                    round44_consolidation_ledger << bounded.id << ','
                        << csvField(options.round44_frontier_consolidation)
                        << ',' << csvField(member_ids) << ',' << members.size()
                        << ',' << union_interval.lower << ','
                        << union_interval.upper << ',' << initial_union_bound
                        << ',' << target << ",0,," << csvField("not_launched")
                        << ",,0,0,0,0,0," << csvField(
                            result.external_gini_tree_failure_reason) << '\n';
                    break;
                }
                const double remaining = globalDeadlineRemaining();
                if (remaining <= 0.0) {
                    stopAtDeadline();
                    break;
                }
                FixedIntervalMipRequest block_request;
                block_request.interval_mip_policy =
                    options.external_gini_interval_mip_policy;
                block_request.solve_kind =
                    FixedIntervalSolveKind::PaperPartialBoundTargetMip;
                block_request.leaf_id = block_id;
                block_request.gamma_L = union_interval.lower;
                block_request.gamma_U = union_interval.upper;
                block_request.verified_cutoff = verified_ub;
                block_request.global_deadline_remaining_seconds = remaining;
                block_request.new_leaf = true;
                block_request.warm_start_enabled = false;
                block_request.canonical_model_path = block_artifact.path;
                block_request.canonical_model_fingerprint =
                    block_artifact.sha256;
                block_request.canonical_model_scope =
                    block_artifact.model_scope;
                block_request.canonical_row_signature =
                    block_artifact.row_signature;
                block_request.native_log_path = artifact_dir /
                    "native_logs" /
                    (block_id + "_frontier_target_mip.gurobi.log");
                block_request.incremental_model_reuse_enabled = false;
                block_request.retain_model_after_solve = false;
                block_request.native_bound_target_enabled = true;
                block_request.native_bound_target = target;
                block_request.native_bound_target_tolerance =
                    scheduler.certificateTolerance();
                block_request.capture_native_bound_events = true;
                configureRound60CandidateRequest(block_request);
                const FixedIntervalMipOutcome block_outcome =
                    solveBudgeted(block_request);
                mergeRound60CandidateOutcome(block_outcome);
                optimize << block_id << ",MIP_CONSOLIDATION_TARGET,"
                    << csvField(block_outcome.native_status) << ','
                    << block_outcome.optimize_return_code << ',' << remaining
                    << ',' << block_outcome.solver_runtime_seconds << ','
                    << block_outcome.work << ',' << block_outcome.nodes << ','
                    << block_outcome.simplex_iterations << ','
                    << block_outcome.barrier_iterations << ','
                    << block_outcome.memory_gb << ',' << block_request.canonical_model_fingerprint
                    << ',' << block_outcome.in_memory_model_reused << ','
                    << block_outcome.integer_domain_restored << ','
                    << csvField(block_outcome.basis_reuse_status) << ','
                    << csvField(block_outcome.native_log_path) << '\n';
                const bool engineering_valid = block_outcome.attempted &&
                    block_outcome.available &&
                    block_outcome.solver_finalization_reached &&
                    block_outcome.model_fingerprint_matches_request &&
                    block_outcome.exact_zero_gap_roundtrip &&
                    block_outcome.feasibility_consistency_gate &&
                    block_outcome.partial_bound_target_mip;
                if (!engineering_valid ||
                    (!block_outcome.native_bound_target_reached &&
                     !block_outcome.optimal && !block_outcome.infeasible)) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "round44_consolidation_target_failed:" +
                        block_outcome.failure_reason;
                    round44_consolidation_ledger << bounded.id << ','
                        << csvField(options.round44_frontier_consolidation)
                        << ',' << csvField(member_ids) << ',' << members.size()
                        << ',' << union_interval.lower << ','
                        << union_interval.upper << ',' << initial_union_bound
                        << ',' << target << ",1," << block_artifact.sha256
                        << ',' << csvField(block_outcome.native_status) << ','
                        << block_outcome.native_bound << ','
                        << block_outcome.native_bound_target_reached
                        << ",0," << block_outcome.work << ','
                        << block_outcome.nodes << ",0," << csvField(
                            result.external_gini_tree_failure_reason) << '\n';
                    break;
                }
                if (block_outcome.native_bound_available) {
                    for (const ControllingLeaf& member : members) {
                        std::string merge_reason;
                        if (!scheduler.mergeValidLowerBound(
                                member.id, block_outcome.native_bound,
                                "round44_consolidated_union_bound",
                                &merge_reason)) {
                            hard_failure = true;
                            result.external_gini_tree_failure_reason =
                                "round44_consolidation_bound_merge_failed:" +
                                merge_reason;
                            break;
                        }
                    }
                }
                if (hard_failure) break;
                if (block_outcome.incumbent_available &&
                    block_outcome.incumbent_independently_verified &&
                    block_outcome.incumbent_objective < verified_ub - 1e-9) {
                    verified_ub = block_outcome.incumbent_objective;
                    ++incumbent_epoch;
                    best_routes = block_outcome.incumbent_routes;
                    std::string cutoff_reason;
                    if (!scheduler.tightenVerifiedCutoff(
                            verified_ub, &cutoff_reason)) {
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "round44_consolidation_cutoff_failed:" +
                            cutoff_reason;
                        break;
                    }
                }
                const bool exact_closure =
                    block_outcome.optimal || block_outcome.infeasible;
                if (exact_closure) {
                    for (const ControllingLeaf& member : members) {
                        std::string close_reason;
                        if (!scheduler.setStatus(
                                member.id,
                                block_outcome.infeasible
                                    ? ControllingLeafStatus::Empty
                                    : ControllingLeafStatus::Closed,
                                "round44_consolidated_union_exact_closure",
                                &close_reason)) {
                            hard_failure = true;
                            result.external_gini_tree_failure_reason =
                                "round44_consolidation_close_failed:" +
                                close_reason;
                            break;
                        }
                        backend->discardLeaf(member.id);
                    }
                }
                round44_consolidation_ledger << bounded.id << ','
                    << csvField(options.round44_frontier_consolidation) << ','
                    << csvField(member_ids) << ',' << members.size() << ','
                    << union_interval.lower << ',' << union_interval.upper
                    << ',' << initial_union_bound << ',' << target << ",1,"
                    << block_artifact.sha256 << ','
                    << csvField(block_outcome.native_status) << ','
                    << block_outcome.native_bound << ','
                    << block_outcome.native_bound_target_reached << ','
                    << exact_closure << ',' << block_outcome.work << ','
                    << block_outcome.nodes << ",0," << csvField(
                        exact_closure
                            ? "exact_union_closure_preserved_member_coverage"
                            : "target_bound_propagated_to_original_members")
                    << '\n';
                writeGlobalTrace(
                    processElapsedSeconds(options), elapsedTelemetry(),
                    exact_closure ? "terminal_consolidated_union_closure"
                                  : "consolidated_union_target_reached",
                    bounded.id,
                    exact_closure ? std::numeric_limits<double>::infinity()
                                  : block_outcome.native_bound,
                    scheduler.globalLowerBound(),
                    "round44_frontier_consolidation");
                if (hard_failure) break;
                continue;
            }
            round44_consolidation_ledger << bounded.id << ','
                << csvField(options.round44_frontier_consolidation) << ','
                << csvField(member_ids) << ',' << members.size() << ','
                << bounded.gamma_L << ',' << bounded.gamma_U << ','
                << bounded.lower_bound << ",,1,,"
                << csvField("not_launched") << ",,0,0,0,0,0,"
                << csvField(members.size() < 2
                    ? "no_adjacent_live_frontier_member"
                    : "consolidation_target_already_used") << '\n';
        }
        if (round42_sibling_coalescing) {
            const ControllingLeaf* sibling_ptr = nullptr;
            for (const ControllingLeaf& candidate : scheduler.leaves()) {
                if (candidate.id == bounded.id) continue;
                std::string sibling_reason;
                if (!scheduler.areExactLiveSiblings(
                        bounded.id, candidate.id, &sibling_reason)) {
                    continue;
                }
                if (!sibling_ptr || candidate.id < sibling_ptr->id) {
                    sibling_ptr = &candidate;
                }
            }
            if (sibling_ptr) {
                const ControllingLeaf sibling = *sibling_ptr;
                const ControllingLeaf left =
                    bounded.gamma_L <= sibling.gamma_L ? bounded : sibling;
                const ControllingLeaf right =
                    bounded.gamma_L <= sibling.gamma_L ? sibling : bounded;
                const std::string pair_key =
                    siblingPairKey(left.id, right.id);
                if (round42_sibling_pairs_seen.insert(pair_key).second) {
                    ++result.round42_sibling_pairs_considered;
                }
                if (!round42_sibling_pairs_disabled.count(pair_key) &&
                    sibling.status != ControllingLeafStatus::TerminalReady) {
                    std::string ready_reason;
                    if (!scheduler.setStatus(
                            bounded.id, ControllingLeafStatus::TerminalReady,
                            "round42_waiting_for_exact_live_sibling",
                            &ready_reason)) {
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "round42_terminal_ready_transition_failed:" +
                            ready_reason;
                        break;
                    }
                    writeSiblingCoverage(
                        pair_key, left, right, "",
                        options.round42_terminal_sibling_coalescing ==
                            "core-factored",
                        "waiting_for_sibling", nullptr, nullptr, nullptr,
                        std::min(left.lower_bound, right.lower_bound),
                        false, false, false, false, false,
                        "first_exact_sibling_reached_true_terminal_stage");
                    events << elapsedTelemetry()
                           << ",round42_terminal_sibling_wait," << bounded.id
                           << ',' << bounded.gamma_L << ',' << bounded.gamma_U
                           << ",terminal_ready,"
                           << scheduler.globalLowerBound() << ',' << verified_ub
                           << ',' << csvField(pair_key) << '\n';
                    continue;
                }
                if (!round42_sibling_pairs_disabled.count(pair_key) &&
                    sibling.status == ControllingLeafStatus::TerminalReady) {
                    std::string ready_reason;
                    if (!scheduler.setStatus(
                            bounded.id, ControllingLeafStatus::TerminalReady,
                            "round42_exact_live_sibling_pair_ready",
                            &ready_reason)) {
                        hard_failure = true;
                        result.external_gini_tree_failure_reason =
                            "round42_pair_ready_transition_failed:" +
                            ready_reason;
                        break;
                    }

                    const bool common_row_factoring =
                        options.round42_terminal_sibling_coalescing ==
                            "core-factored";
                    const std::string block_id =
                        "R42B_" + left.id + "__" + right.id;
                    const GiniIntervalGeometry union_interval{
                        left.gamma_L, right.gamma_U};
                    const std::vector<GiniIntervalGeometry> block_segments = {
                        {left.gamma_L, left.gamma_U},
                        {right.gamma_L, right.gamma_U}};
                    SolveOptions block_options = options;
                    block_options.interval_row_factory_round19 = true;
                    const StaticSegmentedBlockSpec block_spec =
                        makeStaticSegmentedBlockSpec(
                            instance, block_options, union_interval,
                            block_segments, verified_ub, 0.0,
                            "st-k2-p-core", common_row_factoring, false,
                            scheduler.certificateTolerance());
                    CanonicalCompactModelSpec block_model_spec;
                    block_model_spec.round51_subset_duration_big_m =
                        parseRound50IntervalMipPolicy(
                            options.external_gini_interval_mip_policy)
                            .subset_duration_big_m;
                    block_model_spec.sparse_family_removal =
                        parseRound50IntervalMipPolicy(
                            options.external_gini_interval_mip_policy)
                            .sparse_family_removal;
                    block_model_spec.strengthened = true;
                    block_model_spec.interval_restricted = true;
                    block_model_spec.gamma_L = union_interval.lower;
                    block_model_spec.gamma_U = union_interval.upper;
                    block_model_spec.add_verified_incumbent_row = true;
                    block_model_spec.verified_incumbent = verified_ub;
                    block_model_spec.incumbent_epsilon = 0.0;
                    block_model_spec.static_segmented_gini = "st-k2-p-core";
                    block_model_spec.static_segments = block_segments;
                    block_model_spec.static_common_row_factoring =
                        common_row_factoring;
                    block_model_spec.static_model_identity =
                        block_spec.deterministic_model_identity;
                    const std::filesystem::path block_model_path =
                        artifact_dir / "models" / (block_id + ".lp");
                    const auto block_build_started = PaperClock::now();
                    CanonicalCompactModelArtifact block_artifact;
                    if (block_spec.valid) {
                        block_artifact = writeCanonicalCompactModel(
                            instance, block_options, block_model_path,
                            block_model_spec);
                        ++result.external_gini_tree_canonical_artifact_generation_count;
                    }
                    const double block_build_seconds =
                        std::chrono::duration<double>(
                            PaperClock::now() - block_build_started).count();
                    total_model_build_seconds += block_build_seconds;

                    auto reopenOriginalSiblings = [&]() {
                        std::string left_reason;
                        std::string right_reason;
                        const bool left_ok = scheduler.setStatus(
                            left.id, ControllingLeafStatus::Open, "",
                            &left_reason);
                        const bool right_ok = scheduler.setStatus(
                            right.id, ControllingLeafStatus::Open, "",
                            &right_reason);
                        runtime[left.id].terminal_ready = false;
                        runtime[right.id].terminal_ready = false;
                        if (!left_ok || !right_ok) {
                            hard_failure = true;
                            result.external_gini_tree_failure_reason =
                                "round42_fail_closed_reopen_failed:" +
                                left_reason + ":" + right_reason;
                        }
                    };

                    if (!block_spec.valid || !block_artifact.written) {
                        ++result.round42_sibling_fallback_events;
                        round42_sibling_pairs_disabled.insert(pair_key);
                        reopenOriginalSiblings();
                        writeSiblingCoverage(
                            pair_key, left, right, block_id,
                            common_row_factoring, "model_build_fallback",
                            &block_spec, &block_artifact, nullptr,
                            std::min(left.lower_bound, right.lower_bound),
                            false, false, false, false, true,
                            block_spec.valid
                                ? block_artifact.failure_reason
                                : block_spec.reason);
                        if (hard_failure) break;
                    } else {
                        const double block_remaining = globalDeadlineRemaining();
                        if (block_remaining <= 0.0) {
                            reopenOriginalSiblings();
                            if (!hard_failure) stopAtDeadline();
                            break;
                        }
                        FixedIntervalMipRequest block_request;
                        block_request.interval_mip_policy =
                            options.external_gini_interval_mip_policy;
                        block_request.solve_kind =
                            FixedIntervalSolveKind::PaperTerminalMip;
                        block_request.leaf_id = block_id;
                        block_request.gamma_L = union_interval.lower;
                        block_request.gamma_U = union_interval.upper;
                        block_request.verified_cutoff = verified_ub;
                        block_request.global_deadline_remaining_seconds =
                            block_remaining;
                        block_request.new_leaf = true;
                        block_request.warm_start_enabled = false;
                        block_request.canonical_model_path =
                            block_artifact.path;
                        block_request.canonical_model_fingerprint =
                            block_artifact.sha256;
                        block_request.canonical_model_scope =
                            block_artifact.model_scope;
                        block_request.canonical_row_signature =
                            block_artifact.row_signature;
                        block_request.native_log_path =
                            artifact_dir / "native_logs" /
                            (block_id + "_terminal_mip.gurobi.log");
                        block_request.incremental_model_reuse_enabled = false;
                        block_request.retain_model_after_solve = false;
                        block_request.capture_native_bound_events = true;
                        configureRound60CandidateRequest(block_request);
                        const double block_process_launch =
                            processElapsedSeconds(options);
                        const double block_exact_launch = elapsedTelemetry();
                        const double block_other_bound = std::min(
                            otherRelevantMinimum(left.id),
                            otherRelevantMinimum(right.id));
                        ++result.external_gini_tree_terminal_mip_leaf_count;
                        ++result.external_gini_tree_exact_closure_launch_count;
                        ++result.round42_sibling_block_optimize_count;
                        const FixedIntervalMipOutcome block_outcome =
                            solveBudgeted(block_request);
                        mergeRound60CandidateOutcome(block_outcome);
                        optimize << block_id << ",MIP_BLOCK,"
                            << csvField(block_outcome.native_status) << ','
                            << block_outcome.optimize_return_code << ','
                            << block_remaining << ','
                            << block_outcome.solver_runtime_seconds << ','
                            << block_outcome.work << ',' << block_outcome.nodes
                            << ',' << block_outcome.simplex_iterations << ','
                            << block_outcome.barrier_iterations << ','
                            << block_outcome.memory_gb << ','
                            << block_request.canonical_model_fingerprint << ','
                            << block_outcome.in_memory_model_reused << ','
                            << block_outcome.integer_domain_restored << ','
                            << csvField(block_outcome.basis_reuse_status) << ','
                            << csvField(block_outcome.native_log_path) << '\n';
                        for (const FixedIntervalNativeBoundEvent& native_event :
                                block_outcome.native_bound_events) {
                            if (!native_event.native_bound_available ||
                                !native_event.bound_improved) continue;
                            writeGlobalTrace(
                                block_process_launch + block_outcome.round103_preparation_seconds +
                                    native_event.solver_runtime_seconds,
                                block_exact_launch + block_outcome.round103_preparation_seconds +
                                    native_event.solver_runtime_seconds,
                                native_event.processed_nodes <= 0.0
                                    ? "round42_sibling_root_bound"
                                    : "round42_sibling_bound_improvement",
                                block_id,
                                std::max(
                                    std::min(left.lower_bound,
                                             right.lower_bound),
                                    native_event.native_bound),
                                block_other_bound,
                                "gurobi_cb_union_mip_objbnd_valid_bound");
                        }
                        const PaperTerminalMipDecision block_terminal =
                            evaluatePaperTerminalMipDecision(block_outcome);
                        if (!block_terminal.valid) {
                            ++result.round42_sibling_fallback_events;
                            round42_sibling_pairs_disabled.insert(pair_key);
                            reopenOriginalSiblings();
                            writeSiblingCoverage(
                                pair_key, left, right, block_id,
                                common_row_factoring,
                                "validation_fallback", &block_spec,
                                &block_artifact, &block_outcome,
                                std::min(left.lower_bound, right.lower_bound),
                                false, false, false, false, true,
                                block_terminal.reason + ":" +
                                    block_outcome.failure_reason);
                            if (hard_failure) break;
                        } else {
                            ControllingLeaf union_block;
                            union_block.id = block_id;
                            union_block.gamma_L = union_interval.lower;
                            union_block.gamma_U = union_interval.upper;
                            union_block.parent_id =
                                left.parent_id + "_R42_UNION";
                            union_block.split_depth = left.split_depth;
                            union_block.child_index = -1;
                            union_block.base_lower_bound = std::min(
                                left.base_lower_bound,
                                right.base_lower_bound);
                            union_block.lower_bound = std::min(
                                left.lower_bound, right.lower_bound);
                            union_block.lower_bound_sources = {
                                "minimum_original_sibling_valid_bound"};
                            union_block.cutoff =
                                std::min(left.cutoff, right.cutoff);
                            union_block.status = ControllingLeafStatus::Open;
                            std::string coalesce_reason;
                            if (!scheduler.coalesceSiblingLeavesAtomically(
                                    left.id, right.id, union_block,
                                    &coalesce_reason)) {
                                ++result.round42_sibling_fallback_events;
                                round42_sibling_pairs_disabled.insert(pair_key);
                                reopenOriginalSiblings();
                                writeSiblingCoverage(
                                    pair_key, left, right, block_id,
                                    common_row_factoring,
                                    "atomic_replacement_fallback",
                                    &block_spec, &block_artifact,
                                    &block_outcome, union_block.lower_bound,
                                    false, false, false, false, true,
                                    coalesce_reason);
                                if (hard_failure) break;
                            } else {
                                ++result.round42_sibling_pairs_coalesced;
                                result.round42_sibling_replaced_leaf_count += 2;
                                ++result.round42_sibling_atomic_coverage_events;
                                PaperLeafRuntime& block_state = runtime[block_id];
                                block_state.artifact_ready = true;
                                block_state.artifact = block_artifact;
                                block_state.artifact_incumbent_epoch =
                                    incumbent_epoch;
                                block_state.lp_complete = true;
                                block_state.lp_incumbent_epoch =
                                    incumbent_epoch;
                                block_state.terminal_ready = true;
                                block_state.terminal_mip_started = true;
                                backend->discardLeaf(left.id);
                                backend->discardLeaf(right.id);
                                if (block_outcome.native_bound_available) {
                                    std::string merge_reason;
                                    if (!scheduler.mergeValidLowerBound(
                                            block_id,
                                            block_outcome.native_bound,
                                            "native_terminal_sibling_union_bound",
                                            &merge_reason)) {
                                        hard_failure = true;
                                        result.external_gini_tree_failure_reason =
                                            "round42_union_bound_merge_failed:" +
                                            merge_reason;
                                        break;
                                    }
                                }
                                bool incumbent_updated = false;
                                if (block_outcome.incumbent_available &&
                                    block_outcome.incumbent_independently_verified &&
                                    block_outcome.incumbent_objective <
                                        verified_ub - 1e-9) {
                                    verified_ub =
                                        block_outcome.incumbent_objective;
                                    ++incumbent_epoch;
                                    best_routes = block_outcome.incumbent_routes;
                                    std::string cutoff_reason;
                                    if (!scheduler.tightenVerifiedCutoff(
                                            verified_ub, &cutoff_reason)) {
                                        hard_failure = true;
                                        result.external_gini_tree_failure_reason =
                                            "round42_union_cutoff_tightening_failed:" +
                                            cutoff_reason;
                                        break;
                                    }
                                    incumbent_updated = true;
                                    writeGlobalTrace(
                                        processElapsedSeconds(options),
                                        elapsedTelemetry(),
                                        "incumbent_improvement", block_id,
                                        scheduler.findLeaf(block_id)
                                            ? scheduler.findLeaf(block_id)->lower_bound
                                            : union_block.lower_bound,
                                        otherRelevantMinimum(block_id),
                                        "independently_verified_sibling_union_incumbent");
                                }
                                const bool unresolved_union =
                                    block_terminal.leave_open_and_stop;
                                bool exact_closure = false;
                                if (unresolved_union) {
                                    ++result.round42_sibling_unresolved_union_count;
                                } else {
                                    const ControllingLeafStatus block_status =
                                        block_outcome.infeasible
                                            ? ControllingLeafStatus::Empty
                                            : ControllingLeafStatus::Closed;
                                    std::string close_reason;
                                    if (!scheduler.setStatus(
                                            block_id, block_status,
                                            block_terminal.reason,
                                            &close_reason)) {
                                        hard_failure = true;
                                        result.external_gini_tree_failure_reason =
                                            "round42_union_closure_failed:" +
                                            close_reason;
                                        break;
                                    }
                                    exact_closure = true;
                                }
                                const ControllingLeaf* final_block =
                                    scheduler.findLeaf(block_id);
                                const double final_block_bound = final_block
                                    ? final_block->lower_bound
                                    : union_block.lower_bound;
                                writeSiblingCoverage(
                                    pair_key, left, right, block_id,
                                    common_row_factoring,
                                    unresolved_union
                                        ? "unresolved_union_retained"
                                        : "atomic_exact_closure",
                                    &block_spec, &block_artifact,
                                    &block_outcome, final_block_bound,
                                    exact_closure, unresolved_union,
                                    incumbent_updated, true, false,
                                    block_terminal.reason);
                                events << elapsedTelemetry()
                                    << ",round42_terminal_sibling_block,"
                                    << block_id << ',' << union_interval.lower
                                    << ',' << union_interval.upper << ','
                                    << csvField(block_outcome.native_status)
                                    << ',' << scheduler.globalLowerBound() << ','
                                    << verified_ub << ','
                                    << csvField(block_terminal.reason) << '\n';
                                writeGlobalTrace(
                                    processElapsedSeconds(options),
                                    elapsedTelemetry(),
                                    unresolved_union
                                        ? "interruption"
                                        : (block_outcome.infeasible
                                            ? "infeasible_closure"
                                            : "terminal_sibling_union_closure"),
                                    block_id,
                                    unresolved_union
                                        ? final_block_bound
                                        : std::numeric_limits<double>::infinity(),
                                    scheduler.globalLowerBound(),
                                    block_terminal.reason);
                                if (scheduler.globalLowerBound() >
                                        global_before +
                                            scheduler.certificateTolerance()) {
                                    last_global_lb_improvement =
                                        elapsedTelemetry();
                                }
                                if (unresolved_union) {
                                    stopAtDeadline();
                                    break;
                                }
                                continue;
                            }
                        }
                    }
                }
            }
        }
        if (hard_failure || global_deadline_stop) break;
        if(round119) {
            round119->observe(best_routes,0);
            const auto d=round119->choose(bounded,round119Ancestors(bounded));
            if(d.available && commitRound119(bounded,d))continue;
        }
        if (terminal_state.terminal_mip_started) {
            hard_failure = true;
            result.external_gini_tree_failure_reason =
                "paper_same_leaf_terminal_mip_restart:" + bounded.id;
            break;
        }
        const double remaining = globalDeadlineRemaining();
        if (remaining <= 0.0) {
            stopAtDeadline();
            break;
        }
        // Classify a terminal-MIP leaf only when its one permitted native
        // optimize call is actually launched.  Reaching the global deadline
        // between the LP decision and this point leaves the leaf open without
        // creating a phantom optimize/lifecycle event.
        terminal_state.terminal_mip_started = true;
        ++result.external_gini_tree_terminal_mip_leaf_count;
        if (c6_nonblocking) {
            ++result.external_gini_tree_exact_closure_launch_count;
        }
        FixedIntervalMipRequest request;
        request.interval_mip_policy =
            options.external_gini_interval_mip_policy;
        request.solve_kind = FixedIntervalSolveKind::PaperTerminalMip;
        if(round119) {
            const auto ancestors=round119Ancestors(bounded);
            request.round119_terminal_event=[&,bounded,ancestors](const std::vector<RoutePlan>& routes,long long call) {
                round119->observe(routes,call);
                // Deadline/resource stopping always wins. Time never admits
                // the mathematical event or selects a new domain.
                if(globalDeadlineRemaining()<=0 || round119_pending)return false;
                const auto d=round119->choose(bounded,ancestors);
                if(!d.available)return false;
                const auto& p=round119->proof(d.proof);
                std::ostringstream f;f<<std::setprecision(17)<<"\"call\":"<<call
                    <<",\"leaf\":"<<std::quoted(bounded.id)<<",\"model\":"<<std::quoted(terminal_state.artifact.sha256)
                    <<",\"old_cutoff\":"<<verified_ub<<",\"proof_call\":"<<p.call
                    <<",\"U\":"<<round119->upper()<<",\"proof_bound\":"<<p.bound
                    <<",\"proof_cutoff\":"<<p.cutoff<<",\"margin\":"
                    <<std::min(p.bound,p.cutoff)-round119->upper()-scheduler.certificateTolerance();
                round119->record("termination_requested",f.str());round119_pending=true;return true;
            };
        }
        request.leaf_id = bounded.id;
        request.gamma_L = bounded.gamma_L;
        request.gamma_U = bounded.gamma_U;
        request.verified_cutoff =
            round127Md() ? proof_incumbent_launch : (c6_nonblocking ? verified_ub : verified_seed.objective);
        request.global_deadline_remaining_seconds = remaining;
        const bool round44_verified_terminal_start = round44_active &&
            adaptive_mip_starts == "verified";
        Verification round44_terminal_start_verification;
        bool round44_terminal_start_member = false;
        if (round44_verified_terminal_start) {
            round44_terminal_start_verification = options.round92_handling_activation
                ? round92AdmitWitness(instance, best_routes, options.lambda,
                                        verified_ub)
                : verifySolution(instance, best_routes, options.lambda);
            round44_terminal_start_member = verifiedMipStartInInterval(
                round44_terminal_start_verification.G,
                {bounded.gamma_L, bounded.gamma_U},
                std::fabs(bounded.gamma_U - root_gamma_U) <=
                    scheduler.certificateTolerance(),
                scheduler.certificateTolerance());
            backend->discardLeaf(bounded.id);
        }
        request.new_leaf = true;
        request.warm_start_enabled = round44_verified_terminal_start &&
            round44_terminal_start_verification.original_solution_feasible &&
            round44_terminal_start_verification.
                original_objective_recomputed &&
            round44_terminal_start_member;
        request.canonical_model_path = terminal_state.artifact.path;
        request.canonical_model_fingerprint = terminal_state.artifact.sha256;
        request.canonical_model_scope = terminal_state.artifact.model_scope;
        request.canonical_row_signature = terminal_state.artifact.row_signature;
        request.native_log_path = artifact_dir / "native_logs" /
            (bounded.id + "_terminal_mip.gurobi.log");
        if (request.warm_start_enabled) {
            request.verified_start_routes = best_routes;
            request.verified_start_source =
                "round44_independently_verified_hga_pool";
        } else {
            request.verified_start_routes.clear();
        }
        request.incremental_model_reuse_enabled = incremental_model_reuse;
        request.retain_model_after_solve = false;
        request.capture_native_bound_events = true;
        configureRound60CandidateRequest(request);
        const double terminal_process_launch =
            processElapsedSeconds(options);
        const double terminal_exact_launch = elapsedTelemetry();
        const double terminal_other_bound =
            otherRelevantMinimum(bounded.id);
        const FixedIntervalMipOutcome outcome = solveBudgeted(request);
        mergeRound60CandidateOutcome(outcome);
        if (round44_active) {
            round44_start_ledger << bounded.id << ','
                << csvField(adaptive_mip_starts) << ','
                << (round44_verified_terminal_start ? 1 : 0) << ','
                << (request.warm_start_enabled ? 1 : 0) << ',';
            if (round44_verified_terminal_start)
                round44_start_ledger <<
                    round44_terminal_start_verification.G;
            round44_start_ledger << ',' << round44_terminal_start_member << ','
                << (round44_verified_terminal_start &&
                    round44_terminal_start_verification.
                        original_objective_recomputed)
                << ',' << csvField(outcome.warm_start_status) << ',';
            if (round44_verified_terminal_start)
                round44_start_ledger <<
                    round44_terminal_start_verification.objective;
            round44_start_ledger << ','
                << csvField(outcome.warm_start_status) << ',';
            if (outcome.incumbent_available)
                round44_start_ledger << outcome.incumbent_objective;
            round44_start_ledger << '\n';
        }
        optimize << bounded.id << ",MIP," << csvField(outcome.native_status)
                 << ',' << outcome.optimize_return_code << ',' << remaining
                 << ',' << outcome.solver_runtime_seconds << ',' << outcome.work
                 << ',' << outcome.nodes << ',' << outcome.simplex_iterations
                 << ',' << outcome.barrier_iterations << ',' << outcome.memory_gb
                 << ',' << request.canonical_model_fingerprint << ','
                 << outcome.in_memory_model_reused << ','
                 << outcome.integer_domain_restored << ','
                 << csvField(outcome.basis_reuse_status) << ','
                 << csvField(outcome.native_log_path) << '\n';
        for (const FixedIntervalNativeBoundEvent& native_event :
                outcome.native_bound_events) {
            if (!native_event.native_bound_available ||
                !native_event.bound_improved) {
                continue;
            }
            writeGlobalTrace(
                terminal_process_launch + outcome.round103_preparation_seconds +
                    native_event.solver_runtime_seconds,
                terminal_exact_launch + outcome.round103_preparation_seconds +
                    native_event.solver_runtime_seconds,
                native_event.processed_nodes <= 0.0
                    ? "native_root_processing_bound"
                    : "terminal_mip_bound_improvement",
                bounded.id,
                std::max(
                    bounded.lower_bound, native_event.native_bound),
                terminal_other_bound,
                "gurobi_cb_mip_objbnd_valid_native_bound");
        }
        if (round127Md() && outcome.infeasible) {
            hard_failure=true;
            result.external_gini_tree_failure_reason="round127_md_root_mip_infeasible_despite_own_Start";
            break;
        }
        const PaperTerminalMipDecision terminal =
            evaluatePaperTerminalMipDecision(outcome);
        if(outcome.round107_scoped&&outcome.round107_open_stop&&!outcome.attempted&&outcome.failure_reason=="none") {
            stopScopedOpen(outcome);break;
        }
        if (!terminal.valid) {
            hard_failure = true;
            result.external_gini_tree_failure_reason = terminal.reason + ":" +
                (outcome.failure_reason.empty() ? "none" : outcome.failure_reason);
            break;
        }
        if (outcome.native_bound_available) {
            std::string reason;
            if (!scheduler.mergeValidLowerBound(
                    bounded.id, outcome.native_bound,
                    "native_terminal_mip_bound", &reason)) {
                hard_failure = true;
                result.external_gini_tree_failure_reason =
                    "paper_terminal_bound_merge_failed:" + reason;
                break;
            }
        }
        if (outcome.incumbent_available &&
            outcome.incumbent_independently_verified &&
            outcome.incumbent_objective < verified_ub - 1e-9) {
            verified_ub = outcome.incumbent_objective;
            ++incumbent_epoch;
            best_routes = outcome.incumbent_routes;
            if (c6_nonblocking) {
                std::string cutoff_reason;
                if (!scheduler.tightenVerifiedCutoff(
                        verified_ub, &cutoff_reason)) {
                    hard_failure = true;
                    result.external_gini_tree_failure_reason =
                        "c6_terminal_verified_cutoff_tightening_failed:" +
                        cutoff_reason;
                    break;
                }
            }
            writeGlobalTrace(
                processElapsedSeconds(options), elapsedTelemetry(),
                "incumbent_improvement", bounded.id,
                scheduler.findLeaf(bounded.id)
                    ? scheduler.findLeaf(bounded.id)->lower_bound
                    : bounded.lower_bound,
                otherRelevantMinimum(bounded.id),
                "independently_verified_native_incumbent");
        }
        mergeRound97Archive(bounded.id);
        if(round119 && outcome.round119_termination_requested) {
            std::ostringstream f;f<<"\"call\":"<<outcome.native_evidence_call
                <<",\"leaf\":"<<std::quoted(bounded.id)<<",\"status\":"<<std::quoted(outcome.native_status)
                <<",\"return_code\":"<<outcome.optimize_return_code;
            round119->record("native_returned",f.str());
            const auto disposition=evaluateRound119Return(outcome,globalDeadlineRemaining());
            if(disposition==Round119ReturnDisposition::Invalid)
                throw std::runtime_error("round119_unexpected_termination_return:"+outcome.native_status);
            if(disposition==Round119ReturnDisposition::ResourceStop) {
                round119->record("resource_or_limit_priority_no_resume",f.str());
                round119_pending=false;stopAtDeadline();
                result.external_gini_tree_failure_reason="round119_resource_limit_open:"+outcome.native_status;
                break;
            }
            if(round119->upper()<verified_ub-1e-9) {
                verified_ub=round119->upper();best_routes=round119->routes();++incumbent_epoch;
                std::string why;if(!scheduler.tightenVerifiedCutoff(verified_ub,&why))
                    throw std::runtime_error("round119_callback_U_handoff:"+why);
            }
            const auto* current=scheduler.findLeaf(bounded.id);
            if(!current)throw std::runtime_error("round119_return_missing_leaf");
            if(current->lower_bound+scheduler.certificateTolerance()>=verified_ub || outcome.optimal || outcome.infeasible) {
                round119->record("complete_old_scope_no_rebuild","\"leaf\":"+std::string("\"")+bounded.id+"\"");
                std::string why;if(!scheduler.setStatus(bounded.id,
                        outcome.infeasible?ControllingLeafStatus::Empty:ControllingLeafStatus::Fathomed,
                        "round119_returned_old_scope_complete_certificate",&why))
                    throw std::runtime_error("round119_old_scope_close:"+why);
                round119_pending=false;continue;
            }
            const auto d=round119->choose(*current,round119Ancestors(*current));
            if(!d.available)throw std::runtime_error("round119_returned_event_lost_predicate");
            const auto current_copy=*current;
            if(commitRound119(current_copy,d)) {
                if(globalDeadlineRemaining()<=0)stopAtDeadline();
                continue;
            }
        }
        if (outcome.round62_external_termination_requested) {
            round62_stopped=true;
            break;
        }
        if (terminal.leave_open_and_stop) {
            writeGlobalTrace(
                processElapsedSeconds(options), elapsedTelemetry(),
                "interruption", bounded.id,
                scheduler.findLeaf(bounded.id)
                    ? scheduler.findLeaf(bounded.id)->lower_bound
                    : bounded.lower_bound,
                otherRelevantMinimum(bounded.id),
                terminal.reason);
            if(terminal.reason=="native_optimal_physical_gap_open")result.notes.push_back(terminal.reason);
            else if (outcome.round107_open_stop) stopScopedOpen(outcome); else stopAtDeadline();
            break;
        }
        std::string close_reason;
        const ControllingLeafStatus close_status = outcome.infeasible
            ? ControllingLeafStatus::Empty : ControllingLeafStatus::Closed;
        if (!scheduler.setStatus(
                bounded.id, close_status, terminal.reason, &close_reason)) {
            hard_failure = true;
            result.external_gini_tree_failure_reason =
                "paper_terminal_leaf_closure_failed:" + close_reason;
            break;
        }
        events << elapsedTelemetry() << ",terminal_mip_complete," << bounded.id
               << ',' << bounded.gamma_L << ',' << bounded.gamma_U << ','
               << csvField(outcome.native_status) << ','
               << scheduler.globalLowerBound() << ',' << verified_ub << ','
               << csvField(terminal.reason) << '\n';
        writeGlobalTrace(
            processElapsedSeconds(options), elapsedTelemetry(),
            outcome.infeasible
                ? "infeasible_closure"
                : "terminal_mip_closure",
            bounded.id, std::numeric_limits<double>::infinity(),
            scheduler.globalLowerBound(), terminal.reason);
        if (scheduler.globalLowerBound() > global_before +
                scheduler.certificateTolerance()) {
            last_global_lb_improvement = elapsedTelemetry();
        }
    }

    if (build175.building) {
        const bool closed=!hard_failure && !global_deadline_stop && scheduler.everyRelevantLeafClosed();
        parent_trace<<"{\"event\":\""<<(closed ? "partition_closed" : "partition_incomplete")
                    <<"\",\"process_s\":"<<processElapsedSeconds(options)
                    <<",\"U\":"<<verified_ub<<",\"deadline\":"<<global_deadline_stop
                    <<",\"failure\":"<<hard_failure;
        writeRound174Cover(parent_trace,scheduler);
        parent_trace<<"}\n"<<std::flush;
    }
    const bool source_state_abandoned=native_evidence && !native_evidence->proofUsable();
    if(source_state_abandoned) {
        // Do not retain a monotone max, closed leaf or contracted half that
        // may depend on a revoked source. Preserve the abandoned state, then
        // establish a NEW full-domain open state using only F >= 0 and own U.
        std::ofstream abandoned(artifact_dir/"round133_abandoned_control_state.csv");
        abandoned<<"leaf_id,gamma_L,gamma_U,claimed_lower,status,reason\n";
        for(const auto& old:scheduler.leaves())
            abandoned<<std::setprecision(17)<<csvField(old.id)<<','<<old.gamma_L<<','<<old.gamma_U<<','
                <<old.lower_bound<<','<<controllingLeafStatusName(old.status)<<','
                <<csvField(native_evidence->proofFailureReason())<<'\n';
        abandoned.flush();abandoned.close();
        const bool abandonment_recorded=bool(abandoned);
        std::string why;
        if(!scheduler.abandonNativeSources(gini_max_possible,verified_ub,&why))
            throw std::runtime_error("source_rejection_fallback:"+why);
        runtime.clear();last_trace_global_bound=0;hard_failure=true;
        result.external_gini_tree_failure_reason="native_source_rejected_full_domain_open:"+
            native_evidence->proofFailureReason();
        if(!abandonment_recorded) {
            result.notes.push_back("abandoned_control_state_evidence_missing_or_incomplete");
            result.external_gini_tree_failure_reason+=";abandoned_control_state_evidence_missing_or_incomplete";
        }
        events<<elapsedTelemetry()<<",source_revocation_full_domain_open,R133_FULL_DOMAIN_OPEN,0,"
            <<gini_max_possible<<",OPEN,0,"<<verified_ub<<','
            <<csvField(native_evidence->proofFailureReason())<<'\n';
    }
    const auto round154_proof_scheduler=round154ProofLedger(scheduler,!source_state_abandoned);
    round154WriteLedger(artifact_dir/"round154_proof_ledger.json",scheduler,round154_proof_scheduler,!source_state_abandoned);
    const auto& final_proof_scheduler=round154Enabled()?round154_proof_scheduler:scheduler;
    std::ofstream leaves(leaf_path);
    leaves << "leaf_id,parent_id,depth,child_index,gamma_L,gamma_U,"
              "base_lower_bound,lower_bound,status,lp_complete,lp_optimal,"
              "lp_infeasible,lp_bound,terminal_mip_started,"
              "terminal_ready,coalesced_block_id,coverage_member_ids,"
              "c6_native_phase_count,c6_frontier_milestone_reached,"
              "c6_children_ready,single_child_contraction_parent,"
              "strict_infeasible_half_verified,"
              "contracted_infeasible_gamma_L,contracted_infeasible_gamma_U,"
              "contraction_source,closure_source,"
              "lower_bound_sources\n";
    long long final_count = 0;
    long long open_count = 0;
    long long closed_count = 0;
    bool all_bounds_valid = true;
    for (const ControllingLeaf& leaf : final_proof_scheduler.leaves()) {
        const auto state_it = runtime.find(leaf.id);
        const PaperLeafRuntime* state = state_it == runtime.end()
            ? nullptr : &state_it->second;
        std::ostringstream sources;
        for (std::size_t index = 0; index < leaf.lower_bound_sources.size();
             ++index) {
            if (index) sources << ';';
            sources << leaf.lower_bound_sources[index];
        }
        leaves << leaf.id << ',' << csvField(leaf.parent_id) << ','
               << leaf.split_depth << ',' << leaf.child_index << ','
               << std::setprecision(17) << leaf.gamma_L << ',' << leaf.gamma_U
               << ',' << leaf.base_lower_bound << ',' << leaf.lower_bound << ','
               << controllingLeafStatusName(leaf.status) << ','
               << (state && state->lp_complete) << ','
               << (state && state->lp.optimal) << ','
               << (state && state->lp.infeasible) << ','
               << (state ? state->lp.lower_bound : 0.0) << ','
               << (state && state->terminal_mip_started) << ','
               << (state && state->terminal_ready) << ','
               << csvField(leaf.coalesced_block_id) << ','
               << csvField(join(leaf.coverage_member_ids)) << ','
               << (state ? state->c6_native_phase_count : 0) << ','
               << (state && state->c6_frontier_milestone_reached) << ','
               << (state && state->c6_children_ready) << ','
               << leaf.single_child_contraction_parent << ','
               << leaf.strict_infeasible_half_verified << ',';
        if (leaf.single_child_contraction_parent) {
            leaves << leaf.contracted_infeasible_gamma_L << ','
                   << leaf.contracted_infeasible_gamma_U;
        } else {
            leaves << ',';
        }
        leaves << ',' << csvField(leaf.contraction_source) << ','
               << csvField(leaf.closure_source) << ','
               << csvField(sources.str()) << '\n';
        if (leaf.status == ControllingLeafStatus::Replaced ||
            leaf.status == ControllingLeafStatus::Coalesced ||
            leaf.parent_replaced) continue;
        ++final_count;
        all_bounds_valid = all_bounds_valid &&
            validFinalEnvelopeLeafBound(
                leaf.lower_bound,
                leaf.status == ControllingLeafStatus::Empty);
        if (leaf.status == ControllingLeafStatus::Open ||
            leaf.status == ControllingLeafStatus::Invalid ||
            leaf.status == ControllingLeafStatus::TerminalReady) {
            ++open_count;
        } else {
            ++closed_count;
        }
    }

    std::string coverage_reason;
    result.external_gini_tree_parent_child_coverage_valid =
        scheduler.parentChildCoverageValid(&coverage_reason);
    result.external_gini_tree_all_relevant_leaves_closed =
        !source_state_abandoned && final_proof_scheduler.everyRelevantLeafClosed();
    if (round128_requires_chain) {
        const auto* root = scheduler.findLeaf("L0");
        result.external_gini_tree_all_relevant_leaves_closed =
            result.external_gini_tree_all_relevant_leaves_closed && root &&
            root->status == ControllingLeafStatus::Closed &&
            root->closure_source == "native_terminal_mip_optimal";
    }
    result.external_gini_tree_all_leaf_bounds_valid = all_bounds_valid;
    result.external_gini_tree_leaf_bounds_monotone =
        scheduler.leafBoundsMonotone();
    result.external_gini_tree_global_bound_monotone =
        scheduler.globalBoundMonotone();
    result.external_gini_tree_global_lower_bound = final_proof_scheduler.globalLowerBound();
    result.external_gini_tree_verified_upper_bound = verified_ub;
    result.external_gini_tree_final_leaf_count = final_count;
    result.external_gini_tree_open_leaf_count = open_count;
    result.external_gini_tree_closed_leaf_count = closed_count;
    result.lower_bound = final_proof_scheduler.globalLowerBound();
    result.round62_archive_mode=options.round61_candidate_mode;
    result.round62_threshold_mode=options.round62_threshold_mode;
    result.round62_archive_evidence_persisted=round61_session && round61_session->evidence_persisted;
    result.round62_control_upper_bound=verified_ub;
    result.round62_archive_upper_bound=round61_session && round61_session->archive.verified
        ? round61_session->archive.objective:verified_ub;
    result.round62_archive_construction_seconds=round61_session?round61_session->construction_seconds:0;
    result.round62_external_stop_requested=round62_stopped;
    const auto round62_final=evaluateRound62Passive(round62_snapshot("",""));
    if (round62_passive && round62_final.valid) result.lower_bound=round62_final.lower_bound;
    double round62_usable_ub=verified_ub;
    if (round62_passive && round61_session && round61_session->archive.verified &&
        round61_session->archive.objective < round62_usable_ub) {
        // Final result selection only: control cutoff, epoch and ledger remain untouched.
        round62_usable_ub=round61_session->archive.objective;
        best_routes=round61_session->archive.routes;
    }
    result.upper_bound = round62_usable_ub;
    result.routes = best_routes;
    result.verification = options.round92_handling_activation
        ? round92AdmitWitness(instance, best_routes, options.lambda,
                                round62_usable_ub)
        : verifySolution(instance, best_routes, options.lambda);
    if (options.round92_handling_activation)
        result.upper_bound = round62_usable_ub = result.verification.objective;
    result.objective = result.verification.objective;
    result.G = result.verification.G;
    result.P = result.verification.P;
    result.final_inventory = result.verification.final_inventory;
    result.gap = std::fabs(round62_usable_ub) > 1e-12
        ? std::max(0.0, (round62_usable_ub - result.lower_bound) /
                         std::fabs(round62_usable_ub))
        : 0.0;
    result.external_gini_tree_feasibility_consistency_gate =
        result.verification.original_solution_feasible &&
        result.verification.original_objective_recomputed &&
        result.verification.errors.empty();
    writeGlobalTrace(
        processElapsedSeconds(options), elapsedTelemetry(),
        "finalization", "", result.lower_bound,
        std::numeric_limits<double>::infinity(),
        hard_failure
            ? "hard_failure_final_valid_bound"
            : (global_deadline_stop
                ? "graceful_deadline_final_valid_bound"
                : (round107_stopped ? "scoped_open_stop_final_valid_bound" : "completed_exact_tree_final_bound")));
    backend->release();
    copyPaperBackendStats(result, backend->stats());
    result.external_gini_tree_model_build_seconds += total_model_build_seconds;
    result.external_gini_tree_canonical_artifact_generation_seconds =
        total_model_build_seconds;
    result.external_gini_tree_final_stagnation_seconds =
        last_global_lb_improvement >= 0.0
            ? std::max(0.0, elapsedTelemetry() - last_global_lb_improvement)
            : elapsedTelemetry();
    result.external_gini_tree_lifecycle_complete = !hard_failure &&
        result.external_gini_tree_optimize_count ==
            result.external_gini_tree_lp_optimize_count +
            result.external_gini_tree_partial_mip_optimize_count +
            result.external_gini_tree_terminal_mip_optimize_count &&
        result.external_gini_tree_terminal_mip_leaf_count ==
            result.external_gini_tree_terminal_mip_optimize_count &&
        result.external_gini_tree_model_count ==
            result.external_gini_tree_model_free_count &&
        result.external_gini_tree_environment_count ==
            result.external_gini_tree_environment_free_count &&
        (incremental_model_reuse
            ? result.external_gini_tree_same_leaf_resume_count ==
                result.external_gini_tree_in_memory_model_reuse_count
            : result.external_gini_tree_same_leaf_resume_count == 0) &&
        (!incremental_model_reuse ||
            result.external_gini_tree_integer_domain_restore_count ==
                result.external_gini_tree_lp_optimize_count) &&
        (options.round107_frontier_struct
            ? result.external_gini_tree_fresh_restart_count == result.external_gini_tree_partial_mip_optimize_count + result.external_gini_tree_terminal_mip_optimize_count
            : result.external_gini_tree_fresh_restart_count == 0) &&
        result.external_gini_tree_child_restart_count == 0 &&
        result.external_gini_tree_reset_call_count == 0;
    if (round128_requires_chain) {
        result.external_gini_tree_lifecycle_complete =
            result.external_gini_tree_lifecycle_complete &&
            result.external_gini_tree_optimize_count == 2 &&
            result.external_gini_tree_lp_optimize_count == 1 &&
            result.external_gini_tree_terminal_mip_optimize_count == 1 &&
            result.external_gini_tree_partial_mip_optimize_count == 0 &&
            result.external_gini_tree_canonical_artifact_invalidation_count == 0 &&
            result.external_gini_tree_warm_start_submitted_count == 1;
    }

    ExternalGiniTreeCertificateInput certificate_input;
    certificate_input.complete_root_coverage =
        result.external_gini_tree_root_coverage_valid;
    certificate_input.parent_child_coverage_valid =
        result.external_gini_tree_parent_child_coverage_valid;
    certificate_input.all_relevant_leaves_closed =
        result.external_gini_tree_all_relevant_leaves_closed;
    certificate_input.all_leaf_bounds_valid = all_bounds_valid;
    certificate_input.global_bound_valid = std::isfinite(result.lower_bound);
    certificate_input.global_bound_monotone =
        result.external_gini_tree_global_bound_monotone;
    certificate_input.leaf_bounds_monotone =
        result.external_gini_tree_leaf_bounds_monotone;
    certificate_input.verified_global_ub =
        result.external_gini_tree_feasibility_consistency_gate;
    certificate_input.lifecycle_complete =
        result.external_gini_tree_lifecycle_complete;
    certificate_input.feasibility_consistency_gate =
        result.external_gini_tree_feasibility_consistency_gate;
    certificate_input.global_lb = result.lower_bound;
    certificate_input.verified_ub = verified_ub;
    certificate_input.tolerance = scheduler.certificateTolerance();
    if (round62_passive) {
        certificate_input.verified_ub=round62_usable_ub;
        // Logical closure relative to U_usable is checked on the full snapshot;
        // no leaf status is rewritten and native termination remains INTERRUPTED.
        certificate_input.all_relevant_leaves_closed=round62_final.valid && round62_final.certified;
        certificate_input.feasibility_consistency_gate=certificate_input.feasibility_consistency_gate && round62_native_quality &&
            std::fabs(result.objective-round62_usable_ub)<=scheduler.certificateTolerance();
    }
    const ExternalGiniTreeCertificateDecision certificate =
        evaluateExternalGiniTreeCertificate(certificate_input);
    result.round62_external_certificate=round62_passive && certificate.certified;
    result.external_gini_tree_strict_certified = certificate.certified;
    result.external_gini_tree_certificate_class = certificate.certificate_class;
    result.external_gini_tree_certificate_rejection_reason =
        certificate.rejection_reason;
    result.strict_certified_original_problem = certificate.certified;
    result.strict_certificate_class = certificate.certificate_class;
    result.strict_certificate_rejection_reason = certificate.rejection_reason;
    if (round48_active) {
        const bool false_certificate =
            result.strict_certified_original_problem && !certificate.certified;
        round48_certificate_ledger
            << csvField(instance.name) << ',' << certificate.certified << ','
            << csvField(certificate.certificate_class) << ','
            << csvField(certificate.rejection_reason) << ','
            << result.external_gini_tree_root_coverage_valid << ','
            << result.external_gini_tree_parent_child_coverage_valid << ','
            << result.external_gini_tree_all_relevant_leaves_closed << ','
            << result.external_gini_tree_all_leaf_bounds_valid << ','
            << result.external_gini_tree_leaf_bounds_monotone << ','
            << result.external_gini_tree_global_bound_monotone << ','
            << result.external_gini_tree_lifecycle_complete << ','
            << result.external_gini_tree_feasibility_consistency_gate << ','
            << result.lower_bound << ',' << result.upper_bound << ','
            << result.gap << ',' << false_certificate << '\n';
        round48_certificate_ledger.flush();
    }
    if (round49_active) {
        const bool false_certificate =
            result.strict_certified_original_problem && !certificate.certified;
        round49_certificate_ledger
            << csvField(instance.name) << ',' << certificate.certified << ','
            << csvField(certificate.certificate_class) << ','
            << csvField(certificate.rejection_reason) << ','
            << result.external_gini_tree_root_coverage_valid << ','
            << result.external_gini_tree_parent_child_coverage_valid << ','
            << result.external_gini_tree_all_relevant_leaves_closed << ','
            << result.external_gini_tree_all_leaf_bounds_valid << ','
            << result.external_gini_tree_leaf_bounds_monotone << ','
            << result.external_gini_tree_global_bound_monotone << ','
            << result.external_gini_tree_lifecycle_complete << ','
            << result.external_gini_tree_feasibility_consistency_gate << ','
            << result.lower_bound << ',' << result.upper_bound << ','
            << result.gap << ',' << false_certificate << '\n';
        round49_certificate_ledger.flush();
    }
    result.strict_lower_bound_source =
        round44_active
            ? "minimum_valid_parent_lp_strengthened_envelope_lp_complete_"
              "bound_driven_lookahead_partition_native_target_or_exact_mip_"
              "bound_over_round44_c6_coverage"
        : (round43_active
            ? "minimum_valid_inherited_parent_lp_complete_depth_d_"
              "lookahead_partition_or_exact_envelope_parent_mip_bound_over_"
              "round43_nested_coverage"
        : (round42_sibling_coalescing
            ? "minimum_valid_inherited_lp_open_native_target_exact_mip_or_"
              "unresolved_sibling_union_bound_over_round42_coverage_objects"
        : (c6_nonblocking
            ? "minimum_valid_inherited_lp_open_native_target_or_exact_mip_"
              "bound_over_round31_c6_leaves"
            : (c5_bound_target
                ? "minimum_valid_inherited_lp_partial_native_or_exact_mip_"
                  "bound_over_round30_c5_leaves"
                : "minimum_valid_inherited_lp_or_terminal_mip_bound_over_"
                  "paper_leaves"))));
    if(round154Enabled()&&round153().accepted&&round154().complete_root&&!source_state_abandoned)
        result.strict_lower_bound_source="minimum_over_covered_frontier_of_max_raw_search_bound_and_cutoff_complement_own_root_floor";
    result.status = certificate.certified
        ? "optimal"
        : (hard_failure
            ? (c6_nonblocking
                ? "round31_c6_external_gini_tree_failed"
                : (c5_bound_target
                    ? "round30_c5_external_gini_tree_failed"
                    : (c4_incremental
                        ? "round29_c4_external_gini_tree_failed"
                        : "paper_external_gini_tree_failed")))
            : (global_deadline_stop
                ? (c6_nonblocking
                    ? "round31_c6_external_gini_tree_time_limit"
                    : (c5_bound_target
                        ? "round30_c5_external_gini_tree_time_limit"
                        : (c4_incremental
                            ? "round29_c4_external_gini_tree_time_limit"
                            : "paper_external_gini_tree_time_limit")))
                : (c6_nonblocking
                    ? "round31_c6_external_gini_tree_not_certified"
                    : (c5_bound_target
                        ? "round30_c5_external_gini_tree_not_certified"
                        : (c4_incremental
                            ? "round29_c4_external_gini_tree_not_certified"
                            : "paper_external_gini_tree_not_certified")))));
    result.certificate = certificate.certified
        ? (round44_active
            ? "Round 44 C6-compatible envelope-tail-repair certificate: "
              "exact K4 initial coverage, complete bound-driven lookahead "
              "profiles, validity-audited source-interval affine facets, "
              "separately logged unchanged C6 and conservative decisions, "
              "atomic midpoint replacement, native mathematical targets, "
              "exact terminal closure, monotone valid bounds, and an "
              "independently verified global incumbent."
        : (round43_active
            ? "Round 43 unified envelope-refinement certificate: complete "
              "K0 initial coverage, complete depth-d LP profiles, "
              "validity-audited affine lower-envelope inheritance only to "
              "nested descendants, atomic midpoint refinement, exact "
              "unsplit-parent MIPs, monotone valid bounds, symmetric model "
              "lifecycle, and an independently verified global incumbent."
        : (round42_sibling_coalescing
            ? "Round 42 C6 terminal-sibling certificate: unchanged C6 "
              "pre-terminal decisions, exact sibling identity, atomic "
              "sibling-to-union coverage replacement, union-only native "
              "bounds, exact segmented block closures, monotone valid "
              "bounds, symmetric model lifecycle, and an independently "
              "verified global incumbent."
        : (c6_nonblocking
            ? "Round 31 C6 engineering-exact certificate: complete range and "
              "atomic coverage, parameter-free strict-frontier native-bound "
              "targets, lazy current-bound child decisions, open-parent "
              "requeue without forced delayed splits, exact closures, "
              "monotone valid bounds, symmetric model lifecycle, and "
              "independently verified global incumbent."
            : (c5_bound_target
                ? "Round 30 C5 engineering-exact certificate: complete range "
                  "and atomic coverage, complete parent/child LP decisions, "
                  "validity-gated mathematical parent native-bound targets, "
                  "exact remaining MIPs, monotone valid bounds, symmetric "
                  "model lifecycle, and independently verified global "
                  "incumbent."
                : (c4_incremental
                    ? "Round 29 C4 engineering-exact certificate: complete "
                      "range and atomic coverage, complete parent/child LP "
                      "benefit decisions, exact unsplit-parent terminal MIPs, "
                      "monotone valid bounds, same-leaf model lifecycle "
                      "symmetry, and independently verified global incumbent."
                    : "Round 27 engineering-exact paper external-tree "
                      "certificate: exact interval coverage, complete optimal "
                      "LP event decisions, exactly-once terminal MIPs, every "
                      "relevant leaf closed, monotone valid bounds, completed "
                      "no-restart lifecycle, and independently verified "
                      "global incumbent."))))))
        : "Paper external-tree strict certificate rejected: " +
            certificate.rejection_reason;
    if (round43_atlas) {
        result.external_gini_tree_strict_certified = false;
        result.external_gini_tree_certificate_class =
            "diagnostic_structural_atlas_only";
        result.external_gini_tree_certificate_rejection_reason =
            "round43_atlas_intentionally_omits_exact_parent_closures";
        result.strict_certified_original_problem = false;
        result.strict_certificate_class =
            "diagnostic_structural_atlas_only";
        result.strict_certificate_rejection_reason =
            "round43_atlas_intentionally_omits_exact_parent_closures";
        result.status = "round43_structural_atlas_complete";
        result.certificate =
            "Round 43 structural atlas only; no exact certificate claimed.";
    }
    if (round44_atlas) {
        result.external_gini_tree_strict_certified = false;
        result.external_gini_tree_certificate_class =
            "diagnostic_structural_atlas_only";
        result.external_gini_tree_certificate_rejection_reason =
            "round44_atlas_intentionally_omits_exact_parent_closures";
        result.strict_certified_original_problem = false;
        result.strict_certificate_class =
            "diagnostic_structural_atlas_only";
        result.strict_certificate_rejection_reason =
            "round44_atlas_intentionally_omits_exact_parent_closures";
        result.status = "round44_structural_atlas_complete";
        result.certificate =
            "Round 44 structural atlas only; no exact certificate claimed.";
    }
    if (options.round45_counterfactual_mode != "off") {
        const bool local_parent_exact = certificate.certified;
        result.external_gini_tree_strict_certified = false;
        result.external_gini_tree_certificate_class =
            local_parent_exact ? "diagnostic_parent_range_exact"
                               : "diagnostic_parent_range_not_exact";
        result.external_gini_tree_certificate_rejection_reason =
            "counterfactual_restricted_range_not_original_problem";
        result.strict_certified_original_problem = false;
        result.strict_certificate_class =
            "diagnostic_parent_range_not_original_problem";
        result.strict_certificate_rejection_reason =
            "counterfactual_restricted_range_not_original_problem";
        result.status = local_parent_exact
            ? "round45_counterfactual_parent_exact"
            : (global_deadline_stop
                ? "round45_counterfactual_parent_time_limit"
                : "round45_counterfactual_parent_not_exact");
        result.certificate = local_parent_exact
            ? "Exact certificate for the restricted counterfactual parent "
              "range only; not an original-problem certificate."
            : "Restricted counterfactual parent range not certified exactly.";
    }
    if (round48_counterfactual_active) {
        const bool local_exact = certificate.certified &&
            result.round48_counterfactual_performed;
        result.external_gini_tree_strict_certified = false;
        result.external_gini_tree_certificate_class = local_exact
            ? "diagnostic_matched_action_exact"
            : "diagnostic_matched_action_not_exact";
        result.external_gini_tree_certificate_rejection_reason =
            "round48_counterfactual_not_original_problem_certificate";
        result.strict_certified_original_problem = false;
        result.strict_certificate_class =
            result.external_gini_tree_certificate_class;
        result.strict_certificate_rejection_reason =
            result.external_gini_tree_certificate_rejection_reason;
        result.status = local_exact
            ? "round48_counterfactual_exact"
            : (global_deadline_stop
                ? "round48_counterfactual_time_limit"
                : "round48_counterfactual_not_exact");
        result.certificate = local_exact
            ? "Matched Round 48 action counterfactual completed exact closure; "
              "diagnostic only and not an original-problem certificate."
            : "Matched Round 48 action counterfactual did not complete exact "
              "closure; diagnostic only.";
    }
    if (round48_active) {
        events.flush();
        optimize.flush();
        lp_ledger.flush();
        bound_ledger.flush();
        split_ledger.flush();
        c6_split_ledger.flush();
        round47_adaptive_mass_ledger.flush();
        global_trace.flush();
        native_targets.flush();
        initial_decomposition.flush();
        round48_amf_ledger.flush();
        round48_strength_ledger.flush();
        round48_registry_ledger.flush();
        round48_model_size_ledger.flush();
        round48_certificate_ledger.flush();
        std::vector<std::filesystem::path> artifact_files;
        for (const auto& entry :
             std::filesystem::recursive_directory_iterator(artifact_dir)) {
            if (!entry.is_regular_file()) continue;
            const auto path = entry.path();
            if (path == round48_artifact_manifest_path ||
                path == round48_completion_marker_path) continue;
            artifact_files.push_back(path);
        }
        std::sort(artifact_files.begin(), artifact_files.end());
        std::ofstream artifact_manifest(round48_artifact_manifest_path);
        artifact_manifest << "path,sha256,size_bytes\n";
        for (const auto& path : artifact_files) {
            artifact_manifest << csvField(
                std::filesystem::relative(path, artifact_dir).generic_string())
                << ',' << fileSha256(path) << ','
                << std::filesystem::file_size(path) << '\n';
        }
        artifact_manifest.flush();
        std::ofstream completion(round48_completion_marker_path);
        completion << std::setprecision(17)
            << "{\n"
            << "  \"schema\": \"round48-completion-marker-v1\",\n"
            << "  \"completed\": " << (!hard_failure ? "true" : "false")
            << ",\n  \"instance\": " << csvField(instance.name) << ",\n"
            << "  \"strict_certificate\": "
            << (certificate.certified ? "true" : "false") << ",\n"
            << "  \"decision_count\": " << result.round48_amf_decision_count
            << ",\n  \"rescue_count\": " << result.round48_amf_rescue_count
            << ",\n  \"invalid_profile_fallback_count\": "
            << result.round48_amf_invalid_profile_fallback_count
            << ",\n  \"extra_lp_count\": " << result.round48_amf_extra_lp_count
            << ",\n  \"extra_mip_count\": " << result.round48_amf_extra_mip_count
            << ",\n  \"failure_reason\": "
            << csvField(result.external_gini_tree_failure_reason) << "\n}\n";
        completion.flush();
    }
    if (round49_active) {
        events.flush();
        optimize.flush();
        lp_ledger.flush();
        bound_ledger.flush();
        split_ledger.flush();
        c6_split_ledger.flush();
        round47_adaptive_mass_ledger.flush();
        global_trace.flush();
        native_targets.flush();
        initial_decomposition.flush();
        round49_rc_decision_ledger.flush();
        round49_rc_variable_domain_ledger.flush();
        round49_lp_primal_dual_ledger.flush();
        round49_model_size_ledger.flush();
        round49_certificate_ledger.flush();
        std::vector<std::filesystem::path> artifact_files;
        for (const auto& entry :
             std::filesystem::recursive_directory_iterator(artifact_dir)) {
            if (!entry.is_regular_file()) continue;
            const auto path = entry.path();
            if (path == round49_artifact_manifest_path ||
                path == round49_completion_marker_path) continue;
            artifact_files.push_back(path);
        }
        std::sort(artifact_files.begin(), artifact_files.end());
        std::ofstream artifact_manifest(round49_artifact_manifest_path);
        artifact_manifest << "path,sha256,size_bytes\n";
        for (const auto& path : artifact_files) {
            artifact_manifest << csvField(
                std::filesystem::relative(path, artifact_dir).generic_string())
                << ',' << fileSha256(path) << ','
                << std::filesystem::file_size(path) << '\n';
        }
        artifact_manifest.flush();
        std::ofstream completion(round49_completion_marker_path);
        completion << std::setprecision(17)
            << "{\n"
            << "  \"schema\": \"round49-completion-marker-v1\",\n"
            << "  \"completed\": " << (!hard_failure ? "true" : "false")
            << ",\n  \"instance\": " << csvField(instance.name) << ",\n"
            << "  \"strict_certificate\": "
            << (certificate.certified ? "true" : "false") << ",\n"
            << "  \"selected_rule\": "
            << csvField(options.round49_k1_am_rc) << ",\n"
            << "  \"profile_version\": "
            << csvField(kRound49RCProfileVersion) << ",\n"
            << "  \"decision_count\": " << result.round49_rc_decision_count
            << ",\n  \"reduced_cost_valid_decision_count\": "
            << result.round49_rc_valid_decision_count
            << ",\n  \"rescue_count\": " << result.round49_rc_rescue_count
            << ",\n  \"invalid_profile_fallback_count\": "
            << result.round49_rc_invalid_profile_fallback_count
            << ",\n  \"extra_lp_count\": " << result.round49_rc_extra_lp_count
            << ",\n  \"extra_mip_count\": " << result.round49_rc_extra_mip_count
            << ",\n  \"failure_reason\": "
            << csvField(result.external_gini_tree_failure_reason) << "\n}\n";
        completion.flush();
    }
    if (result.external_gini_tree_failure_reason.empty()) {
        result.external_gini_tree_failure_reason = "none";
    }
    result.runtime_seconds = elapsedTelemetry();
    result.wall_time_seconds = result.runtime_seconds;
    result.actual_runtime_seconds = result.runtime_seconds;
    // This independent proof remains valid after the complete conservative
    // source revocation above. No native status, bound or closed leaf is repaired.
    if (round127().mode=="ms2")
        applyIndependentZeroCertificate(instance, options.lambda, result, true);
    result.runtime_seconds = elapsedTelemetry();
    result.wall_time_seconds = result.runtime_seconds;
    result.actual_runtime_seconds = result.runtime_seconds;
    result.graceful_deadline_finalization = global_deadline_stop &&
        !hard_failure;
    return result;
}

} // namespace ebrp
