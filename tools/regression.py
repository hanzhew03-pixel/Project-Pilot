"""Run named offline suites from the repository root. No install or live input.

core is stdlib-only for the python -B -S CI sandbox; training requires NumPy; all runs every group.
"""
import argparse
import sys
import unittest

GROUPS = {
    "motion": """boost_screen contact_heights flight_compare jump_audit jump_batch
        jump_compare jump_field jump_phase jump_energy control_history flight_clock straight_accel ground_history
        mixed_audit air_reset reset_forecast kick_history kick_options wall_retention wall_decay
        contact_area wall_margin profile_transfer slide_history transfer_lab skill_chain skill_timing
        physics_confidence motion_gate flight_metrics physics_screen pilot_sim urban_arena
        roof_drill roof_curriculum roof_stress sweep_reference sweep_comparison motion_bench
        urban_boundaries urban_hop_robustness action_tape wall_contact momentum_lab wall_approach
        transfer_vectors cadence landing_stats decision_sweep hop_clock roof_channel corner_contact corner_guard
        roof_challenge roof_pairs landing_panel support_window launch_panel route_confirmation stream_panel air_delivery
        kick_limits floor_offsets spawn_offset field_batch field_codec field_replay wall_chain wall_exit
        alley_pass alley_link alley_bias thin_barrier""",
    "courses": """long_course parkour parkour_bc parkour_boundaries ravine district route_graph district_delay
        route_course speed_bonus breakwater""",
    "observations": """motion motion_slide_jump motion_v2_draft motion_v2_extract
        motion_v2_slide_jump_chain record_motion live_input_adapter movement_probe
        observations observation_quality feedback_timing cadence_probe cadence_preflight cadence_trial observation_rate
        observation_freshness client_probe_draft client_probe_revision client_probe_state_revision client_probe_log_extract client_probe_trial
        probe_contract probe_diagnostics client_probe_triage
        probe_batch probe_batch_matrix probe_batch_cli probe_batch_integration""",
    "maintenance": "mailbox maintenance collaboration pp_auto_angel_city",
    "tooling": """clock_diagnostics clock_hypotheses clock_incremental clock_integration
        clock_log_adapter endpoint_review northstar_lock observation_scaffold
        speed_retention speed_trend speed_trend_by_speed train_speed""",
    "training": """arena_delivery live_gate_runner11 observation19 origin21 stim_clock
        training_arena training_bc_runner training_demo_handoff training_policy_eval
        training_ppo_core training_transfer_tactical""",
}

STDLIB_GROUPS = ("motion", "courses", "observations", "maintenance", "tooling")


def groups_for(name):
    if name == "core":
        return list(STDLIB_GROUPS)
    if name == "all":
        return list(GROUPS)
    return [name]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", nargs="?", default="core", choices=["core", "all", *GROUPS])
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    groups = groups_for(args.group)
    names = ["tests.test_" + name for g in groups for name in GROUPS[g].split()]
    suite = unittest.defaultTestLoader.loadTestsFromNames(names)
    print(f"{args.group}: {len(names)} modules, Python {sys.version.split()[0]}", flush=True)
    result = unittest.TextTestRunner(verbosity=2 if args.verbose else 1, buffer=True).run(suite)
    return int(not result.wasSuccessful() or result.testsRun == len(result.skipped))


if __name__ == "__main__":
    raise SystemExit(main())
