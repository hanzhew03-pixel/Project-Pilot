"""Canonical 10-maneuver motion-90-v1 preflight protocol pack & cadence audit.

Provides:
1. Deterministic canonical rollouts for all 10 motion-90-v1 maneuvers on a
   self-contained test geometry (including long-window air_turn >= 0.50 s and
   oblique 25 deg first-contact vs sustained wall-push collision diagnostics).
2. Observation-cadence quantization audit at 60 Hz (stride=1), 20 Hz (stride=3,
   D-050 target), and 10 Hz (stride=6, Report 113 script clock) both with and
   without engine callback timestamps, identifying which maneuvers cannot pass
   the 90% threshold from frame-only polling alone.
3. Ready-to-freeze 46-session manifest + balanced maneuver-order schedule
   (strictly frozen=False, reviewed=False until Codex & owner sign off).
"""
import argparse
import json
import math
from pathlib import Path
import sys
import numpy as np

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parents[1]
for p in (str(_HERE), str(_REPO)):
    if p not in sys.path:
        sys.path.insert(0, p)

from geometry import Geometry, Grid  # noqa: E402
from motion import Arena  # noqa: E402
import gate_extract11 as gx  # noqa: E402
import v2_adapter11 as v2a  # noqa: E402
from tools import motion_gate  # noqa: E402

DEV_EXCLUDED_COHORTS = (
    "report_056",
    "report_075",
    "edges9",
    "span9",
    "ten9",
    "return9",
    "report_113_dev",
    "pr2_development_ab",
)

MANEUVER_ORDER = tuple(motion_gate.REQUIRED.keys())


def build_preflight_world():
    """Minimal floor + tall vertical wall at x=100 for deterministic 10-maneuver audits."""
    tris = [
        np.array([[-500, -500, 0], [500, -500, 0], [500, 1400, 0]], float),
        np.array([[-500, -500, 0], [500, 1400, 0], [-500, 1400, 0]], float),
        np.array([[100, -500, 0], [100, -500, 420], [100, 1400, 420]], float),
        np.array([[100, -500, 0], [100, 1400, 420], [100, 1400, 0]], float),
    ]
    arr = np.asarray(tris, float)
    arr.flags.writeable = False
    g = Geometry.__new__(Geometry)
    g.tri = arr
    g.grid = Grid(arr)
    g.source_ids = np.arange(len(arr), dtype=np.int32)
    g.layers = {"off": None}
    g.bounds = np.array([arr.min((0, 1)), arr.max((0, 1))], float)
    return g


def build_canonical_10_rollouts(arena=None):
    """Run all 10 motion-90-v1 maneuvers on Arena and return {skill: list[TraceSample]}."""
    a = Arena(build_preflight_world(), mode="off") if arena is None else arena
    traces = {}

    # 1. sprint: rest -> steady 260 HU/s over 0.40 s (24 ticks @ 60 Hz)
    traces["sprint"] = gx.record_arena_rollout(
        a, [dict(direction=(1, 0), sprint=True) for _ in range(24)],
        start_feet=(-300.0, 0.0, 0.0),
    )

    # 2. brake: full 260 -> 0 HU/s stop over 0.35 s (21 ticks)
    traces["brake"] = gx.record_arena_rollout(
        a, [dict(direction=(0, 0)) for _ in range(21)],
        start_feet=(-300.0, 0.0, 0.0), start_vel=(260.0, 0.0, 0.0),
    )

    # 3. freefall: drop from z=180 HU to ground
    traces["freefall"] = gx.record_arena_rollout(
        a, [dict(direction=(0, 0)) for _ in range(60)],
        start_feet=(-300.0, 0.0, 180.0), start_vel=(0.0, 0.0, 0.0),
    )

    # 4. jump: single standing jump through landing
    traces["jump"] = gx.record_arena_rollout(
        a, [dict(direction=(0, 0), jump=True)] + [dict(direction=(0, 0)) for _ in range(90)],
        start_feet=(-300.0, 0.0, 0.0),
    )

    # 5. double_jump: jump + mid-air double jump at 0.30 s through landing
    traces["double_jump"] = gx.record_arena_rollout(
        a,
        [dict(direction=(0, 0), jump=True)]
        + [dict(direction=(0, 0)) for _ in range(18)]
        + [dict(direction=(0, 0), jump=True)]
        + [dict(direction=(0, 0)) for _ in range(120)],
        start_feet=(-300.0, 0.0, 0.0),
    )

    # 6. air_turn: long-window (0.50 s = 30 ticks) continuous A (left strafe, right=-1) + 0->+90 deg left yaw sweep
    #    per Report 114 recommendation (jitter relative half-span <= 7.8% < 10%!)
    n_turn = 30
    air_steps = [dict(direction=(1, 0), sprint=True, jump=True, view_yaw=0.0)]
    for k in range(1, n_turn + 1):
        yaw = 90.0 * (k / n_turn)
        air_steps.append(dict(direction=(0, -1), view_yaw=yaw))
    tr_air_full = gx.record_arena_rollout(
        a, air_steps, start_feet=(-300.0, 0.0, 0.0), start_vel=(260.0, 0.0, 0.0),
    )
    # Airborne window starting after takeoff tick, shifted so t[0] = 0.0
    t_off = tr_air_full[2].t
    traces["air_turn"] = [
        gx.TraceSample(
            t=s.t - t_off, pos=s.pos, vel=s.vel, grounded=s.grounded,
            crouched=s.crouched, sliding=s.sliding, wall_normal=s.wall_normal,
            events=s.events, ground_transition=s.ground_transition, impact=s.impact,
        )
        for s in tr_air_full[2:]
    ]

    # 7. slide: flat sprint entry into sustained slide + clean stand exit
    traces["slide"] = gx.record_arena_rollout(
        a,
        [dict(direction=(1, 0), sprint=True, crouch=True) for _ in range(30)]
        + [dict(direction=(1, 0), sprint=True, crouch=False) for _ in range(6)],
        start_feet=(-350.0, 0.0, 0.0), start_vel=(260.0, 0.0, 0.0),
    )

    # 8. wall_run: sustained 0.50 s run along x=100 wall moving +Y
    traces["wall_run"] = gx.record_arena_rollout(
        a,
        [dict(direction=(0, 1), sprint=True, wall_side=(1, 0, 0)) for _ in range(30)],
        start_feet=(82.0, 0.0, 60.0), start_vel=(0.0, 300.0, 20.0),
    )

    # 9. wall_kick: brief wallrun followed by kick jump through landing
    traces["wall_kick"] = gx.record_arena_rollout(
        a,
        [dict(direction=(0, 1), sprint=True, wall_side=(1, 0, 0)) for _ in range(6)]
        + [dict(direction=(0, 1), sprint=True, wall_side=(1, 0, 0), jump=True)]
        + [dict(direction=(0, 0)) for _ in range(85)],
        start_feet=(82.0, 0.0, 60.0), start_vel=(0.0, 300.0, 0.0),
    )

    # 10. collision: Report 113 25-degree oblique impact into x=100 wall (~473 ms contact)
    ang = math.radians(25.0)
    traces["collision"] = gx.record_arena_rollout(
        a,
        [dict(direction=(1, 0), sprint=True, view_yaw=25.0) for _ in range(36)],
        start_feet=(-28.0, 0.0, 0.0),
        start_vel=(260.0 * math.cos(ang), 260.0 * math.sin(ang), 0.0),
    )
    return traces


def downsample_trace(samples, stride, *, preserve_callbacks=False):
    """Downsample a 60 Hz trace to 60/stride Hz, simulating real-game polling cadence.

    When preserve_callbacks=False, sub-step ground_transition and impact exact
    timestamps are stripped and only events landing in the collapsed interval are
    aggregated onto the next polled sample (matching docs/MOTION_V2.md frame polling).
    """
    if type(stride) is not int or stride < 1:
        raise ValueError("stride must be a positive int")
    if stride == 1 and preserve_callbacks:
        return list(samples)

    out = [
        gx.TraceSample(
            t=samples[0].t,
            pos=samples[0].pos,
            vel=samples[0].vel,
            grounded=samples[0].grounded,
            crouched=samples[0].crouched,
            sliding=samples[0].sliding,
            wall_normal=samples[0].wall_normal,
            events=samples[0].events,
            ground_transition=samples[0].ground_transition if preserve_callbacks else None,
            impact=samples[0].impact if preserve_callbacks else None,
        )
    ]
    n = len(samples)
    i = stride
    while i < n:
        win = samples[i - stride + 1:i + 1]
        s = samples[i]
        evs = []
        gt = None
        imp = None
        t_prev = out[-1].t
        for w in win:
            for e in w.events:
                if e not in evs:
                    evs.append(e)
            if preserve_callbacks:
                if gt is None and w.ground_transition is not None:
                    # Express sub-step transition relative to previous polled sample t_prev
                    idx_w = samples.index(w)
                    abs_t = samples[idx_w - 1].t + float(w.ground_transition[1])
                    gt = (w.ground_transition[0], abs_t - t_prev)
                if imp is None and w.impact is not None:
                    idx_w = samples.index(w)
                    abs_t = samples[idx_w - 1].t + float(w.impact["time"])
                    imp = dict(w.impact)
                    imp["time"] = abs_t - t_prev
        out.append(
            gx.TraceSample(
                t=s.t,
                pos=s.pos,
                vel=s.vel,
                grounded=s.grounded,
                crouched=s.crouched,
                sliding=s.sliding,
                wall_normal=s.wall_normal,
                events=tuple(evs),
                ground_transition=gt,
                impact=imp,
            )
        )
        i += stride
    return out


def audit_sampling_cadence(reference_traces, *, stride, preserve_callbacks=False):
    """Compare 60/stride Hz downsampled extraction against exact 60 Hz reference."""
    hz = round(60.0 / stride, 2)
    results = {}
    passing = 0
    for skill in MANEUVER_ORDER:
        ds = downsample_trace(reference_traces[skill], stride, preserve_callbacks=preserve_callbacks)
        # Rule 2 of docs/MOTION_GATE.md: real and sim share the exact observation window [t0, t_end].
        if skill in ("air_turn", "wall_run"):
            ref_slice = [s for s in reference_traces[skill] if s.t <= ds[-1].t + 1e-9]
        else:
            ref_slice = reference_traces[skill]
        ref_ext = gx.EXTRACTORS[skill](ref_slice)
        try:
            ds_ext = gx.EXTRACTORS[skill](ds)
            comp = gx.pair_with_direction_check(ref_ext, ds_ext)
            passed = bool(comp["event_match"] and comp["direction_ok"] and comp["score"] >= 0.90)
            if passed:
                passing += 1
            results[skill] = {
                "passed_90": passed,
                "score": round(comp["score"], 4),
                "direction_ok": comp["direction_ok"],
                "event_match": comp["event_match"],
                "ref": {k: round(v, 4) for k, v in ref_ext.record.items() if k != "events"},
                "polled": {k: round(v, 4) for k, v in ds_ext.record.items() if k != "events"},
                "error": None,
            }
        except ValueError as exc:
            results[skill] = {
                "passed_90": False,
                "score": 0.0,
                "direction_ok": False,
                "event_match": False,
                "ref": {k: round(v, 4) for k, v in ref_ext.record.items() if k != "events"},
                "polled": None,
                "error": str(exc),
            }
    return {
        "hz": hz,
        "stride": stride,
        "preserve_callbacks": bool(preserve_callbacks),
        "passing_maneuvers": passing,
        "total_maneuvers": len(MANEUVER_ORDER),
        "maneuvers": results,
    }


def audit_oblique_collision_separation(arena=None):
    """Quantify Report 113 25-degree first-contact vs sustained wall-push tangent speed."""
    a = Arena(build_preflight_world(), mode="off") if arena is None else arena
    ang = math.radians(25.0)
    a.reset([-28.0, 0.0, 0.0])
    a.vel[:] = [260.0 * math.cos(ang), 260.0 * math.sin(ang), 0.0]
    first_contact_tangent = None
    post_contact_tangents = []
    for _ in range(36):
        a.step((1, 0), sprint=True, view_yaw=25.0)
        if a.last_impact is not None and first_contact_tangent is None:
            first_contact_tangent = float(np.linalg.norm(a.last_impact["tangent"][:2]))
            post_contact_tangents.append(float(abs(a.vel[1])))
        elif first_contact_tangent is not None:
            post_contact_tangents.append(float(abs(a.vel[1])))
    if first_contact_tangent is None or not post_contact_tangents:
        raise RuntimeError("expected oblique wall impact")
    sustained = float(post_contact_tangents[-1])
    rel_diff = abs(sustained - first_contact_tangent) / first_contact_tangent
    return {
        "first_contact_tangent_hu_s": round(first_contact_tangent, 4),
        "sustained_push_tangent_hu_s": round(sustained, 4),
        "relative_gap": round(rel_diff, 4),
    }


def generate_46_session_template(revision, *, seed=20261229, extra_excluded=()):
    """Generate an unfrozen, unreviewed 46-session motion-90-v1 manifest + order schedule.

    Always emits frozen=False, reviewed=False so human + Codex sign-off is required
    before tools/motion_gate.py will ever accept real data against this manifest.
    """
    excluded = list(dict.fromkeys([*DEV_EXCLUDED_COHORTS, *extra_excluded]))
    sessions = [f"s{i:02d}" for i in range(motion_gate.TRIALS)]
    manifest = {
        "protocol": motion_gate.VERSION,
        "revision": str(revision),
        "sessions": sessions,
        "excluded": excluded,
        "frozen": False,
        "reviewed": False,
    }
    rng = np.random.default_rng(seed)
    schedule = []
    for idx, sid in enumerate(sessions):
        if idx % 3 == 0:
            order = list(MANEUVER_ORDER)
            mode = "forward"
        elif idx % 3 == 1:
            order = list(reversed(MANEUVER_ORDER))
            mode = "reverse"
        else:
            order = list(MANEUVER_ORDER)
            rng.shuffle(order)
            mode = "shuffled"
        schedule.append({"session": sid, "order_mode": mode, "maneuvers": order})
    return {"manifest": manifest, "schedule": schedule}


def audit_v2_schema_coverage(reference_traces=None, *, collision_contact_plane=None):
    """Audit which motion-90-v1 maneuvers survive strict MOTION_V2.md -> v2_adapter11 -> gate_extract11.

    Serializes canonical rollouts using ONLY official tools/check_motion.py channels
    (never inventing undocumented event names) so protocol gaps surface before capture.
    Also verifies that supplying an explicit surveyed wall contact_plane closes the
    collision gap to 10/10 at both 60 Hz and 20 Hz while separating first-contact vs
    sustained wall-push tangent speeds (Report 113).
    """
    traces = build_canonical_10_rollouts() if reference_traces is None else reference_traces
    channels = ["jump", "double_jump", "land", "wall_start", "wall_end", "jump_press", "slide_start", "slide_end"]
    ev_to_v2 = {
        "jump": ("jump",),
        "double": ("double_jump",),
        "ground": ("land",),
        "wall": ("wall_start",),
        "slide": ("slide_start",),
        "kick": ("wall_end", "jump"),
    }

    def _serialize(samples, skill_name):
        lines = []
        ev_id = 0
        for seq, s in enumerate(samples):
            evs = []
            if seq > 0:
                for e in s.events:
                    for kind in ev_to_v2.get(e, ()):
                        evs.append({"id": ev_id, "kind": kind, "time_s": round(s.t, 6)})
                        ev_id += 1
            row = {
                "version": 2,
                "run_id": f"preflight_{skill_name}",
                "session": "preflight_s00",
                "source": "server",
                "map": "mp_angel_city",
                "seq": seq,
                "time_s": round(s.t, 6),
                "position": list(s.pos),
                "velocity": list(s.vel),
                "grounded": s.grounded,
                "wall_running": s.wall_normal is not None,
                "forward": 1.0,
                "right": 0.0,
                "yaw_deg": 0.0,
                "pitch_deg": 0.0,
                "jump_down": False,
                "crouch_down": s.crouched,
                "crouched": s.crouched,
                "sliding": s.sliding,
                "channels": channels,
                "events": evs,
            }
            lines.append(json.dumps(row))
        return lines

    coverage = {}
    ready_count = 0
    for skill in MANEUVER_ORDER:
        samples = traces[skill]
        ref_ext = gx.EXTRACTORS[skill](samples)
        lines = _serialize(samples, skill)
        wn_hint = (-1.0, 0.0, 0.0) if skill in ("wall_run", "wall_kick") else None
        try:
            adapted, _ = v2a.v2_lines_to_trace(lines, wall_normal_hint=wn_hint, require_button_channels=True)
            ad_ext = gx.EXTRACTORS[skill](adapted)
            comp = gx.pair_with_direction_check(ref_ext, ad_ext)
            ok = bool(comp["event_match"] and comp["direction_ok"] and comp["score"] >= 0.90)
            if ok:
                ready_count += 1
            coverage[skill] = {
                "v2_ready": ok,
                "score": round(comp["score"], 4),
                "gap": None if ok else "score_or_event_below_90",
            }
        except ValueError as exc:
            coverage[skill] = {
                "v2_ready": False,
                "score": 0.0,
                "gap": str(exc),
            }

    # Verify surveyed contact_plane closes collision gap at both 60 Hz and 20 Hz.
    plane = (
        {"normal": (-1.0, 0.0, 0.0), "offset": -100.0, "half_width": 16.0}
        if collision_contact_plane is None
        else collision_contact_plane
    )
    col_ref = gx.EXTRACTORS["collision"](traces["collision"])
    col_surveyed = {}
    for label, stride in (("60hz", 1), ("20hz", 3)):
        ds_col = downsample_trace(traces["collision"], stride, preserve_callbacks=False)
        col_lines = _serialize(ds_col, f"collision_{label}")
        ad_col, col_meta = v2a.v2_lines_to_trace(
            col_lines, require_button_channels=True, contact_plane=plane
        )
        col_ext = gx.EXTRACTORS["collision"](ad_col)
        col_comp = gx.pair_with_direction_check(col_ref, col_ext)
        col_surveyed[label] = {
            "passed_90": bool(col_comp["event_match"] and col_comp["direction_ok"] and col_comp["score"] >= 0.90),
            "score": round(col_comp["score"], 6),
            "diagnostic": col_meta["collision_diagnostic"],
        }
    col_closed = col_surveyed["60hz"]["passed_90"] and col_surveyed["20hz"]["passed_90"]

    return {
        "ready_maneuvers": ready_count,
        "ready_with_surveyed_contact_plane": ready_count + (1 if col_closed and not coverage["collision"]["v2_ready"] else 0),
        "total_maneuvers": len(MANEUVER_ORDER),
        "schema_gaps": [k for k, v in coverage.items() if not v["v2_ready"]],
        "collision_with_surveyed_plane": col_surveyed,
        "maneuvers": coverage,
    }


def run_synthetic_gate_rehearsal(revision="rehearsal_v1", *, passing_sessions=45):
    """In-memory synthetic 46-session motion-90-v1 contract rehearsal (NEVER real evidence).

    Proves build_session_row() -> tools.motion_gate.evaluate() end-to-end schema parity
    for both failing (<45/46) and passing (>=45/46) counts.
    """
    if type(passing_sessions) is not int or not (0 <= passing_sessions <= motion_gate.TRIALS):
        raise ValueError("passing_sessions must be an int in [0, 46]")
    traces = build_canonical_10_rollouts()
    tpl = generate_46_session_template(revision)
    manifest = dict(tpl["manifest"], frozen=True, reviewed=True)
    # Build one failing sim trace (half sprint speed) for non-passing sessions.
    bad_traces = dict(traces)
    bad_traces["sprint"] = [
        gx.TraceSample(
            t=s.t,
            pos=(s.pos[0] * 0.5, s.pos[1], s.pos[2]),
            vel=(s.vel[0] * 0.5, s.vel[1], s.vel[2]),
            grounded=s.grounded,
            crouched=s.crouched,
            sliding=s.sliding,
            wall_normal=s.wall_normal,
            events=s.events,
            ground_transition=s.ground_transition,
            impact=s.impact,
        )
        for s in traces["sprint"]
    ]
    rows = []
    for idx, sid in enumerate(manifest["sessions"]):
        sim_use = traces if idx < passing_sessions else bad_traces
        row, audit = gx.build_session_row(
            sid,
            f"synthetic_rehearsal_src_{idx:02d}",
            revision,
            traces,
            sim_use,
            origin="heldout_real",
            independent=True,
        )
        if not audit["all_directions_ok"]:
            raise RuntimeError(f"unexpected direction mismatch in synthetic rehearsal: {audit}")
        rows.append(row)
    result = motion_gate.evaluate(manifest, rows)
    return {
        "synthetic_rehearsal_only": True,
        "manifest": manifest,
        "rows": rows,
        "gate_result": result,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="pending-freeze")
    args = parser.parse_args(argv)
    traces = build_canonical_10_rollouts()
    report = {
        "protocol": motion_gate.VERSION,
        "cadence_audits": [
            audit_sampling_cadence(traces, stride=1, preserve_callbacks=True),
            audit_sampling_cadence(traces, stride=3, preserve_callbacks=False),
            audit_sampling_cadence(traces, stride=3, preserve_callbacks=True),
            audit_sampling_cadence(traces, stride=6, preserve_callbacks=False),
            audit_sampling_cadence(traces, stride=6, preserve_callbacks=True),
        ],
        "v2_schema_coverage": audit_v2_schema_coverage(traces),
        "oblique_collision_25deg": audit_oblique_collision_separation(),
        "manifest_template_summary": {
            "sessions": motion_gate.TRIALS,
            "excluded_count": len(DEV_EXCLUDED_COHORTS),
            "frozen": False,
            "reviewed": False,
        },
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
