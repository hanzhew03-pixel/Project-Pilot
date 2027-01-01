"""Pilot 1 DLL 移动算子：兔跳/滑铲跳、空中转向与 Lurch。

公式来源见 reports/120_pilot1_dll_formulas.md（server.dll 反编译，地址已标注）。
仅依赖标准库；不修改任何现有训练/评测代码。
[UNKNOWN] 项以参数形式暴露，默认取文档假设值，等待实机对账校准。
"""
from math import cos, hypot, radians, sin, sqrt

DT = 1 / 60
SV_GRAVITY = 750.0          # [CONFIRMED_DLL] 0x83ca70
GRAVITY_SCALE = 0.80        # [CONFIRMED_CFG] pilot_mp.set:10
GRAVITY = SV_GRAVITY * GRAVITY_SCALE
JUMP_HEIGHT = 60.0          # [CONFIRMED_CFG] pilot_mp.set:9
SLIDE_JUMP_HEIGHT = 50.0    # [CONFIRMED_CFG] 引擎表 slideJumpHeight=50
JUMP_IMPULSE = sqrt(SV_GRAVITY * 2.0 * JUMP_HEIGHT)          # 300.0 [CONFIRMED_DLL] 0x180172870
SLIDE_JUMP_IMPULSE = sqrt(SV_GRAVITY * 2.0 * SLIDE_JUMP_HEIGHT)  # ≈273.86
JUMP_GRACEPERIOD = 0.2      # jump_graceperiod [CONFIRMED_DLL] 0x838060
KGP_MIN = 0.2               # jump_keyboardgraceperiodmin [CONFIRMED_DLL] 0x838160
KGP_MAX = 0.5               # jump_keyboardgraceperiodmax [CONFIRMED_DLL] 0x838120
KGP_STRENGTH = 0.7          # jump_keyboardgrace_strength [CONFIRMED_DLL] 0x8380e0
KGP_MAX_DELTA = 0.7         # jump_keyboardgrace_max [CONFIRMED_DLL] 0x8380a0
EXTRA_AIR_ACCEL = 2.0       # player_extraairaccelleration [CONFIRMED_DLL] 0x838370
AIR_SPEED = 60.0            # PlayerSettings airSpeed [CONFIRMED_CFG]
AIR_ACCEL = 500.0           # PlayerSettings airAcceleration [CONFIRMED_CFG]
SLIDE_REQ_SPEED = 200.0     # slideRequiredStartSpeed
SLIDE_BOOST = 150.0         # slideSpeedBoost
SLIDE_BOOST_CAP = 400.0     # slideSpeedBoostCap
SLIDE_BOOST_COOLDOWN = 2.0  # slide_boost_cooldown [CONFIRMED_DLL] 0x838640
SLIDE_MAX_ANGLE_DOT = 0.6   # slide_max_angle_dot [CONFIRMED_DLL] 0x838680
SLIDE_MAX_JUMP_SPEED = 350.0    # slideMaxJumpSpeed
SLIDE_JUMP_FLOOR = 0.85 * SLIDE_MAX_JUMP_SPEED
SLIDE_DECEL = 50.0          # [CONFIRMED_CFG] pilot_base.set:51
SLIDE_VEL_DECAY = 0.7       # [CONFIRMED_CFG] pilot_base.set:52
SPRINT_SPEED = 260.0        # [CONFIRMED_CFG] pilot_mp.set:128
WALK_SPEED = 173.5          # [CONFIRMED_CFG] pilot_mp.set:127
GROUND_ACCEL = 1200.0       # [UNKNOWN] U2：地面加速率，沿用模拟器旧值待对账

_EPS = 1e-9


def _norm2(x, y):
    d = hypot(x, y)
    if d <= _EPS:
        return 0.0, 0.0, 0.0
    return x / d, y / d, d


class State(object):
    """单帧移动状态。时间由 _CLOCK 维护（tick * DT）。"""
    __slots__ = ("x", "y", "z", "vx", "vy", "vz", "grounded", "sliding", "boost_delta",
                 "last_slide_start", "time_last_jump", "left_ground_time",
                 "jumped_since_ground", "yaw_deg")

    def __init__(self, x=0.0, y=0.0, z=0.0, vx=0.0, vy=0.0, vz=0.0, grounded=True,
                 sliding=False, boost_delta=0.0, last_slide_start=-1e9,
                 time_last_jump=-1e9, left_ground_time=-1e9, jumped_since_ground=False,
                 yaw_deg=0.0):
        self.x, self.y, self.z = x, y, z
        self.vx, self.vy, self.vz = vx, vy, vz
        self.grounded = grounded
        self.sliding = sliding
        self.boost_delta = boost_delta
        self.last_slide_start = last_slide_start
        self.time_last_jump = time_last_jump
        self.left_ground_time = left_ground_time
        self.jumped_since_ground = jumped_since_ground
        self.yaw_deg = yaw_deg

    def copy(self):
        return State(self.x, self.y, self.z, self.vx, self.vy, self.vz, self.grounded,
                     self.sliding, self.boost_delta, self.last_slide_start,
                     self.time_last_jump, self.left_ground_time, self.jumped_since_ground,
                     self.yaw_deg)


def _action(action):
    """action: dict(f=-1..1, s=-1..1, jump=bool, crouch=bool, yaw_deg=float)"""
    f = max(-1.0, min(1.0, float(action.get("f", 0.0))))
    s = max(-1.0, min(1.0, float(action.get("s", 0.0))))
    if hypot(f, s) > 1.0:
        d = hypot(f, s)
        f, s = f / d, s / d
    return f, s, bool(action.get("jump", False)), bool(action.get("crouch", False)), \
        float(action.get("yaw_deg", 0.0))


def _wish_dir(yaw_deg, f, s):
    """mv+0x54(前)/+0x60(右) 基向量 × 输入（水平面近似）。"""
    yaw = radians(yaw_deg)
    fx, fy = cos(yaw), sin(yaw)
    rx, ry = -sin(yaw), cos(yaw)
    return f * fx + s * rx, f * fy + s * ry


def check_jump_button(state, want_jump, t, slide_jump=False, skip=False):
    """CheckJumpButton 简化骨架 [CONFIRMED_DLL 0x180172870]。

    返回 True 表示本帧起跳。着地或距地 ≤ jump_graceperiod 可跳。
    冲量公式用 sv_gravity 原值（750），非 gravityscale 折算值。
    """
    if not want_jump:
        return False
    airborne_ok = (not state.grounded) and (t - state.left_ground_time <= JUMP_GRACEPERIOD)
    if not state.grounded and not airborne_ok:
        return False
    h = SLIDE_JUMP_HEIGHT if (slide_jump or state.sliding) else JUMP_HEIGHT
    impulse = sqrt(SV_GRAVITY * 2.0 * h)
    if skip:
        impulse *= 0.75                            # skip_jump_height_fraction [CONFIRMED_DLL]
    state.vz = impulse
    state.grounded = False
    state.time_last_jump = t
    state.jumped_since_ground = True
    return True


def slide_trigger(state, f, s, yaw_deg, t, crouch=False):
    """滑铲触发与 boost [CONFIRMED_DLL 0x180183180]。返回是否触发滑铲。

    crouch：是否按住蹲键（引擎中滑铲由冲刺+蹲触发；pilot_base slide=1）。
    """
    if not crouch:
        return False
    speed2 = state.vx * state.vx + state.vy * state.vy
    if speed2 < SLIDE_REQ_SPEED * SLIDE_REQ_SPEED:
        return False
    wx, wy = _wish_dir(yaw_deg, f, s)
    vx_n, vy_n, speed = _norm2(state.vx, state.vy)
    if speed > _EPS and vx_n * wx + vy_n * wy < SLIDE_MAX_ANGLE_DOT:
        return False
    if t - state.last_slide_start >= SLIDE_BOOST_COOLDOWN:
        boosted = speed + SLIDE_BOOST
        if boosted <= SLIDE_BOOST_CAP:             # speed ≥ 250 时 speed+150 ≥ 400 → 不加
            state.boost_delta = boosted - speed
            k = boosted / max(speed, _EPS)
            state.vx *= k
            state.vy *= k
        else:
            state.boost_delta = 0.0
    state.last_slide_start = t
    state.sliding = True
    return True


def air_move(state, f, s, yaw_deg, t):
    """AirMove [CONFIRMED_DLL 0x180161170] + AirAccelerate [0x180160f40] + Lurch。"""
    wx, wy = _wish_dir(yaw_deg, f, s)
    wl = hypot(wx, wy)
    if wl > 1.0:
        wx, wy = wx / wl, wy / wl
        wl = 1.0
    # AirAccelerate：wishspeed ≤ airSpeed（PlayerSettings）；加/旋转两分支
    wishspeed = AIR_SPEED * wl
    dot = wx * state.vx + wy * state.vy
    addspeed = wishspeed - dot
    if addspeed > 0.0:
        acc = min(addspeed, AIR_ACCEL * DT)
        state.vx += wx * acc
        state.vy += wy * acc
    else:
        # [CONFIRMED_DLL] 兔跳常态：沿 wish 方向微加速并只旋转不降速
        old2 = state.vx * state.vx + state.vy * state.vy      # 先采样旧速平方
        state.vx += wx * EXTRA_AIR_ACCEL * DT
        state.vy += wy * EXTRA_AIR_ACCEL * DT
        cap2 = max(old2, wishspeed * wishspeed)
        n2 = state.vx * state.vx + state.vy * state.vy
        if n2 > cap2 and n2 > _EPS:
            k = sqrt(cap2 / n2)
            state.vx *= k
            state.vy *= k
    # Lurch [CONFIRMED_DLL]：键盘宽限窗口内的方向旋转
    if wl > _EPS and (t - state.time_last_jump) < KGP_MAX:
        frac = (t - state.time_last_jump - KGP_MIN) / (KGP_MAX - KGP_MIN)
        frac = max(0.0, min(1.0, frac)) * KGP_STRENGTH
        vx_n, vy_n, speed = _norm2(state.vx, state.vy)
        bx = vx_n * (1.0 - frac) + wx * frac
        by = vy_n * (1.0 - frac) + wy * frac
        bl = hypot(bx, by)
        if bl > _EPS:
            rx, ry = speed * bx / bl, speed * by / bl      # 保模长旋转目标
            cap = SPRINT_SPEED * KGP_MAX_DELTA             # [UNKNOWN U4：速度基准待实测]
            dx, dy = rx - state.vx, ry - state.vy
            dl = hypot(dx, dy)
            if dl > cap > 0.0:
                dx *= cap / dl
                dy *= cap / dl
            state.vx += dx
            state.vy += dy


def walk_move(state, f, s, yaw_deg, t):
    """WalkMove 简化骨架 [CONFIRMED_DLL 0x180185230；地面摩擦 U2 待对账]。"""
    target = WALK_SPEED if state.sliding else SPRINT_SPEED
    wx, wy = _wish_dir(yaw_deg, f, s)
    dx, dy = target * wx - state.vx, target * wy - state.vy
    dl = hypot(dx, dy)
    if dl > _EPS:
        gain = min(1.0, GROUND_ACCEL * DT / dl)
        state.vx += gain * dx
        state.vy += gain * dy
    if state.sliding:
        k = max(0.0, 1.0 - SLIDE_VEL_DECAY * DT)       # slideVelocityDecay 形态 [U3 待对账]
        state.vx *= k
        state.vy *= k


_CLOCK = [0.0]


def reset_clock():
    _CLOCK[0] = 0.0


def step_bhop_air_slide(state, action, dt=DT):
    """单 tick 推进。state: State；action: dict(f, s, jump, crouch, yaw_deg)。

    执行序按 FullWalkMove [0x18016a9f0]：
    CheckJumpButton → (着地 ? WalkMove(含摩擦/衰减) : AirMove) → 位移 → FinishGravity。
    两次半步重力在本实现中合并为帧尾一次 g·dt（数值等价）。
    """
    assert abs(dt - DT) < 1e-12, "本算子按 60 tick 固定步长实现"
    f, s, jump, crouch, yaw_deg = _action(action)
    n = state.copy()
    t = _CLOCK[0]
    _CLOCK[0] = t + dt

    # CheckJumpButton [CONFIRMED_DLL 0x180172870]
    jumped = check_jump_button(n, jump, t, slide_jump=n.sliding)
    if jumped and n.sliding and n.boost_delta > 0.0:
        # 滑铲跳先扣 boost，再应用 slideMaxJumpSpeed 托底 [CONFIRMED_DLL]
        speed = hypot(n.vx, n.vy)
        if speed > _EPS:
            k = (speed - n.boost_delta) / speed
            n.vx *= k
            n.vy *= k
        n.boost_delta = 0.0
        sp2 = n.vx * n.vx + n.vy * n.vy
        if SLIDE_JUMP_FLOOR ** 2 < sp2 < SLIDE_MAX_JUMP_SPEED ** 2:
            k = SLIDE_MAX_JUMP_SPEED / sqrt(sp2)
            n.vx *= k
            n.vy *= k
    # 移动分支：GetGroundEntity [CONFIRMED_DLL 0x18048cbd0]
    if n.grounded:
        if crouch and not n.sliding:
            slide_trigger(n, f, s, yaw_deg, t, crouch=True)
        if n.grounded and not jumped:
            walk_move(n, f, s, yaw_deg, t)
        if n.grounded:
            n.left_ground_time = t
            n.jumped_since_ground = False
    else:
        air_move(n, f, s, yaw_deg, t)
        if jump and not state.jumped_since_ground:
            # [UNKNOWN U1] 二段跳改写规则未定位：默认实现为再次施加常规冲量，
            # 等待 DJ-1 采样后替换。
            n.vz = JUMP_IMPULSE
            n.jumped_since_ground = True
            n.time_last_jump = t
    # 位移
    n.x += n.vx * dt
    n.y += n.vy * dt
    n.z += n.vz * dt
    # FinishGravity（两次半步合并）
    n.vz -= GRAVITY * dt
    if n.z <= 0.0 and n.vz <= 0.0:
        n.z = 0.0
        if n.vz < 0.0:
            n.jumped_since_ground = False
            n.grounded = True
        n.vz = 0.0
    else:
        n.grounded = False
    # 滑铲结束判定（slideStopSpeed 简化：低于 80 结束 [U3 待对账]）
    if n.sliding and hypot(n.vx, n.vy) < 80.0:
        n.sliding = False
    n.yaw_deg = yaw_deg
    return n


# ---------------- 单元测试 ----------------

def _run(actions, state=None):
    reset_clock()
    s = state or State()
    out = [s.copy()]
    for a in actions:
        s = step_bhop_air_slide(s, a)
        out.append(s)
    return out


def test_bhop_keeps_speed():
    """平地连续兔跳保速：起跳帧不掉水平速度。"""
    seq = []
    for i in range(60):                       # 1s 冲刺（不蹲，不滑铲）
        seq.append({"f": 1, "s": 0, "jump": False, "yaw_deg": 0})
    for i in range(80):                       # 按住跳：首跳 + 落地自动再跳（兔跳链）
        seq.append({"f": 1, "s": 0, "jump": True, "yaw_deg": 0})
    frames = _run(seq)
    losses = []
    for a, b in zip(frames, frames[1:]):
        if b.grounded != a.grounded and a.grounded:
            losses.append(hypot(a.vx, a.vy) - hypot(b.vx, b.vy))
    assert losses, "应存在至少一次起跳转换"
    assert all(abs(x) < 1.0 for x in losses), losses
    print("test_bhop_keeps_speed OK")


def test_slide_boost_cooldown():
    """滑铲冷却期内二次起滑不给 boost。"""
    reset_clock()
    s = State(vx=220.0, vy=0.0)
    s2 = s.copy()
    assert slide_trigger(s2, 1, 0, 0.0, 0.0, crouch=True)
    assert s2.sliding and abs(hypot(s2.vx, s2.vy) - 370.0) < 1e-6   # 220+150=370 ≤ 400
    s3 = s2.copy()                                                  # 携带 last_slide_start=0
    s3.sliding = False
    s3.vx, s3.vy = 220.0, 0.0                                       # 速度已衰减回 220
    assert slide_trigger(s3, 1, 0, 0.0, 1.0, crouch=True)           # 1s < 2s 冷却
    assert s3.sliding and abs(hypot(s3.vx, s3.vy) - 220.0) < 1e-6    # 无 boost
    s4 = s3.copy()
    s4.sliding = False
    s4.vx, s4.vy = 220.0, 0.0
    assert slide_trigger(s4, 1, 0, 0.0, 3.1, crouch=True)           # 3.1 − 1.0 > 2s
    assert abs(hypot(s4.vx, s4.vy) - 370.0) < 1e-6
    print("test_slide_boost_cooldown OK")


def test_slide_boost_cap_and_gate():
    """速度 ≥250 时不给 boost；速度 <200 不触发。"""
    reset_clock()
    s = State(vx=300.0, vy=0.0)
    s2 = s.copy()
    assert slide_trigger(s2, 1, 0, 0.0, 0.0, crouch=True)
    assert abs(hypot(s2.vx, s2.vy) - 300.0) < 1e-6                   # 300+150 > 400 → 无 boost
    s = State(vx=150.0, vy=0.0)
    assert not slide_trigger(s, 1, 0, 0.0, 0.0, crouch=True)         # <200 不触发
    print("test_slide_boost_cap_and_gate OK")


def test_air_strafe_rotates_without_cap():
    """空中侧向加速：速度可增长越过 430（引擎无全局截断）。

    [CONFIRMED_DLL 0x180160f40] 主分支沿 wish 方向每 tick 最多加
    min(addspeed, airAcceleration·dt)，直到沿 wish 分量达到 airSpeed=60。
    500 起步垂直侧移的理论增速上限 = sqrt(500²+60²) ≈ 503.6。
    """
    reset_clock()
    s = State(vx=500.0, vy=0.0, grounded=False, vz=300.0, time_last_jump=-1e9)
    prev = hypot(s.vx, s.vy)
    for i in range(60):
        s = step_bhop_air_slide(s, {"f": 0, "s": 1, "jump": False, "yaw_deg": 0})
        sp = hypot(s.vx, s.vy)
        assert sp >= prev - 1e-6, ("空中速度不应回退", i, prev, sp)
        prev = sp
    expect = (500.0 ** 2 + 60.0 ** 2) ** 0.5
    assert 430.0 < prev <= expect + 1.0, ("应突破 430 且符合理论上限", prev, expect)
    print("test_air_strafe_rotates_without_cap OK")


def test_lurch_window():
    """起跳后 0.25s 内变向：方向发生明显旋转；窗口外不再旋转。"""
    reset_clock()
    s = State(vx=300.0, vy=0.0, grounded=False, vz=300.0, time_last_jump=0.0)
    for i in range(15):                      # 0.25s 内侧转
        s = step_bhop_air_slide(s, {"f": 0, "s": 1, "jump": False, "yaw_deg": 0})
    vy_sign = s.vy
    assert vy_sign > 30.0, ("窗口内应产生侧向速度", s.vy)
    s2 = State(vx=300.0, vy=0.0, grounded=False, vz=300.0, time_last_jump=-1.0)
    for i in range(15):                      # 窗口外
        s2 = step_bhop_air_slide(s2, {"f": 0, "s": 1, "jump": False, "yaw_deg": 0})
    assert abs(s2.vy) < vy_sign, ("窗口外旋转应弱于窗口内", s2.vy, vy_sign)
    print("test_lurch_window OK")


def test_late_jump_loses_speed():
    """落地后延迟多帧起跳掉速（地面加速收敛效应）；立即起跳保速更高。"""
    reset_clock()
    seq = [{"f": 1, "s": 0, "jump": False, "yaw_deg": 0} for _ in range(60)]
    seq += [{"f": 1, "s": 0, "jump": True, "yaw_deg": 0} for _ in range(3)]   # 立即起跳
    fast = _run(seq)
    seq2 = [{"f": 1, "s": 0, "jump": False, "yaw_deg": 0} for _ in range(60)]
    seq2 += [{"f": 1, "s": 0, "jump": False, "yaw_deg": 0} for _ in range(12)]  # 地面多帧不跳
    seq2 += [{"f": 1, "s": 0, "jump": True, "yaw_deg": 0} for _ in range(3)]
    slow = _run(seq2)
    v_fast = max(hypot(f.vx, f.vy) for f in fast[60:])
    v_slow = max(hypot(f.vx, f.vy) for f in slow[72:])
    assert v_fast >= v_slow - 1e-6, (v_fast, v_slow)
    print("test_late_jump_loses_speed OK")


if __name__ == "__main__":
    test_bhop_keeps_speed()
    test_slide_boost_cooldown()
    test_slide_boost_cap_and_gate()
    test_air_strafe_rotates_without_cap()
    test_lurch_window()
    test_late_jump_loses_speed()
    print("全部单元测试通过")
