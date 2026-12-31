"""Pure-observation scripted baseline controller for offline sanity checks.

Reads ONLY the normalized observation vector (no world geometry cheating).
Used to verify course reachability and as a D-024 comparison baseline — never
counted as a learned policy score (D-026).
"""
import math
from .env import CORE_OBS_DIM
from .spaces import PilotAction


def scripted_pilot_policy(obs, *, max_yaw_delta=18.0, use_stim=False):
    """Feedback baseline steering toward active waypoint using obs only.

    Handles both 47-dim (base) and 49-dim (allow_tactical=True) observations cleanly
    without shifting sensor indices. Opt-in use_stim=True triggers Stim when ready
    on open high-speed legs (D-043).
    """
    grounded = obs[7] > 0.5
    wall_running = obs[10] > 0.5
    wall_side_sign = float(obs[11])
    double_avail = obs[13] > 0.5
    can_stand = obs[16] > 0.5

    cos_b = float(obs[21])
    sin_b = float(obs[22])
    dist_norm = float(obs[20])
    # Bearing angle in local frame: sin_b > 0 means target is to pilot's RIGHT -> negative yaw_delta!
    bearing_deg = math.degrees(math.atan2(-sin_b, cos_b))
    yaw_delta = max(-max_yaw_delta, min(max_yaw_delta, bearing_deg * 0.65))

    jump = False
    crouch = False
    sprint = True
    forward = 1.0
    right = 0.0
    wall_intent = "auto"
    tactical = False

    has_tactical_obs = len(obs) in (CORE_OBS_DIM + 2, CORE_OBS_DIM + 2 + 21)
    has_sensors = len(obs) in (CORE_OBS_DIM + 21, CORE_OBS_DIM + 2 + 21)

    if use_stim and has_tactical_obs:
        stim_active = float(obs[CORE_OBS_DIM])
        cooldown_frac = float(obs[CORE_OBS_DIM + 1])
        if stim_active < 0.5 and cooldown_frac <= 1e-6 and dist_norm > 0.30:
            tactical = True

    if has_sensors:
        # LocalGeometrySensor always occupies the trailing 21 dims (safe with or without 2 tactical dims).
        s = obs[-21:]
        # Angles: (-90, -60, -30, 0, +30, +60, +90), 2 floats each: (dist, runnable_wall)
        right_wall_dist, right_wall_run = float(s[0]), float(s[1])
        fwd_dist = float(s[6])
        left_wall_dist, left_wall_run = float(s[12]), float(s[13])
        low_fwd_dist = float(s[14])
        head_clear, fwd_head_clear, sensor_can_stand = float(s[15]), float(s[16]), float(s[17])
        ground_under, ground_near, ground_far = float(s[18]), float(s[19]), float(s[20])

        # Low ceiling ahead or currently under low ceiling -> crouch / slide!
        if not can_stand or not sensor_can_stand or head_clear < 0.45 or fwd_head_clear < 0.45:
            crouch = True
            sprint = False
        # Low obstacle/hurdle straight ahead (not a ceiling) -> jump over!
        elif grounded and (fwd_dist < 0.25 or low_fwd_dist < 0.30) and fwd_head_clear > 0.6:
            jump = True
        # Chasm / cliff detected ahead while grounded -> jump toward runnable wall or across!
        elif grounded and (ground_near > 0.60 or ground_far > 0.65):
            jump = True
            if left_wall_run > 0.5 and left_wall_dist < 0.6:
                wall_intent = "left"
            elif right_wall_run > 0.5 and right_wall_dist < 0.6:
                wall_intent = "right"
        # On a wall over a chasm: kick off cleanly before wall_limit or when aiming off the wall toward target!
        elif wall_running and ground_under > 0.50:
            wall_age_norm = float(obs[12])
            v_right_norm = float(obs[1])
            aiming_away_from_wall = (
                (wall_side_sign < 0.0 and (sin_b > 0.15 or v_right_norm < -0.22))
                or (wall_side_sign > 0.0 and (sin_b < -0.15 or v_right_norm > 0.22))
            )
            if wall_age_norm > 0.68 or (dist_norm < 0.78 and aiming_away_from_wall):
                jump = True
                yaw_delta = max(-max_yaw_delta, min(max_yaw_delta, bearing_deg * 0.85))
        # Airborne over true chasm (no floor within 160 HU probe -> ground_under >= 0.95): save double jump!
        elif not grounded and not wall_running and double_avail and float(obs[3]) < -0.60 and ground_under > 0.95:
            jump = True

        if use_stim and has_tactical_obs and stim_active > 0.5:
            # Approach a lower target without adding upward kick velocity.
            # Release wall intent once the forward probe sees landing support.
            if not grounded and float(obs[19]) < 0 and float(obs[2]) > 1.0:
                if wall_running:
                    jump = False
                if ground_far < 0.60:
                    wall_intent = "none"
            # Slide entry requires alignment with current horizontal velocity.
            if crouch and grounded and float(obs[2]) > 1.0:
                angle = -math.degrees(math.atan2(float(obs[1]), float(obs[0])))
                yaw_delta = max(-max_yaw_delta, min(max_yaw_delta, angle))

    return PilotAction(
        forward=forward,
        right=right,
        yaw_delta_deg=yaw_delta,
        jump=jump,
        crouch=crouch,
        sprint=sprint,
        wall_intent=wall_intent,
        tactical=tactical,
    )
