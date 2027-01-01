# 报告 120 · Pilot 1 DLL 公式文档（兔跳/滑铲跳、空中转向与 Lurch）

日期：2027-01-02
依据：本机 `D:\Steam\steamapps\common\Titanfall2\server.dll`（Ghidra 12.2 静态反编译，工程 `D:\opencode_tmp\proj\tf2`），
对照公开 source-sdk-2013（`tools/reference/sdk2013/`），严禁使用任何泄露源码。
原始反编译证据存于 `tools/reference/decompiled/`（14 个文件，函数与地址一一对应）。
PlayerSettings 证据：`tools/reference/game/playersettings/*.txt`（自 VPK 解压，CRC32 校验通过）。

---

## 交付物 A · 结构体偏移字典

### A.1 CMoveData（`CGameMovement* this + 0x10`，下称 `mv`）

| 偏移 | 含义 | 类型 | 验证依据 | 标签 |
|---|---|---|---|---|
| +0x00 | 按钮/标志区（`byte & 4` 被判定，语义未定） | byte | FUN_180172870+0x3C | [CONFIRMED_DLL]（位置）/ [UNKNOWN]（语义） |
| +0x1c | m_nOldButtons（起跳后 `|= 2`，bit1=IN_JUMP） | u32 | FUN_180172870 尾部 | [CONFIRMED_DLL] |
| +0x20 | m_nButtons：`&2`=IN_JUMP，`&8`=IN_FORWARD，`&0x10`=IN_BACK，`&0x400/0x800`=左右，`&0x618`=任意方向 | u32 | FUN_180180780+0x47、FUN_180161170+0x64 | [CONFIRMED_DLL] |
| +0x24 | m_flForwardMove | f32 | FUN_180185230+0x14（读入后参与 wishvel） | [CONFIRMED_DLL] |
| +0x28 | m_flSideMove | f32 | 同上 | [CONFIRMED_DLL] |
| +0x2c | m_flUpMove（推断） | f32 | FUN_180185230 | [UNKNOWN]（语义推断） |
| +0x54/+0x58/+0x5c | 视角前向量 | vec3 | FUN_180161170 wishvel 组合、FUN_180183180 点积 | [CONFIRMED_DLL] |
| +0x60/+0x64/+0x68 | 视角右向量 | vec3 | 同上 | [CONFIRMED_DLL] |
| +0x6c/+0x70/+0x74 | 视角上向量 | vec3 | 同上 | [CONFIRMED_DLL] |
| +0x84 |frametime 相关（除数参与，语义待定） | f32 | FUN_180185230 | [UNKNOWN] |
| +0x88 | m_flMaxSpeed | f32 | PlayerMove: `mv[0x88] = FUN_1805d24d0 * FUN_18016e9e0` | [CONFIRMED_DLL] |
| +0x8c/+0x90/+0x94 | 速度向量 | vec3 | 全部移动函数一致使用 | [CONFIRMED_DLL] |
| +0x98/+0x9c/+0xa0 | 帧末速度快照（PlayerMove 末尾拷贝；+0xa0 用于坠落判定） | vec3 | FUN_180179950 尾部 | [CONFIRMED_DLL] |
| +0xb8 | 起跳时累加 0.15（疑似 stamina/能量） | f32 | FUN_180172870 尾部 | [UNKNOWN]（语义） |
| +0xbc/+0xc0/+0xc4 | m_outWishVel（AirAccelerate/WalkMove 累加） | vec3 | FUN_180160f40、FUN_180185230 | [CONFIRMED_DLL] |
| +0xe4/+0xe8/+0xec | 位置（origin） | vec3 | FUN_180161170、FUN_18016dd00 | [CONFIRMED_DLL] |

### A.2 CPlayer（`this + 8`，下称 `player`；RTTI `.?AVCPlayer@@`，虚表 `0x9524f8`）

| 偏移 | 含义 | 类型 | 验证依据 | 标签 |
|---|---|---|---|---|
| +0x58 | 实体索引（short，网络快照用） | i16 | 多处 `JT_GetCurrentThread` 脏位标记 | [CONFIRMED_DLL] |
| +0x414 | 地面实体句柄（GetGroundEntity） | u32 | FUN_18048cbd0 全文 | [CONFIRMED_DLL] |
| +0x15a8 | 玩家碰撞掩码/组（传入 trace） | u32 | FUN_180164840 | [UNKNOWN]（语义） |
| +0x15cc | 移动状态（==3 时滑铲门槛逻辑不同） | i32 | FUN_180183180 | [UNKNOWN]（语义） |
| +0x15d8/0x15c8 | 待广播标志 | byte | FUN_180172870 | [UNKNOWN] |
| +0x1600 | 表面摩擦相关（参与 AirAccelerate 加速度） | f32 | FUN_180161170→FUN_180160f40 实参 | [UNKNOWN]（语义，推断 surfaceFriction） |
| +0x1618 | 空中慢速插值系数（m_airSlowMoFrac） | f32 | FUN_1805cbca0 | [CONFIRMED_DLL]（结合字符串 m_airSlowMoFrac） |
| +0x1dac / +0x1db0 | 两个速度基准（正常/备选，参与 maxspeed） | f32 ×2 | FUN_1805d24d0、FUN_1805d2b80 | [CONFIRMED_DLL]（位置）/ [UNKNOWN]（与 173.5/260 的对应需实测） |
| +0x1d80 | airSlowMoSpeed 生效值 | f32 | FUN_1805cbca0 | [CONFIRMED_DLL] |
| +0x1e90 | 速度缩放参与项 | f32 | FUN_1805d2510 | [UNKNOWN] |
| +0x1f08/0x1f0c/0x1f10 | 跳跃/离地计时；**+0x1f0c = m_flTimeLastJumped（Lurch 锚点）** | f32 | FUN_180172870 尾部写入、FUN_180161170 读取 | [CONFIRMED_DLL] |
| +0x1f20 | "本轮已起跳"标志 | byte | FUN_180172870、FUN_180172870 | [CONFIRMED_DLL]（位置） |
| +0x22a8 | 计时锚点（FUN_180186c70 的 dt 起点） | f32 | FUN_18016a9f0 | [UNKNOWN]（语义） |
| +0x22b0/0x22b4 | 计数与标志（参与 FUN_180186c70 ramp） | i32/byte | FUN_180186c70 | [UNKNOWN] |
| +0x2284/0x2288/0x228c | m_vecBaseVelocity | vec3 | FUN_180185230、FUN_180172870 | [CONFIRMED_DLL] |
| +0x22bc | 滑动衰减参与系数 | f32 | FUN_180185230 | [UNKNOWN] |
| +0x22e0/0x22e8 | 抓钩相关标志/时间 | byte/f32 | FUN_180173a00、FUN_180186d60 | [UNKNOWN] |
| +0x23e8/0x23c9 | 动画/状态标志（参与 lurch 附加缩放） | byte | FUN_180161170 | [UNKNOWN] |
| +0x23ec/0x23e9 | 墙面实体句柄与标志（墙跑检测） | u32/byte | FUN_18016fa80 | [CONFIRMED_DLL]（位置） |
| +0x23f0 | 正在滑铲 | byte | FUN_180183180 置 1、FUN_180185230 读取 | [CONFIRMED_DLL] |
| +0x23f1 | 本轮滑铲已加boost | byte | FUN_180183180、FUN_180172870 | [CONFIRMED_DLL] |
| +0x23f4 | 上次滑铲开始时间（boost 冷却基准） | f32 | FUN_180183180 | [CONFIRMED_DLL] |
| +0x23f8 | 当前滑铲 boost 增量 | f32 | FUN_180183180 写、FUN_180172870 读 | [CONFIRMED_DLL] |
| +0x258c/0x2590/0x2594 | 墙/地面法线（AirMove/跳转使用） | vec3 | FUN_180161170、FUN_180172870 | [CONFIRMED_DLL] |
| +0x259c | 冲刺（dodge）冷却锚点 | f32 | FUN_180172870 | [UNKNOWN]（语义） |
| +0x25bc | 起跳时清除的标志 | byte | FUN_180172870 | [UNKNOWN] |
| +0x1b98 | 职业 class 索引 → PlayerSettings 选择 | i32 | FUN_180556080/0x180556050 | [CONFIRMED_DLL] |

### A.3 PlayerSettings（`this + 0x18`，按 class 加载；结构 `pilot_mp.set` 全局键）

运行时字段偏移（引擎注册表 `server.dll` 数据表，rva 0xb812f0 起，156 条，已全量导出：
`tools/reference/decompiled/player_settings_table.txt`）：

| 键 | 引擎默认 | pilot_mp.set / pilot_base.set 覆盖 | 运行时偏移 |
|---|---|---|---|
| airSpeed | 60 | （未覆盖） | 表内 |
| airAcceleration | 500 | （未覆盖） | 表内 |
| slideRequiredStartSpeed | 200 | （未覆盖） | 表内 |
| slideSpeedBoost | 150 | （未覆盖） | 表内 |
| slideSpeedBoostCap | 400 | （未覆盖） | 表内 |
| slideMaxJumpSpeed | 350 | （未覆盖） | 表内 |
| slideDecel | 160 | pilot_base: **50** | 表内 |
| slideVelocityDecay | 0.85 | pilot_base: **0.7** | 表内 |
| wallrunMaxSpeedHorizontal | 450 | pilot_mp: **420** | 表内 |
| wallrunAccelerateHorizontal | 1500 | pilot_mp: 1500 | 表内 |
| wallrunAccelerateVertical | 450 | pilot_mp: **360** | 表内 |
| wallrunMaxSpeedVertical | 300 | pilot_mp: **225** | 表内 |
| wallrunJumpUpSpeed | 320 | pilot_mp: **230** | 表内 |
| wallrunJumpOutwardSpeed | 250 | pilot_mp: **205** | 表内 |
| wallrunJumpInputDirSpeed | 100 | pilot_mp: **80** | 表内 |
| wallrun_timeLimit | 8 | pilot_base 4.0 → pilot_mp **1.75** | 表内 |
| wallrunFriction | 4 | （未覆盖） | 表内 |
| airStrafeEnabled/… | 0/0/0/0 | （未覆盖，**默认关**） | 表内 |
| class 全局键（jumpheight=60、gravityscale=0.80、stepheight=18、wallrun=1、doubleJump=1、站立速 173.5、冲刺 260） | — | pilot_mp.set | 读取点见 B.4 |

注：`jumpheight`/`gravityscale`/`doubleJump` 等键不在 156 条数据表内（属 class 级设置，哈希读取）。
`gravityscale=0.80`（pilot_mp.set 第 10 行）与 `sv_gravity` 相乘，见 B.2。

---

## 交付物 B · 调用链与精确公式

### B.1 单帧执行序（FullWalkMove @ `0x18016a9f0`，PlayerMove `0x180179950` 按 movetype==2 分发）

```
PlayerMove (0x180179950)
 ├─ CheckParameters 等（0x180165c50 / 0x18017c210）
 ├─ mv->maxspeed = FUN_1805d24d0(player) * FUN_18016e9e0(player)        // mv+0x88
 ├─ 按 movetype 分发：case 2/7（行走）→ 见下
 │
FullWalkMove (0x18016a9f0)：
  1. FUN_180165f40(this)                        [作用待标注]
  2. g_grav = player->vtable[+0x478]()          // GetGravity()；==0 时按 1.0
  3. m1 = FUN_180186c70(this, curtime - player+0x22a8)   // 时间坡道因子 [UNKNOWN 语义]
  4. m2 = FUN_180170e60(this)                   // 墙面/状态因子 [UNKNOWN 语义]
  5. 内联半重力 A：
       gt = g_grav * sv_gravity.GetFloat() * 0.5 * interval_per_tick
            * FUN_1805cbca0(player)               // lerp(1, airSlowMoSpeed, airSlowMoFrac)
            * m1 * m2
       mv.vel.x += 0.0        * gt                // 常量 0xb0e9b0 = 0.0
       mv.vel.y += -0.0078125 * gt                // 常量 0xb0e9b4 = -1/128（待实测复核）
       mv.vel.z += -1.0       * gt                // 常量 0xb0e9b8 = -1.0
  6. FUN_180164bc0 = CheckVelocity（NaN/超界检查）
  7. FUN_180176190（近战突进：vel = -forward*75，有条件）
  8. FUN_180172870 = **CheckJumpButton**（含蹲伏处理，见 B.4）
  9. FUN_180186d60（墙面预测 trace，重力参与）   [作用待标注]
 10. FUN_18016fa80(this, ft)（墙面检测/法线收集，返回传入 AirMove）
 11. FUN_18017f640（抓钩 tether 移动，仅抓钩生效）
 12. FUN_180171dc0 [待标注]
 13. CheckVelocity
 14. **if (GetGroundEntity() == NULL) AirMove(0x180161170, ft, wall_arg)
     else WalkMove(0x180185230, ft)**            ← 分支判定 = FUN_18048cbd0
 15. FUN_180165040 / FUN_180163830 [待标注]
 16. FUN_1801688d0 = FinishGravity：vel.z -= g_grav * sv_gravity * 0.5 * ft（第二次半重力）
 17. CheckVelocity；FUN_180164950 / FUN_1801652c0 [待标注]
```

**兔子跳保速的核心顺序（子机制 1 答案）**：CheckJumpButton（步 8）在 WalkMove/AirMove（步 14）**之前**，
且 SDK 对照（gamemovement.cpp L2060-2109）确认顺序"跳跃判定 → 地面摩擦 → 移动分支"。
起跳瞬间 `GetGroundEntity()` 置空，该帧不再走地面路径。TF2 侧摩擦调用点未在 FWM 中显式出现（见 B.5 [UNKNOWN]）。

### B.2 重力（双路径闭环）

- `sv_gravity` 默认 **750**（`0x83ca70` 注册函数，desc "World gravity."）
- `gravityscale = 0.80`（`pilot_mp.set` 第 10 行，class 级设置）
- 反编译：FullWalkMove/FUN_1801688d0 中均出现 `GetGravity() * sv_gravity.GetFloat()` 的乘积形式；
  GetGravity（player 虚表 +0x478）即为 gravityscale 的读取入口（推断，见 [UNKNOWN]）
- **有效重力 ≈ 750 × 0.8 = 600 u/s²**，每 tick 分两次半步（移动前、移动后）施加

### B.3 AirMove + AirAccelerate（第一优先级核心，`0x180161170` / `0x180160f40`）

**AirMove 骨架**：
1. wishdir = fInput·forward + sInput·right（mv+0x54..0x68 基向量 × 按钮位），长度截断到 1
2. `airSpeed`（=60）与 `airAcceleration`（=500）读自 **PlayerSettings**（player+0x25a0/0x25a4；
   **`sv_airaccelerate=10` 在移动代码中零引用**——双路径覆盖实锤）
3. 调 AirAccelerate(wishdir, wishspeed = scale·maxspeed·wishlen·airSpeed, accel·fric, frametime)
4. **Lurch（键盘宽限）块**：见 B.3.2
5. 位移 trace / TryPlayerMove 内联（含 0.7 法线滑动判定）、FUN_1801835c0（StepMove）

**B.3.1 AirAccelerate（`0x180160f40`）**，记 `w` = wishdir，`v` = 速度，`W` = wishspeed：

```
if (CanAccelerate):
    addspeed = W - dot(w, v)
    if addspeed > 0:
        acc = min(addspeed, param4 * param5)     // param4=airAcceleration(500)*friction, param5=frametime
        v += w * acc                             // 同时累加 mv+0xbc (outWishVel)
    else:                                        // ← 兔跳常态（沿 wish 方向已无加速能力）
        v += w * player_extraairaccelleration.GetFloat() * frametime   // 2.0
        cap2 = max(dot(v,v), W*W)                // 以旧速为准，只旋转不降速
        if dot(v,v) > cap2: v *= sqrt(cap2/dot(v,v))
```

**结论 A**：引擎在空中**没有全局水平速度截断**。现有模拟器 `urban_arena.py` 每帧
`_limit(vx, vy, physics.horizontal_cap)` 的 430 硬截断是自定假设，引擎中不存在对应逻辑；
空中速度上限只由 AirAccelerate 的"旋转不改模长"+ Lurch 增量 + 特定钳位点共同决定。

**B.3.2 Lurch = jump_keyboardgrace 四参数（`0x180161170` 内，[CONFIRMED_DLL]）**：

```
前提：mv.buttons & 0x618（按住任一方向键）
t = curtime - player.m_flTimeLastJumped (+0x1f0c)
if t < jump_keyboardgraceperiodmax (0.5s):
    f = clamp( (t - jump_keyboardgraceperiodmin(0.2)) / (periodmax - periodmin), 0, 1 )
        * jump_keyboardgrace_strength (0.7)
    wish = normalize(fInput·forward + sInput·right)
    vdir = normalize(v.xy)
    blend = lerp(vdir, wish, f)                     // 单位向量混合
    rotated = blend * |v.xy|                        // 保持模长旋转
    cap = FUN_1805d2b80(player,0) * jump_keyboardgrace_max (0.7)   // FUN_1805d2b80 = speedscale × player+0x1db0
    d = rotated - v.xy
    if |d| > cap: d *= cap/|d|
    v.xy += d
```

窗口 [0.2, 0.5]s 内线性衰减强度、单次方向修正量上限 = 0.7 × 速度基准。
（`airStrafe*` 四参数引擎默认全 0 且 pilot_mp 未启用，与 Lurch 无关——已排查。）

### B.4 CheckJumpButton（`0x180172870`，含蹲伏处理）

关键分支与公式（[CONFIRMED_DLL]）：

1. **跳跃许可**：`jump_graceperiod(0.2s) > 距离地时间` 时仍可跳（coyote time）；
   滑铲状态（player+0x23f0）走滑铲跳分支。
2. **起跳冲量**：`impulse = sqrt( sv_gravity.GetFloat() * 2.0 * jumpheight )`
   - 常规跳：jumpheight = 60（pilot_mp.set）→ `sqrt(750*2*60) = 300 u/s`
   - 滑铲跳：改用 `slideJumpHeight = 50` → `sqrt(750*2*50) ≈ 273.86 u/s`
   - 注意：公式内用 `sv_gravity` 原值（750），而非 gravityscale 折算后的 600 —— 即起跳冲量按 750 计算、
     重力按 600 施加，实际跳高 = 300²/(2×600) = **75 units**（模拟器 TAKEOFF=340 的假设不成立）
   - `skip_jump_height_fraction=0.75`：特定状态（"skip"）下冲量乘 0.75
3. **滑铲跳速度处理**（子机制 2 核心）：
   - 若本轮滑铲带 boost（player+0x23f1）且距滑铲开始 < 0.4s：先从速度中扣除 boost 增量（player+0x23f8）
   - 随后：`if (slideMaxJumpSpeed×0.85)² < speed² < slideMaxJumpSpeed²` → 速度缩放到 **slideMaxJumpSpeed(350)**
     （即 297.5–350 区间的滑铲跳会被"托底"到 350；>350 不受影响、<297.5 不受影响）
4. 起跳收尾：`player+0x1f0c = curtime`（Lurch 锚点）、`mv.oldbuttons |= IN_JUMP`、`mv+0xb8 += 0.15`、
   二段跳/蹬墙跳分支：地面法线 z<1 时走 `FUN_180173a00`（= WallrunJump，P3 素材，
   使用 wallrunJumpUpSpeed=230/Outward=205/InputDir=80）
5. **二段跳（DoubleJump）**：本次反编译尚未定位其修改速度的确切代码路径
   （doubleJump 为 class 级设置键，pilot_mp.set 中 =1；候选位置：CheckJumpButton 空中分支或
   PlayerMove 前置处理）。→ [UNKNOWN]，见 D 采样清单 DJ-1。

### B.5 滑铲（第二优先级，触发与冲量 `0x180183180` [CONFIRMED_DLL]）

**触发条件**（全部满足）：
- `slide_whileInAir(0)` 或 地面法线 z > 0.7
- 速度平方 ≥ `slideRequiredStartSpeed²`（200² = 40000）
- 非滑铲状态下还需：class 设置 slide 开启（pilot_base: slide=1）且
  `dot(forward, wish方向) ≥ slide_max_angle_dot(0.6)`

**瞬时加速冲量（Slide Boost）**：
```
t_since = curtime - player.lastSlideStart(+0x23f4)
if t_since >= slide_boost_cooldown (2.0s):
    boosted = speed + slideSpeedBoost (150)
    cap     = slideSpeedBoostCap (400)
    if boosted <= cap:
        player.boostDelta = boosted - speed
        velocity *= boosted / speed        // 直接放大水平速度
    else:
        player.boostDelta = 0              // 速度 ≥ 250 时不给 boost
player.lastSlideStart = curtime
```
即 **boost 仅在当前速度 < 250 时生效，且结果不超过 400**。

**滑铲中的摩擦衰减**：WalkMove（`0x180185230`）内可见
`speed ← speed - speed·frametime·K`（K = player+0x22bc × settings 项 × player+0x2780 × 时间坡道），
与 `slideDecel(50)/slideVelocityDecay(0.7)`（pilot_base 覆盖引擎默认 160/0.85）的精确对应关系
→ [UNKNOWN]（需要一次带字段偏移标注的针对性复核，已列入实机对账清单）。

**摩擦与起跳顺序**（子机制 1）：见 B.1 结论。1–2 帧内起跳 → 该帧不执行地面摩擦/地面加速路径 → 速度完整保留；
晚数帧起跳 → 先经过地面路径（摩擦或向 260 冲刺速的地面加速收敛）→ 掉速。
地面摩擦的精确公式在 TF2 中未按 SDK 形式出现（sv_friction 仅被 noclip/AI 路径引用），
→ [UNKNOWN]（对账清单 F-1）。

### B.6 双路径参数表（JSON）

```json
{
  "_meta": {"来源": "server.dll 反编译 + pilot_mp.set/pilot_base.set（CRC 校验通过）", "日期": "2027-01-02"},
  "gravity": {"convar": {"name": "sv_gravity", "default": 750, "dll": "0x83ca70"},
              "settings": {"key": "gravityscale", "value": 0.80, "file": "pilot_mp.set", "line": 10},
              "effective": 600.0,
              "dll_evidence": "FullWalkMove 0x18016a9f0 内 sv_gravity 别名(0xc38f68)与 GetGravity(vtable+0x478) 乘积"},
  "jump_impulse": {"formula": "sqrt(2 * sv_gravity * jumpheight)",
                   "value": 300.0,
                   "settings": {"jumpheight": 60, "file": "pilot_mp.set", "line": 9},
                   "dll": "0x180172870"},
  "slide_jump_impulse": {"value": 273.86, "settings": {"slideJumpHeight": 50}, "dll": "0x180172870"},
  "air_control": {"convar": {"name": "sv_airaccelerate", "default": 10, "used_by_movement": false},
                  "settings": {"airSpeed": 60, "airAcceleration": 500},
                  "dll": "0x180160f40 / 0x180161170"},
  "extra_air_accel": {"convar": {"name": "player_extraairaccelleration", "default": 2.0, "dll": "0x838370"},
                      "dll": "0x180160f40 else-branch"},
  "lurch": {"convars": {"jump_keyboardgraceperiodmin": 0.2, "jump_keyboardgraceperiodmax": 0.5,
                         "jump_keyboardgrace_strength": 0.7, "jump_keyboardgrace_max": 0.7},
            "dll": ["0x838160", "0x838120", "0x8380e0", "0x8380a0"],
            "usage": "0x180161170 (AirMove)"},
  "slide": {"convars": {"slide_boost_cooldown": 2, "slide_max_angle_dot": 0.6, "slide_whileInAir": 0},
            "settings": {"slideRequiredStartSpeed": 200, "slideSpeedBoost": 150, "slideSpeedBoostCap": 400,
                          "slideMaxJumpSpeed": 350, "slideDecel": 50, "slideVelocityDecay": 0.7},
            "dll": "0x180183180"},
  "ground_speed": {"settings": {"stand.speed": 173.5, "stand.sprintspeed": 260, "crouch.speed": 80},
                   "file": "pilot_mp.set"},
  "jump_graceperiod": {"convar": {"name": "jump_graceperiod", "default": 0.2}, "dll": "0x838060"},
  "horizontal_hard_cap": {"exists": false,
                          "note": "FWM/AirMove/WalkMove 中未见全局水平截断；模拟器 430 上限为自定假设"}
}
```

### B.7 离散更新方程（dt = 1/60，起飞/滑铲跳优先级框架）

记 `g = 600`（有效重力），`t_half = g·0.5·dt`：

```
帧开始（tick n，输入：forward f∈{-1,0,1}, side s, jump J, crouch C）：
1. 若 J 且 (着地 或 距离地 ≤ 0.2s)：
      若滑铲中：先扣除 boost（若有），并应用 slideMaxJumpSpeed 托底规则
      vz ← (滑铲 ? 273.86 : 300)   [skip 状态 ×0.75]
      着地 → 置空；记录 m_flTimeLastJumped
2. 若着地（未起跳帧）：应用地面摩擦/衰减 [UNKNOWN：精确公式待 F-1]
3. 若着地：WalkMove（地面加速，收敛到 sprint 260；滑铲中走滑铲衰减）
   否则：AirMove：
      wishdir、wishspeed(≤ airSpeed·maxspeed·scale)
      AirAccelerate：addspeed = W − v·ŵ；>0 时加速，否则以 2.0·dt 沿 ŵ 微转并保模长
      Lurch：若按方向键且 t < 0.5s：按 B.3.2 旋转（修正量 ≤ 0.7×速度基准）
4. 位移 += v·dt（含 trace/斜面/台阶处理）
5. FinishGravity：vz -= g·0.5·dt
6. 若着地：vz = 0
```

430→637+ 的路径结论：引擎无全局 430 截断；速度增长来自滑铲 boost（<250 时 +150 至 400）、
滑铲跳托底（297.5–350 托到 350）、墙跑蹬跳（P3）与抓钩等加成叠加，空中只旋转不掉速；
模拟器若删除 `_limit(430)` 并按上式实现，即可复现实机突破 430 的行为（待 C 验证）。

---

## 交付物 C · Python 算子与实机对账包

见 `tools/motion_pilot1_ops.py`（纯 Python，无第三方依赖；含 5 个单元测试，可直接 `python tools/motion_pilot1_ops.py` 运行）。
实现按 B.7 框架，函数注释保留 DLL 地址。

实机采样清单（D-044 对账用，60 tick 录制，记录 pos/vel/buttons/angles/grounded）：
1. **BJ-1 平地连续兔跳**：冲刺起跑 → 落地瞬间连点跳，8 秒。比对：每 tick 水平速度曲线、
   起跳帧 vs 落地帧的速度差（预期 |Δv_h| ≈ 0）。
2. **SL-1 滑铲 boost 冷却**：速度 ≥250 时连续两次滑铲，间隔 <2s 与 >2s 各一组。
   比对：boost 帧 `Δspeed = min(150, 400−speed)`；<250 才生效。
3. **SL-2 滑铲跳托底**：以 ~310 速度滑铲起跳。比对：起跳帧速度是否被托到 350（297.5–350 区间）。
4. **LU-1 起跳后 Lurch 变向**：直线跳起后 0.25s 按侧向键。比对：速度方向随时间的旋转速率
   与 0.7×速度基准上限。
5. **DJ-1 空中二段跳**：跳跃后在空中再按跳。比对：二次起跳的 vz 改写值与水平速度变化
   （当前 [UNKNOWN]，此采样即定位依据）。
6. **F-1 落地不跳滑行**：落地后不跳继续跑 2 秒。比对：地面减速率（定位摩擦公式）。

## D · [UNKNOWN] 汇总（不臆测，均已给方案）

| # | 项 | 现状 | 计划 |
|---|---|---|---|
| U1 | 二段跳速度改写规则 | 代码路径未定位（doubleJump=1 为 class 设置） | DJ-1 实机采样 + 定位 m_pressedJump/0x1e88 位 |
| U2 | 地面摩擦（非滑铲）精确公式 | sv_friction 未被移动代码引用；疑似在 WalkMove 内联或读 PlayerSettings | F-1 实机采样反推 + WalkMove 字段级复核 |
| U3 | 滑铲衰减 K 中 player+0x22bc / +0x2780 语义 | 已见公式形态，系数未命名 | 结合 F-1/SL-1 采样反推 |
| U4 | player+0x1dac / +0x1db0（速度基准）与 173.5/260 的对应 | 位置已确认 | 实机读取（Northstar 脚本可直读）或动态分析 |
| U5 | 内联重力 y 项 -1/128 | 常量已确认存在，物理意义待验证 | BJ-1 轨迹对比即可显影 |
| U6 | FUN_180186c70 / FUN_180170e60 / FUN_180165f40 等因子语义 | 地址与公式形态已知 | 抓钩/特殊状态外恒为中性值，P1 可先按 1.0 处理并在对账中验证 |
| U7 | GetGravity(vtable+0x478) 与 gravityscale 的绑定 | 强推断（乘积形态 + settings 值吻合） | 动态验证或 Northstar 读取 |
