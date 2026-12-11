#pragma once

#include "ControllingLeafScheduler.hpp"
#include "FixedIntervalMipBackend.hpp"
#include "Round174ParentCredit.hpp"
#include <iomanip>
#include <ostream>

namespace ebrp {

inline void writePaidIntervalLp(std::ostream& out, const PaidIntervalLp& lp) {
    out << "{\"leaf\":" << std::quoted(lp.leaf) << ",\"call\":" << lp.call
        << ",\"sha\":" << std::quoted(lp.model_sha) << ",\"epoch\":" << lp.epoch
        << ",\"generation\":" << lp.generation << ",\"lo\":" << lp.lower << ",\"hi\":" << lp.upper
        << ",\"cutoff\":" << lp.cutoff << ",\"raw\":" << lp.raw
        << ",\"qualified\":" << lp.qualified << ",\"valid\":" << lp.valid << '}';
}

inline void writeRound174Cover(std::ostream& out, const ControllingLeafScheduler& scheduler) {
    out << ",\"scheduler_L\":" << scheduler.globalLowerBound() << ",\"leaves\":[";
    bool first = true;
    for (const auto& leaf : scheduler.leaves()) {
        if (leaf.parent_replaced || leaf.status == ControllingLeafStatus::Replaced ||
            leaf.status == ControllingLeafStatus::Coalesced) continue;
        if (!first) out << ',';
        first = false;
        out << "{\"id\":" << std::quoted(leaf.id) << ",\"lo\":" << leaf.gamma_L << ",\"hi\":" << leaf.gamma_U
            << ",\"b\":" << leaf.lower_bound << ",\"c\":" << leaf.cutoff
            << ",\"status\":" << std::quoted(controllingLeafStatusName(leaf.status)) << '}';
    }
    out << ']';
}

inline void writeRound174Return(std::ostream& out, const FixedIntervalMipOutcome& value) {
    out << ",\"call\":" << value.native_evidence_call << ",\"attempted\":" << value.attempted
        << ",\"status\":" << std::quoted(value.native_status) << ",\"rc\":" << value.optimize_return_code
        << ",\"reason\":" << std::quoted(value.failure_reason) << ",\"ObjBoundC\":";
    if (value.round174_objbound_available) out << value.round174_objbound; else out << "null";
    out << ",\"lp_obj\":";
    if (value.lp_objective_value_available) out << value.lp_objective_value; else out << "null";
    out << ",\"qualified_return\":";
    if (value.native_bound_available) out << value.native_bound; else out << "null";
    out << ",\"verified_return_U\":";
    if (value.incumbent_available && value.incumbent_independently_verified) out << value.incumbent_objective;
    else out << "null";
    out << ",\"sec\":" << value.solver_runtime_seconds << ",\"Work\":" << value.work
        << ",\"nodes\":" << value.nodes << ",\"target_seen\":" << value.native_bound_target_reached
        << ",\"termination_requested\":" << value.native_bound_target_termination_requested
        << ",\"reused_model\":" << value.in_memory_model_reused
        << ",\"retention\":" << std::quoted(value.retained_state_classification)
        << ",\"model_build_s\":" << value.model_build_seconds << ",\"model_read_s\":" << value.model_read_seconds
        << ",\"start_s\":" << value.round68_start_seconds << ",\"start\":" << std::quoted(value.warm_start_status)
        << ",\"start_submitted\":" << value.warm_start_submitted << ",\"start_obj\":" << value.round68_start_objective
        << ",\"start_readback\":" << value.round68_start_readback_valid
        << ",\"rows_valid\":" << value.round68_start_rows_valid << ",\"objective_valid\":" << value.round68_start_objective_valid;
}
} // namespace ebrp
