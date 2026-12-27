"""Package the private, offline structure test kit from an explicit source allowlist."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT=Path(__file__).resolve().parents[1]
MODULES="""check_observations pilot_sim route_course urban_arena parkour urban_probe
roof_drill roof_curriculum roof_stress route_graph district breakwater
action_tape wall_contact momentum_lab physics_confidence motion_gate motion_bench
breakwater_plan wall_approach contact_sampling cadence landing_stats decision_sweep hop_clock
roof_channel district_delay corner_contact corner_guard roof_challenge roof_pairs landing_panel
support_window support_report support_audit launch_panel route_confirmation stream_panel air_delivery
kick_limits floor_offsets spawn_offset field_batch field_codec precision_panel field_replay wall_chain wall_exit
alley_pass alley_link alley_bias contact_area wall_margin profile_transfer transfer_lab skill_chain skill_timing""".split()
TESTS="""action_tape wall_contact momentum_lab wall_approach breakwater motion_bench
cadence landing_stats transfer_vectors decision_sweep hop_clock roof_channel corner_contact corner_guard
roof_challenge roof_pairs landing_panel support_window launch_panel route_confirmation stream_panel air_delivery
kick_limits floor_offsets spawn_offset field_batch field_codec field_replay wall_chain wall_exit
alley_pass alley_link alley_bias thin_barrier straight_accel kick_options wall_retention
contact_area wall_margin profile_transfer transfer_lab skill_chain skill_timing""".split()


def build(destination):
    files={f"tools/{n}.py" for n in MODULES}
    files.update(f"tests/test_{n}.py" for n in TESTS)
    files.update({"tools/breakwater.json","tools/roof_courses.json","docs/BREAKWATER.md"})
    files.add("tests/transfer_vectors.json")
    contents={}
    for name in sorted(files):
        path=ROOT/name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError("unexpected source")
        contents["README.md" if name.startswith("docs/") else name]=path.read_bytes().replace(b"\r\n",b"\n")
    contents["tools/__init__.py"]=contents["tests/__init__.py"]=b""
    with ZipFile(destination,"x") as bundle:
        for name,blob in sorted(contents.items()):
            bundle.writestr(ZipInfo(name),blob,compress_type=ZIP_DEFLATED)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    if args.output.suffix.lower()!=".zip":
        parser.error("specify an unused zip path")
    build(args.output)
