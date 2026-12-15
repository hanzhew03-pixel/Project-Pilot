# UDP 37016 临时外部入站阻止方案（v2 集成候选审查稿；未授权执行）

- 状态：**v2 集成候选审查稿，未授权执行；R-004-40 hold 保留；不得查询或修改真实防火墙、提权、恢复、重试、部署、启动游戏或专服、采集或训练**。本稿仅离线审查；原锁定文档与已审函数原件保持不变，未经 Codex 审核并锁定新提交/主正文 SHA256 及用户另行授权前不得执行。
- 基准与保持项：输入锁定提交 `ad04de140d77d37e72d4d31a5fb7a23c0f05e71e`；`docs/firewall_temp_block_plan.md`（blob `125a45d24aff5503bddb4d7da4f1b0786bb34179`）与 `docs/firewall_v2_candidate.md`（blob `334fb6fff0d98a19a442f52aae22ea7c5e95240a`）保持不修改。仅把已审 `Get-PPDiagnosticHint` 接入父端提示、`Get-PPDiagnosticCode` 接入子端清理完成后的分类；固定七字段、规则范围、严格 `Full`、归属检查、清理及恢复块保持；恢复块逐字不变，旧恢复块默认只读不作为双存储无残留证明；只读审计独立，不接入本候选执行块。
- 用途：记录并执行一次临时阻止规则的创建、核验与清理；执行窗口内不等待信箱或用户输入。
- 范围：仅创建、核验、清理一条本次新增的入站 Block 规则；不修改已有规则、默认策略、出站或接口。
- 非目标：不验证网络可达性，不启动游戏/专服，不读取真实日志，不执行端口探测。

## 创建前：普通端编号与离线启动构造（v2 候选审查；真实操作暂停）

普通端生成并保留 32 位小写十六进制随机编号（大小写敏感、绝对首尾校验），只把经验证的单个编号传给固定已审核脚本。脚本在可信本地固定目录按编号派生独立尝试记录；不接收任意路径，不依赖环境继承、`cmd.exe` 或手动粘贴。以下为离线启动构造；当前暂停真实操作，未来仅在 Codex 审核并另行确认后使用：

```powershell
function New-PPCommandText {
    param([string]$Body, [string]$AttemptId)
    return "& {`n" + $Body + "`n} -AttemptId '" + $AttemptId + "'"
}
$attemptId = [guid]::NewGuid().ToString('N')
if (-not ($attemptId -cmatch '\A[0-9a-f]{32}\z')) { throw 'invalid_attempt_id' }
Write-Output "ATTEMPT_ID=$attemptId"
$repo = (& git rev-parse --show-toplevel).Trim()
if ([string]::IsNullOrWhiteSpace($repo)) { throw 'repo_not_found' }
$lockedCommit = '<LOCKED_COMMIT>'
$expectedBodySha256 = 'f3a0665ba9da4ab47743a5d8854d801f8df1e1df300c175399779ce0e94bd4a5'
$doc = (& git -C $repo show ($lockedCommit + ':docs/firewall_v2_integration_candidate.md')) -join "`n"
$blocks = [regex]::Matches($doc, '(?s)```powershell\r?\n(.*?)\r?\n```')
if ($blocks.Count -ne 3) { throw 'locked_document_invalid' }
$body = ($blocks[1].Groups[1].Value -replace "`r`n", "`n").Trim()
$sha = ([BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($body)))).Replace('-', '').ToLowerInvariant()
if ($sha -ne $expectedBodySha256.ToLowerInvariant()) { throw 'body_hash_mismatch' }
$launchVersion = 'v2'
$recordRoot = 'C:\ProgramData\ProjectPilot\TempBlockAttempts'
$commandText = New-PPCommandText $body $attemptId
$launchArgs = @('-NoProfile','-NonInteractive','-Command',$commandText)
function Get-PPDiagnosticHint {
    param($Version, $Completed, $Code)
    if ($Version -isnot [string] -or $Version -cnotin @('v1','v2') -or
        $Completed -isnot [bool] -or -not $Completed -or $Code -isnot [int]) {
        return 'unknown'
    }
    if ($Code -eq 20) { return 'success' }
    if ($Code -eq 22) { return 'cleanup_or_unknown' }
    if ($Version -ceq 'v1') {
        if ($Code -eq 21) { return 'legacy_aborted_cleaned' }
        return 'unknown'
    }
    if ($Code -eq 121) { return 'aborted_before_create' }
    if ($Code -eq 122) { return 'effective_unconfirmed' }
    if ($Code -eq 123) { return 'aborted_after_create_cleaned' }
    return 'unknown'
}
# 本候选未授权执行；提权启动部分保持注释禁用。仅审查通过并另行确认后才可提权唯一该进程：
# 显式绑定 v2；等待与退出码必须来自同一进程；任何失败/异常保持 unknown；只输出阶段提示，不作为退出码：
# $exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
# $p = $null
# $completed = $false
# $code = $null
# $hint = 'unknown'
# try {
#     $p = Start-Process -FilePath $exe -Verb RunAs -ArgumentList $launchArgs -PassThru
#     if ($null -ne $p) { $p.WaitForExit(); $completed = $true; $code = $p.ExitCode }
# } catch {
#     $completed = $false; $code = $null
# }
# $hint = Get-PPDiagnosticHint $launchVersion $completed $code
# Write-Output "HINT=$hint"
```

- 固定记录目录为 `C:\ProgramData\ProjectPilot\TempBlockAttempts`；2026-12-15 已按用户授权由管理员提权创建并复核：父/子目录均为目录、非重解析，继承已移除，DACL 仅保留 `NT AUTHORITY\SYSTEM` 与 `BUILTIN\Administrators` 完全控制，所有者 `BUILTIN\Administrators`；记录子目录内有首次验证留下的 1 条 `ATTEMPTED` 审计记录。脚本执行时仍检查目录/祖先可信前提；目录缺失、祖先重解析或权限不明时直接停止，不创建系统目录。
- 启动正文从锁定提交的候选审查稿 `docs/firewall_v2_integration_candidate.md` 第二个 PowerShell 代码块提取，归一 LF/去首尾空白后计算 SHA256，与本候选父端常量 `$expectedBodySha256` 一致；不一致不启动。父端显式绑定 `$launchVersion = 'v2'`，等待与退出码来自同一启动进程；启动/等待失败或异常一律由 `Get-PPDiagnosticHint` 返回 `unknown`，提示字符串只作阶段提示、绝不作为退出码。提权启动部分保持注释禁用（`$lockedCommit` 在候选锁定前仍为占位符，执行前须由新锁定指令固化）；禁止使用固定路径脚本正文、放置真实脚本或规避执行策略。
- 主方案在调用创建前，以 `CreateNew` 排他创建 `<ID>.attempt`，写入 `PP_TEMP_BLOCK_ATTEMPT_V1|ID=<ID>|STATE=ATTEMPTED`，刷新并读回一致、确认文件非重解析后，才允许调用创建；文件已存在、写入失败或读回不一致即中止，绝不覆盖。
- 恢复使用同一固定目录和同源记录；`param([switch]$Apply)` 默认只读，`-Apply` 只能由未来执行指令显式传入，不继承环境变量。缺失、伪造、编号不同、状态不符或无法确认时，即使对象匹配也不删除。
- 此前 `-File` 被执行策略拦截的证据类别是普通权限本机子进程实测的 `UnauthorizedAccess`（执行策略拒绝脚本文件），不是管理员策略或所有环境的证明。因此方案不再用 `-File`；未来若 `-Command`/受限语言模式等仍被策略阻止，列为阻塞，不反复尝试、不绕过。

## 地址覆盖

远程源地址使用显式 CIDR 列表，不使用 `Any`：

- IPv4：8 个 CIDR，覆盖 `0.0.0.0/1` 中除 `127.0.0.0/8` 外的部分，以及 `128.0.0.0/1`；显式排除整个 `127.0.0.0/8`。
- IPv6：`::/128`、从 `::2/127` 到 `4000::/2` 的 126 个前缀，以及 `8000::/1`；共 128 个 CIDR，覆盖除 `::1` 外的全部 IPv6 地址。
- 地址条目总数固定为 **136**。创建前核对数量、不含 `Any`/回环。
- 创建后把实际 RemoteAddress 与预期列表都解析为 IPv4/IPv6 闭区间，按地址族合并后比较：等价范围、拆分前缀可通过；回环越界、缺口、`Any`、主机名或未知格式拒绝。主方案和恢复使用同一区间合并逻辑。
- 2026-12-15 实测 IPv4 `RemoteAddress` 返回 `地址/点分掩码` 形式（如 `0.0.0.0/192.0.0.0` 等价于 `0.0.0.0/2`）；主方案与恢复块使用同一解析/区间合并函数，同时接受数字前缀与点分掩码。点分掩码仅接受严格四段、每段 0..255、无前导零、连续 1 后 0 且主机位为 0 的规范形式，歧义、非连续、越界、主机位非零（会扩大/缩小原范围）均拒绝；IPv6 仍按数字前缀/范围解析。Windows Firewall 对单条规则地址条目上限、IPv6 边界的完整返回表示仍待重验确认；若创建失败或合并集合不一致，中止并清理。

## 策略存储与不确定性

- 计划在 `PersistentStore` 创建，`ActiveStore` 只读核验；不假定 `ActiveStore` 可写。
- `PersistentStore` 是否可写、规则何时出现在 `ActiveStore`、GPO/第三方策略是否覆盖，均**未在本机离线验证**。预检或创建后核验失败即中止。
- 清理归属只以 `PersistentStore` 中唯一、精确名称、owner 标记和全部规则属性一致的持久对象为准；`ActiveStore` 副本不能证明持久对象归属，其缺失（0 条）不阻止清理已核实的持久对象，但其查询失败或残留必须报告为未知/残留。
- 主流程和清理的持久/生效查询分开处理：`PersistentStore` 查询失败不删除；`ActiveStore` 查询失败不丢弃已读取的持久对象结果，仍按持久对象条件决定是否精确清理，但双存储复核不完整时报告未知。
- 成功还要求 ActiveStore 规则的 `PrimaryStatus=OK` 且 `EnforcementStatus=Full`，且配置文件 `AllowLocalFirewallRules` 明确允许本地规则。2026-12-15 首次实测该入站 Block 规则返回 `EnforcementStatus=NotApplicable`，`PrimaryStatus=OK` 与 `NotApplicable` 组合**不被视为生效证明**，不得返回成功；按第 46 条审查意见保持严格 `Full` 及全部原条件才可能返回 20，且仍不代表网络隔离实测通过。该属性的实际返回类型未在本机离线核实（无官方资料链接/脱敏实测证据）；方案只把布尔 `True` 或类型名可识别为 `GpoBoolean` 且值为 `True` 视为允许；`False`、`NotConfigured`、未知类型、缺失均不得报成功。`AllowLocalPolicyMerge` 是策略/GPO 名称，未找到与 `Get-NetFirewallProfile` 属性一一对应证据，标为【未知】，不作独立属性检查。仍按持久对象条件清理本次规则。
- 这些只是策略状态检查，不是实际流量、监听范围或隔离证明。
- 不使用 `netsh` 文本解析作为成功依据；以结构化 `Get-NetFirewall*` 返回值为准。
- 所有规则查询使用全量查询后按精确名称/前缀筛选，不使用 `-Name` 查找的“未找到”异常，也不使用 `SilentlyContinue`；查询失败与确切无匹配严格区分，查询失败时预检中止、复核记未知。

## 主方案（v2 候选；未授权执行）

```powershell
param([string]$AttemptId)
$ErrorActionPreference = 'Stop'
$store = 'PersistentStore'
$active = 'ActiveStore'
$port = 37016
$recordRoot = 'C:\ProgramData\ProjectPilot\TempBlockAttempts'
$validId = ($AttemptId -cmatch '\A[0-9a-f]{32}\z')
if ($validId) {
    $attemptRecord = Join-Path $recordRoot ($AttemptId + '.attempt')
    $attemptLine = 'PP_TEMP_BLOCK_ATTEMPT_V1|ID=' + $AttemptId + '|STATE=ATTEMPTED'
    $ruleName = 'ProjectPilot.TempBlock.37016.' + $AttemptId
    $displayName = 'Project Pilot temporary 37016 inbound block ' + $AttemptId
    $description = 'ProjectPilot.TempBlock.37016; owner=' + $AttemptId
    $planResult = 'failed'; $reason = 'none'
    $cleanup = 'not_run'; $residue = 'unknown'
} else {
    $attemptRecord = ''; $attemptLine = ''
    $ruleName = ''; $displayName = ''; $description = ''
    $planResult = 'aborted'; $reason = 'invalid_attempt_id'
    $cleanup = 'nothing_to_remove'; $residue = 'false'
}
$deadline = [DateTime]::UtcNow.AddSeconds(60)
$createStarted = $false
$remoteAddresses = @(
    '0.0.0.0/2'
    '64.0.0.0/3'
    '96.0.0.0/4'
    '112.0.0.0/5'
    '120.0.0.0/6'
    '124.0.0.0/7'
    '126.0.0.0/8'
    '128.0.0.0/1'
    '::/128'
)
function Get-PPIPv6Prefix {
    param([int]$Exponent, [int]$PrefixLength)
    $raw = [System.Numerics.BigInteger]::Pow(2, $Exponent).ToByteArray()
    $bytes = [byte[]]::new(16)
    $count = [Math]::Min($raw.Length, 16)
    for ($i = 0; $i -lt $count; $i++) {
        $bytes[15 - $i] = $raw[$i]
    }
    return ([System.Net.IPAddress]::new($bytes).ToString() + '/' + [string]$PrefixLength)
}
for ($i = 1; $i -le 126; $i++) {
    $remoteAddresses += (Get-PPIPv6Prefix -Exponent $i -PrefixLength (128 - $i))
}
$remoteAddresses += '8000::/1'
function ConvertTo-PPBigInt {
    param([byte[]]$Bytes)
    $little = [byte[]]::new($Bytes.Length + 1)
    for ($i = 0; $i -lt $Bytes.Length; $i++) {
        $little[$i] = $Bytes[$Bytes.Length - 1 - $i]
    }
    return [System.Numerics.BigInteger]::new($little)
}
function Get-PPIntervals {
    param($Text)
    $value = ([string]$Text).Trim()
    if ([string]::IsNullOrWhiteSpace($value)) { throw 'address' }
    if ($value -ieq 'Any') { throw 'address_any' }
    if ($value -match '^(.+)-(.+)$') {
        $left = [System.Net.IPAddress]::Parse($matches[1])
        $right = [System.Net.IPAddress]::Parse($matches[2])
        if ($left.AddressFamily -ne $right.AddressFamily) { throw 'address' }
        $family = 'IPv4'
        if ($left.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetworkV6) { $family = 'IPv6' }
        $start = ConvertTo-PPBigInt ($left.GetAddressBytes())
        $end = ConvertTo-PPBigInt ($right.GetAddressBytes())
        if ($start -gt $end) { throw 'address' }
        return @([pscustomobject]@{Family=$family;Start=$start;End=$end})
    }
    $parts = $value.Split('/')
    if ($parts.Count -gt 2) { throw 'address' }
    $ip = [System.Net.IPAddress]::Parse($parts[0])
    $max = 32
    $family = 'IPv4'
    if ($ip.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetworkV6) {
        $max = 128; $family = 'IPv6'
    }
    if ($parts.Count -eq 2) {
        $prefix = 0
        if (-not [int]::TryParse($parts[1], [ref]$prefix)) {
            if ($family -ne 'IPv4' -or $parts[1] -notmatch '^(0|[1-9][0-9]{0,2})(\.(0|[1-9][0-9]{0,2})){3}$') { throw 'address' }
            $mb = [System.Net.IPAddress]::Parse($parts[1]).GetAddressBytes()
            $bits=0; $zero=$false
            foreach ($b in $mb) { for ($k=7; $k -ge 0; $k--) { if (($b -shr $k) -band 1) { if ($zero) { throw 'address' }; $bits++ } else { $zero=$true } } }
            $ib = $ip.GetAddressBytes()
            for ($i=0; $i -lt 4; $i++) { if ($ib[$i] -band (-bnot $mb[$i]) -band 255) { throw 'address' } }
            $prefix = $bits
        }
    } else {
        $prefix = $max
    }
    if ($prefix -lt 0 -or $prefix -gt $max) { throw 'address' }
    $start = ConvertTo-PPBigInt ($ip.GetAddressBytes())
    $size = [System.Numerics.BigInteger]::Pow(2, $max - $prefix)
    $start = $start - ($start % $size)
    $end = $start + $size - 1
    return @([pscustomobject]@{Family=$family;Start=$start;End=$end})
}
function Get-PPMergedSet {
    param($Values)
    $items = @()
    foreach ($value in $Values) { $items += @(Get-PPIntervals $value) }
    if ($items.Count -eq 0) { throw 'address' }
    $result = @()
    foreach ($family in @('IPv4', 'IPv6')) {
        $list = @($items | Where-Object { $_.Family -eq $family } | Sort-Object Start)
        if ($list.Count -eq 0) { continue }
        $current = $list[0]
        for ($i = 1; $i -lt $list.Count; $i++) {
            $next = $list[$i]
            if ($next.Start -le ($current.End + 1)) {
                if ($next.End -gt $current.End) { $current.End = $next.End }
            } else {
                $result += ($family + ':' + $current.Start.ToString() + '-' + $current.End.ToString())
                $current = $next
            }
        }
        $result += ($family + ':' + $current.Start.ToString() + '-' + $current.End.ToString())
    }
    return @($result)
}
function Assert-PPDeadline {
    if ([DateTime]::UtcNow -gt $deadline) { throw 'timeout' }
}
function Get-PPAllRules {
    param($PolicyStore)
    return @(Get-NetFirewallRule -PolicyStore $PolicyStore -ErrorAction Stop)
}
function Get-PPRuleRows {
    param($PolicyStore)
    return @((Get-PPAllRules $PolicyStore) | Where-Object { [string]$_.Name -eq $ruleName })
}
function Test-PPLocalRuleEnabled {
    param($Value)
    if ($null -eq $Value) { return $false }
    if ($Value -is [bool]) { return $Value }
    $typeName = $Value.GetType().FullName
    if ($typeName -eq 'Microsoft.PowerShell.Cmdletization.GeneratedTypes.NetSecurity.GpoBoolean' -or
        $Value.GetType().Name -eq 'GpoBoolean') {
        return ([string]$Value -eq 'True')
    }
    return $false
}
function Test-PPRuleShape {
    param($Rule)
    try {
        if ([string]$Rule.Name -ne $ruleName) { return $false }
        if ([string]$Rule.DisplayName -ne $displayName) { return $false }
        if ([string]$Rule.Description -ne $description) { return $false }
        if ([string]$Rule.Direction -ne 'Inbound') { return $false }
        if ([string]$Rule.Action -ne 'Block') { return $false }
        if ([string]$Rule.Enabled -ne 'True') { return $false }
        if ([string]$Rule.Profile -ne 'Any') { return $false }
        $portFilter = @(Get-NetFirewallPortFilter -AssociatedNetFirewallRule $Rule -ErrorAction Stop)
        if ($portFilter.Count -ne 1) { return $false }
        $protocol = [string]$portFilter[0].Protocol
        if ($protocol -ne 'UDP' -and $protocol -ne '17') { return $false }
        $localPort = @($portFilter[0].LocalPort | ForEach-Object { [string]$_ })
        if ($localPort.Count -ne 1 -or $localPort[0] -ne '37016') { return $false }
        $remotePort = @($portFilter[0].RemotePort | ForEach-Object { [string]$_ })
        if ($remotePort.Count -ne 1 -or $remotePort[0] -ne 'Any') { return $false }
        $app = @(Get-NetFirewallApplicationFilter -AssociatedNetFirewallRule $Rule -ErrorAction Stop)
        if ($app.Count -ne 1 -or [string]$app[0].Program -ne 'Any') { return $false }
        $svc = @(Get-NetFirewallServiceFilter -AssociatedNetFirewallRule $Rule -ErrorAction Stop)
        if ($svc.Count -ne 1 -or [string]$svc[0].Service -ne 'Any') { return $false }
        $addr = @(Get-NetFirewallAddressFilter -AssociatedNetFirewallRule $Rule -ErrorAction Stop)
        if ($addr.Count -ne 1) { return $false }
        $localAddr = @($addr[0].LocalAddress | ForEach-Object { [string]$_ })
        if ($localAddr.Count -ne 1 -or $localAddr[0] -ne 'Any') { return $false }
        $expected = @(Get-PPMergedSet $remoteAddresses)
        $actual = @(Get-PPMergedSet @($addr[0].RemoteAddress))
        if ($expected.Count -ne $actual.Count) { return $false }
        if (@(Compare-Object -ReferenceObject $expected -DifferenceObject $actual).Count -ne 0) { return $false }
        $iface = @(Get-NetFirewallInterfaceFilter -AssociatedNetFirewallRule $Rule -ErrorAction Stop)
        if ($iface.Count -ne 1 -or [string]$iface[0].InterfaceAlias -ne 'Any') { return $false }
        $type = @(Get-NetFirewallInterfaceTypeFilter -AssociatedNetFirewallRule $Rule -ErrorAction Stop)
        if ($type.Count -ne 1 -or [string]$type[0].InterfaceType -ne 'Any') { return $false }
        return $true
    } catch {
        return $false
    }
}
if ($validId) {
    Write-Output "ATTEMPT_ID=$AttemptId"
    Write-Output "RULE_NAME=$ruleName"
}
try {
    if (-not $validId) { throw 'abort' }
    try {
        $udp = @(Get-NetUDPEndpoint -ErrorAction Stop | Where-Object { [int]$_.LocalPort -eq $port })
    } catch {
        $reason = 'port_check_failed'; throw 'abort'
    }
    if ($udp.Count -ne 0) { $reason = 'port_in_use'; throw 'abort' }
    if ($remoteAddresses.Count -ne 136) { $reason = 'address_list_invalid'; throw 'abort' }
    if (@($remoteAddresses | Where-Object {
        $_ -ieq 'Any' -or $_ -match '^127\.' -or $_ -ieq '::1'
    }).Count -ne 0) { $reason = 'address_list_invalid'; throw 'abort' }
    try {
        $profilesP = @(Get-NetFirewallProfile -PolicyStore $store -ErrorAction Stop)
        $profilesA = @(Get-NetFirewallProfile -PolicyStore $active -ErrorAction Stop)
    } catch {
        $reason = 'policy_unavailable'; throw 'abort'
    }
    if ($profilesP.Count -ne 3 -or $profilesA.Count -ne 3) {
        $reason = 'policy_unavailable'; throw 'abort'
    }
    foreach ($profile in $profilesA) {
        $localRuleProperty = $profile.PSObject.Properties['AllowLocalFirewallRules']
        if ([string]$profile.Enabled -ne 'True' -or
            $null -eq $localRuleProperty -or
            -not (Test-PPLocalRuleEnabled $localRuleProperty.Value)) {
            $reason = 'policy_unavailable'; throw 'abort'
        }
    }
    try {
        $allPersistent = @(Get-PPAllRules $store)
        $allActive = @(Get-PPAllRules $active)
    } catch {
        $reason = 'rule_query_failed'; throw 'abort'
    }
    $existing = @($allPersistent + $allActive | Where-Object {
        [string]$_.Name -eq $ruleName
    })
    if ($existing.Count -ne 0) { $reason = 'name_conflict'; throw 'abort' }
    $old = @($allPersistent + $allActive | Where-Object {
        [string]$_.DisplayName -like 'Project Pilot temporary 37016 inbound block*'
    })
    if ($old.Count -ne 0) { $reason = 'residue_found'; throw 'abort' }
    Assert-PPDeadline
    try {
        $cursor = [IO.DirectoryInfo]::new($recordRoot)
        for ($depth = 0; $depth -lt 3; $depth++) {
            if (-not $cursor.Exists -or
                (($cursor.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) { throw 'root' }
            $cursor = $cursor.Parent
        }
        $recordBytes = [Text.UTF8Encoding]::new($false).GetBytes($attemptLine)
        $stream = [IO.File]::Open($attemptRecord, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
        try {
            $stream.Write($recordBytes, 0, $recordBytes.Length)
            $stream.Flush($true)
        } finally {
            $stream.Dispose()
        }
        if ((([IO.File]::ReadAllText($attemptRecord)).Trim()) -ne $attemptLine) { throw 'record' }
        $fileInfo = [IO.FileInfo]::new($attemptRecord)
        if (($fileInfo.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'record' }
    } catch {
        $reason = 'attempt_record_failed'; throw 'abort'
    }
    $createStarted = $true
    try {
        $created = New-NetFirewallRule -PolicyStore $store -Name $ruleName -DisplayName $displayName -Description $description -Direction Inbound -Action Block -Protocol UDP -LocalPort $port -RemoteAddress $remoteAddresses -Profile Any -Enabled True -ErrorAction Stop
    } catch {
        $reason = 'create_failed'; throw 'abort'
    }
    Assert-PPDeadline
    try {
        $persistent = @(Get-PPRuleRows $store)
        $effective = @(Get-PPRuleRows $active)
    } catch {
        $reason = 'rule_query_failed'; throw 'abort'
    }
    if ($persistent.Count -ne 1 -or $effective.Count -ne 1) {
        $reason = 'store_mismatch'; throw 'abort'
    }
    if (-not (Test-PPRuleShape $persistent[0])) {
        $reason = 'rule_mismatch'; throw 'abort'
    }
    if (-not (Test-PPRuleShape $effective[0])) {
        $reason = 'effective_rule_mismatch'; throw 'abort'
    }
    if ([string]$effective[0].PrimaryStatus -ne 'OK' -or
        [string]$effective[0].EnforcementStatus -ne 'Full') {
        $reason = 'effective_not_confirmed'; throw 'abort'
    }
    Assert-PPDeadline
    $planResult = 'ok'; $reason = 'none'
} catch {
    if ($planResult -ne 'ok') { $planResult = 'aborted' }
    if ($reason -eq 'none') {
        if ($_.Exception.Message -eq 'timeout') { $reason = 'timeout' }
        else { $reason = 'unexpected_failure' }
    }
} finally {
    $persistentQueryFailed = $false
    $activeQueryFailed = $false
    try {
        $allPersistent = @(Get-PPAllRules $store)
    } catch {
        $persistentQueryFailed = $true
    }
    try {
        $allActive = @(Get-PPAllRules $active)
    } catch {
        $activeQueryFailed = $true
    }
    if ($persistentQueryFailed) {
        $cleanup = 'cleanup_query_failed'; $residue = 'unknown'
    } else {
        try {
            $persistent = @($allPersistent | Where-Object { [string]$_.Name -eq $ruleName })
            if ($activeQueryFailed) {
                $effective = @()
            } else {
                $effective = @($allActive | Where-Object { [string]$_.Name -eq $ruleName })
            }
            if (-not $createStarted) {
                if ($activeQueryFailed) {
                    $cleanup = 'cleanup_query_failed'; $residue = 'unknown'
                } elseif (($persistent.Count + $effective.Count) -eq 0) {
                    $cleanup = 'nothing_to_remove'; $residue = 'false'
                } else {
                    $cleanup = 'not_created'; $residue = 'unknown'
                }
            } elseif ($persistent.Count -eq 0) {
                $cleanup = 'persistent_missing'; $residue = 'unknown'
            } elseif ($persistent.Count -gt 1) {
                $cleanup = 'persistent_duplicate'; $residue = 'unknown'
            } elseif (-not (Test-PPRuleShape $persistent[0])) {
                $cleanup = 'persistent_mismatch'; $residue = 'unknown'
            } else {
                Remove-NetFirewallRule -PolicyStore $store -Name $ruleName -ErrorAction Stop
                $leftP = $null
                $leftA = $null
                $leftPFailed = $false
                $leftAFailed = $false
                try {
                    $leftP = @(Get-PPRuleRows $store)
                } catch {
                    $leftPFailed = $true
                }
                try {
                    $leftA = @(Get-PPRuleRows $active)
                } catch {
                    $leftAFailed = $true
                }
                if ($leftPFailed -or $leftAFailed) {
                    $cleanup = 'residue_query_failed'; $residue = 'unknown'
                } elseif ($leftP.Count -eq 0 -and $leftA.Count -eq 0) {
                    $cleanup = 'ok'; $residue = 'false'
                } else {
                    $cleanup = 'residue'; $residue = 'true'
                }
            }
        } catch {
            $cleanup = 'cleanup_failed'; $residue = 'unknown'
        }
    }
}
if ($planResult -eq 'ok' -and $cleanup -notin @('ok', 'nothing_to_remove')) {
    $planResult = 'cleanup_failed'
}
function Get-PPDiagnosticCode {
    param($Started, $Plan, $Reason, $Cleanup, $Residue)
    if ($Started -isnot [bool] -or $Plan -isnot [string] -or
        $Reason -isnot [string] -or $Cleanup -isnot [string] -or
        $Residue -isnot [string] -or $Residue -cne 'false') { return 22 }
    $both = @('rule_query_failed', 'timeout', 'unexpected_failure')
    if (-not $Started) {
        $before = $both + @('port_check_failed', 'port_in_use', 'address_list_invalid',
            'policy_unavailable', 'name_conflict', 'residue_found', 'attempt_record_failed')
        if ($Plan -ceq 'aborted' -and $Cleanup -ceq 'nothing_to_remove' -and
            $Reason -cin $before) { return 121 }
        return 22
    }
    if ($Cleanup -cne 'ok') { return 22 }
    if ($Plan -ceq 'ok' -and $Reason -ceq 'none') { return 20 }
    if ($Plan -cne 'aborted') { return 22 }
    if ($Reason -ceq 'effective_not_confirmed') { return 122 }
    $after = $both + @('create_failed', 'store_mismatch', 'rule_mismatch', 'effective_rule_mismatch')
    if ($Reason -cin $after) { return 123 }
    return 22
}
$exitCode = Get-PPDiagnosticCode $createStarted $planResult $reason $cleanup $residue
Write-Output "CREATE_STARTED=$createStarted"
Write-Output "PLAN_RESULT=$planResult"
Write-Output "PLAN_REASON=$reason"
Write-Output "CLEANUP_STATUS=$cleanup"
Write-Output "RESIDUE=$residue"
exit $exitCode
```

## 固定输出

只输出 `ATTEMPT_ID`、`RULE_NAME`、`CREATE_STARTED`、`PLAN_RESULT`、`PLAN_REASON`、`CLEANUP_STATUS`、`RESIDUE`。不输出地址、规则原文、用户路径或异常原文。

固定输出七字段保持原样；v2 退出码分类（不产生旧 21）：

- `20`：创建、两存储核验、清理、无残留均通过（`CREATE_STARTED=True`、`PLAN_RESULT=ok`、`PLAN_REASON=none`、`CLEANUP_STATUS=ok`、`RESIDUE=false`）。
- `121`：创建前中止（`CREATE_STARTED=False`、`PLAN_RESULT=aborted`、`CLEANUP_STATUS=nothing_to_remove`、`RESIDUE=false`，原因属于创建前/两阶段共有列表）。
- `122`：创建后生效未确认（`CREATE_STARTED=True`、`PLAN_RESULT=aborted`、`PLAN_REASON=effective_not_confirmed`、`CLEANUP_STATUS=ok`、`RESIDUE=false`）。
- `123`：创建后其他中止且已清理（`CREATE_STARTED=True`、`PLAN_RESULT=aborted`、原因属于其他创建后/两阶段共有列表、`CLEANUP_STATUS=ok`、`RESIDUE=false`）。
- `22`：清理异常或未知（残留、清理查询失败、字段/类型矛盾或其他未知结果）；`121/122/123` 均非成功，不得降级为已清理。

固定字段取值说明（保持不变）：

- `ok`：创建、两存储核验、清理、无残留均通过。
- `aborted`：预检/创建/核验中止；`PLAN_REASON` 为固定码（如 `port_in_use`、`name_conflict`、`residue_found`、`policy_unavailable`、`rule_query_failed`、`store_mismatch`、`rule_mismatch`、`effective_rule_mismatch`、`timeout`、`create_failed`、`invalid_attempt_id`、`attempt_record_failed`）。
- `cleanup_failed`：操作失败或清理/复核失败；`CLEANUP_STATUS`/`RESIDUE` 说明。
- `CLEANUP_STATUS=not_created`：预检中止且发现既有对象，本次未进入创建，不删除。
- `CLEANUP_STATUS=persistent_missing`/`persistent_duplicate`/`persistent_mismatch`：持久对象缺失、重复或属性/归属不一致，不删除。
- `CLEANUP_STATUS=cleanup_query_failed`/`residue_query_failed`：查询失败，不能报告无残留。
- `RESIDUE=true/unknown`：清理后仍有对象或无法确认；必须人工按精确恢复步骤处理。

## 强制终止后的精确恢复

`finally` 不能覆盖进程被强制终止、断电或终端崩溃；60 秒是协作式超时，不保证在阻塞调用或强制退出时自动清理。恢复必须使用普通端保存并经严格校验的 `<ATTEMPT_ID>`，由它派生记录路径和规则名称；记录必须存在且为 `ATTEMPTED`。默认不删除，只有 `-Apply` 显式传入时才允许精确删除；若未确认创建尝试，只做只读查询。

```powershell
param([string]$AttemptId, [switch]$Apply)
$ErrorActionPreference = 'Stop'
$recordRoot = 'C:\ProgramData\ProjectPilot\TempBlockAttempts'
$applyRecovery = [bool]$Apply
if (-not ($AttemptId -cmatch '\A[0-9a-f]{32}\z')) {
    Write-Output 'RECOVERY_RESULT=invalid_token'
    return
}
$attemptRecord = Join-Path $recordRoot ($AttemptId + '.attempt')
$attemptExpected = 'PP_TEMP_BLOCK_ATTEMPT_V1|ID=' + $AttemptId + '|STATE=ATTEMPTED'
try {
    $cursor = [IO.DirectoryInfo]::new($recordRoot)
    for ($depth = 0; $depth -lt 3; $depth++) {
        if (-not $cursor.Exists -or
            (($cursor.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) { throw 'root' }
        $cursor = $cursor.Parent
    }
    $fileInfo = [IO.FileInfo]::new($attemptRecord)
    if ($fileInfo.Exists -and
        (($fileInfo.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) { throw 'record' }
    $attemptText = ([IO.File]::ReadAllText($attemptRecord)).Trim()
} catch {
    $attemptText = ''
}
if ($attemptText -ne $attemptExpected) {
    Write-Output 'RECOVERY_RESULT=record_invalid'
    return
}
$ruleName = 'ProjectPilot.TempBlock.37016.' + $AttemptId
$displayName = 'Project Pilot temporary 37016 inbound block ' + $AttemptId
$description = 'ProjectPilot.TempBlock.37016; owner=' + $AttemptId
$store = 'PersistentStore'
$active = 'ActiveStore'
$remoteAddresses = @(
    '0.0.0.0/2'
    '64.0.0.0/3'
    '96.0.0.0/4'
    '112.0.0.0/5'
    '120.0.0.0/6'
    '124.0.0.0/7'
    '126.0.0.0/8'
    '128.0.0.0/1'
    '::/128'
)
function Get-PPIPv6Prefix {
    param([int]$Exponent, [int]$PrefixLength)
    $raw = [System.Numerics.BigInteger]::Pow(2, $Exponent).ToByteArray()
    $bytes = [byte[]]::new(16)
    $count = [Math]::Min($raw.Length, 16)
    for ($i = 0; $i -lt $count; $i++) {
        $bytes[15 - $i] = $raw[$i]
    }
    return ([System.Net.IPAddress]::new($bytes).ToString() + '/' + [string]$PrefixLength)
}
for ($i = 1; $i -le 126; $i++) {
    $remoteAddresses += (Get-PPIPv6Prefix -Exponent $i -PrefixLength (128 - $i))
}
$remoteAddresses += '8000::/1'
function ConvertTo-PPBigInt {
    param([byte[]]$Bytes)
    $little = [byte[]]::new($Bytes.Length + 1)
    for ($i = 0; $i -lt $Bytes.Length; $i++) {
        $little[$i] = $Bytes[$Bytes.Length - 1 - $i]
    }
    return [System.Numerics.BigInteger]::new($little)
}
function Get-PPIntervals {
    param($Text)
    $value = ([string]$Text).Trim()
    if ([string]::IsNullOrWhiteSpace($value)) { throw 'address' }
    if ($value -ieq 'Any') { throw 'address_any' }
    if ($value -match '^(.+)-(.+)$') {
        $left = [System.Net.IPAddress]::Parse($matches[1])
        $right = [System.Net.IPAddress]::Parse($matches[2])
        if ($left.AddressFamily -ne $right.AddressFamily) { throw 'address' }
        $family = 'IPv4'
        if ($left.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetworkV6) { $family = 'IPv6' }
        $start = ConvertTo-PPBigInt ($left.GetAddressBytes())
        $end = ConvertTo-PPBigInt ($right.GetAddressBytes())
        if ($start -gt $end) { throw 'address' }
        return @([pscustomobject]@{Family=$family;Start=$start;End=$end})
    }
    $parts = $value.Split('/')
    if ($parts.Count -gt 2) { throw 'address' }
    $ip = [System.Net.IPAddress]::Parse($parts[0])
    $max = 32
    $family = 'IPv4'
    if ($ip.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetworkV6) {
        $max = 128; $family = 'IPv6'
    }
    if ($parts.Count -eq 2) {
        $prefix = 0
        if (-not [int]::TryParse($parts[1], [ref]$prefix)) {
            if ($family -ne 'IPv4' -or $parts[1] -notmatch '^(0|[1-9][0-9]{0,2})(\.(0|[1-9][0-9]{0,2})){3}$') { throw 'address' }
            $mb = [System.Net.IPAddress]::Parse($parts[1]).GetAddressBytes()
            $bits=0; $zero=$false
            foreach ($b in $mb) { for ($k=7; $k -ge 0; $k--) { if (($b -shr $k) -band 1) { if ($zero) { throw 'address' }; $bits++ } else { $zero=$true } } }
            $ib = $ip.GetAddressBytes()
            for ($i=0; $i -lt 4; $i++) { if ($ib[$i] -band (-bnot $mb[$i]) -band 255) { throw 'address' } }
            $prefix = $bits
        }
    } else {
        $prefix = $max
    }
    if ($prefix -lt 0 -or $prefix -gt $max) { throw 'address' }
    $start = ConvertTo-PPBigInt ($ip.GetAddressBytes())
    $size = [System.Numerics.BigInteger]::Pow(2, $max - $prefix)
    $start = $start - ($start % $size)
    $end = $start + $size - 1
    return @([pscustomobject]@{Family=$family;Start=$start;End=$end})
}
function Get-PPMergedSet {
    param($Values)
    $items = @()
    foreach ($value in $Values) { $items += @(Get-PPIntervals $value) }
    if ($items.Count -eq 0) { throw 'address' }
    $result = @()
    foreach ($family in @('IPv4', 'IPv6')) {
        $list = @($items | Where-Object { $_.Family -eq $family } | Sort-Object Start)
        if ($list.Count -eq 0) { continue }
        $current = $list[0]
        for ($i = 1; $i -lt $list.Count; $i++) {
            $next = $list[$i]
            if ($next.Start -le ($current.End + 1)) {
                if ($next.End -gt $current.End) { $current.End = $next.End }
            } else {
                $result += ($family + ':' + $current.Start.ToString() + '-' + $current.End.ToString())
                $current = $next
            }
        }
        $result += ($family + ':' + $current.Start.ToString() + '-' + $current.End.ToString())
    }
    return @($result)
}
function Test-PPRecoveryRule {
    param($Rule)
    try {
        if ([string]$Rule.Name -ne $ruleName -or
            [string]$Rule.DisplayName -ne $displayName -or
            [string]$Rule.Description -ne $description -or
            [string]$Rule.Direction -ne 'Inbound' -or
            [string]$Rule.Action -ne 'Block' -or
            [string]$Rule.Enabled -ne 'True' -or
            [string]$Rule.Profile -ne 'Any') { return $false }
        $portFilter = @(Get-NetFirewallPortFilter -AssociatedNetFirewallRule $Rule -ErrorAction Stop)
        if ($portFilter.Count -ne 1) { return $false }
        $protocol = [string]$portFilter[0].Protocol
        if ($protocol -ne 'UDP' -and $protocol -ne '17') { return $false }
        if ((@($portFilter[0].LocalPort | ForEach-Object { [string]$_ }) -join ',') -ne '37016') { return $false }
        if ((@($portFilter[0].RemotePort | ForEach-Object { [string]$_ }) -join ',') -ne 'Any') { return $false }
        $app = @(Get-NetFirewallApplicationFilter -AssociatedNetFirewallRule $Rule -ErrorAction Stop)
        if ($app.Count -ne 1 -or [string]$app[0].Program -ne 'Any') { return $false }
        $svc = @(Get-NetFirewallServiceFilter -AssociatedNetFirewallRule $Rule -ErrorAction Stop)
        if ($svc.Count -ne 1 -or [string]$svc[0].Service -ne 'Any') { return $false }
        $addr = @(Get-NetFirewallAddressFilter -AssociatedNetFirewallRule $Rule -ErrorAction Stop)
        if ($addr.Count -ne 1) { return $false }
        if ((@($addr[0].LocalAddress | ForEach-Object { [string]$_ }) -join ',') -ne 'Any') { return $false }
        $expected = @(Get-PPMergedSet $remoteAddresses)
        $actual = @(Get-PPMergedSet @($addr[0].RemoteAddress))
        if ($expected.Count -ne $actual.Count) { return $false }
        if (@(Compare-Object -ReferenceObject $expected -DifferenceObject $actual).Count -ne 0) { return $false }
        $iface = @(Get-NetFirewallInterfaceFilter -AssociatedNetFirewallRule $Rule -ErrorAction Stop)
        if ($iface.Count -ne 1 -or [string]$iface[0].InterfaceAlias -ne 'Any') { return $false }
        $type = @(Get-NetFirewallInterfaceTypeFilter -AssociatedNetFirewallRule $Rule -ErrorAction Stop)
        if ($type.Count -ne 1 -or [string]$type[0].InterfaceType -ne 'Any') { return $false }
        return $true
    } catch {
        return $false
    }
}
try {
    $allPersistent = @(Get-NetFirewallRule -PolicyStore $store -ErrorAction Stop)
    $allActive = @(Get-NetFirewallRule -PolicyStore $active -ErrorAction Stop)
} catch {
    Write-Output 'RECOVERY_RESULT=query_failed'
    return
}
$persistent = @($allPersistent | Where-Object { [string]$_.Name -eq $ruleName })
if ($persistent.Count -ne 1) {
    Write-Output 'RECOVERY_RESULT=persistent_not_unique'
    return
}
if (-not (Test-PPRecoveryRule $persistent[0])) {
    Write-Output 'RECOVERY_RESULT=rule_mismatch'
    return
}
if (-not $applyRecovery) {
    Write-Output 'RECOVERY_RESULT=read_only_verified'
    return
}
try {
    Remove-NetFirewallRule -PolicyStore $store -Name $ruleName -ErrorAction Stop
} catch {
    Write-Output 'RECOVERY_RESULT=remove_failed'
    return
}
try {
    $leftP = @(Get-NetFirewallRule -PolicyStore $store -ErrorAction Stop | Where-Object { [string]$_.Name -eq $ruleName })
    $leftA = @(Get-NetFirewallRule -PolicyStore $active -ErrorAction Stop | Where-Object { [string]$_.Name -eq $ruleName })
} catch {
    Write-Output 'RECOVERY_RESULT=residue_unknown'
    return
}
if ($leftP.Count -eq 0 -and $leftA.Count -eq 0) {
    Write-Output 'RECOVERY_RESULT=no_residue'
} else {
    Write-Output 'RECOVERY_RESULT=residue'
}
```

说明：恢复块逐字保持原锁定内容；它先验证编号格式和 `ATTEMPTED` 记录，再只读核验精确身份/归属、持久对象唯一性、端口与地址合并集合；默认 `RECOVERY_RESULT=read_only_verified` 仅说明一条持久对象通过归属/形状检查，**不能证明双存储为零或 ActiveStore 无残留**（默认只读分支只统计 PersistentStore；0 条和多条同为 `persistent_not_unique`）。不得使用 `-Apply` 验证清理；只有显式传入 `-Apply` 且全部核验通过时才按精确名称删除；不按 DisplayName 通配删除，不把 ActiveStore 副本作为归属依据。若 `RECOVERY_RESULT` 不是 `no_residue`，保留对象并报告，不重试、不改用通配删除。独立只读审计判定另见 `docs/firewall_v2_integration_review.md` 与 `tests/test_firewall_readonly_audit.py`，不接入本恢复块，也不得把其快照提示视为删除许可或隔离证明。

## 限制

- 本方案不启动游戏或专服，不验证实际连接、监听范围、防火墙生效后的真实流量或隔离。
- 规则存在期间不等待信箱或用户输入；创建、核验、清理在同一本机流程完成。
- 60 秒是协作式上限，不能抢占阻塞的 cmdlet 或覆盖进程强制终止；强制终止按恢复步骤处理。
- 不修改默认策略、已有规则、出站规则或接口；只新增并删除本次唯一命名对象。
- 首次真实验证的自动清理因旧解析器不识别 IPv4 点分掩码而失败（返回 22，规则仍在）；随后以一次性提权脚本按精确名称、owner 标记、基本字段及两存储显示名前缀唯一性核对后删除并复核双存储为空。该人工清理未执行恢复块的完整地址集合形状校验，与恢复块默认只读返回 `rule_mismatch` 不等价；恢复块 `-Apply` 在执行前须经 Codex 审查，不得直接重试。
- 本稿为 v2 集成候选审查稿，未授权执行；R-004-40 hold 保留；不得提权、重试、恢复、改规则、启动游戏/专服、部署、采集或训练。任何真实操作须先经 Codex 审核本候选、锁定新提交与主正文 SHA256/启动版本，并由用户另行确认与 UAC；每次仅运行一次，不重试、不使用通配删除。

## 后续最小步骤（当前仅离线审查，真实操作暂停）

1. 提交候选审查稿并记录提交号、各块规范化方法与 SHA256、长度、静态差异/AST 与 Windows 隔离内存桩回归结果，交 Codex 审核。
2. Codex 审核并锁定候选提交、主正文 SHA256、显式 v2 启动版本及执行构造；在此之前不得执行、不得解除 R-004-40 hold。
3. 如未来另行授权真实验证：用户在场确认 UAC，仅运行一次并只回传固定输出/脱敏摘要；异常按精确恢复步骤处理，`-Apply` 前须经审查；不重试、不使用通配删除。
4. 只读审计独立：由授权、用户在场的提权只读流程按同次记录与双存储精确名称计数快照复核并交 Codex 审核，不把旧恢复块或提示字符串当作双存储无残留证明。
