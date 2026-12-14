# Windows 防火墙只读查询草案（待 Codex 审核）

- 状态：**草案，未执行**。本文件不构成执行授权。
- 用途：供 Codex 审核后，由单独派发的执行指令决定是否运行。
- 形式：Markdown 代码块；不生成 `.ps1` 或其他可执行脚本。
- 范围：本机 Windows 自带结构化只读查询，输出仅含脱敏分类、计数和缺口。
- 非目标：不启动进程、不提升权限、不写文件、不下载、不做动态求值、不修改策略、不探测网络。

## 查询草案

```powershell
# Project Pilot firewall read-only query draft.
# No writes, elevation, downloads, dynamic evaluation, or policy changes.

# BEGIN PURE CLASSIFIERS
function ConvertTo-PPText {
    param($Value)
    if ($null -eq $Value) { return '' }
    if ($Value -is [array]) { return (($Value | ForEach-Object { [string]$_ }) -join ',') }
    return [string]$Value
}
function Get-PPProgram {
    param($Program)
    $text = (ConvertTo-PPText $Program).Trim()
    if ([string]::IsNullOrWhiteSpace($text)) { return 'Unknown' }
    if ($text -ieq 'Any') { return 'Any' }
    $name = [IO.Path]::GetFileName($text)
    if ($name -ieq 'NorthstarLauncher.exe' -or $name -ieq 'Titanfall2.exe' -or $name -ieq 'r2ds.exe') { return 'Server' }
    return 'Other'
}
function Get-PPService {
    param($Service)
    $text = (ConvertTo-PPText $Service).Trim()
    if ([string]::IsNullOrWhiteSpace($text)) { return 'Unknown' }
    if ($text -ieq 'Any') { return 'Any' }
    return 'Specific'
}
function Get-PPProtocol {
    param($Protocol)
    $text = (ConvertTo-PPText $Protocol).Trim()
    if ([string]::IsNullOrWhiteSpace($text)) { return 'Unknown' }
    if ($text -ieq 'Any') { return 'Any' }
    if ($text -ieq 'UDP' -or $text -eq '17') { return 'UDP' }
    return 'Other'
}
function Get-PPPort {
    param($LocalPort)
    $text = (ConvertTo-PPText $LocalPort).Trim()
    if ([string]::IsNullOrWhiteSpace($text)) { return 'Unknown' }
    $tokens = @($text -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    if ($tokens.Count -eq 0) { return 'Unknown' }
    if ($tokens -contains 'Any' -or $tokens -contains '*') { return 'Any' }
    $match = $false; $other = $false; $unknown = $false
    foreach ($token in $tokens) {
        if ($token -match '^([0-9]+)-([0-9]+)$') {
            if ([int]$matches[1] -le 37016 -and 37016 -le [int]$matches[2]) { $match = $true } else { $other = $true }
        } elseif ($token -match '^[0-9]+$') {
            if ([int]$token -eq 37016) { $match = $true } else { $other = $true }
        } else { $unknown = $true }
    }
    if ($unknown) { return 'Unknown' }
    if ($match) { return 'Match' }
    if ($other) { return 'Other' }
    return 'Unknown'
}
function Get-PPProfile {
    param($RuleProfile, $ActiveProfiles)
    $text = (ConvertTo-PPText $RuleProfile).Trim()
    if ([string]::IsNullOrWhiteSpace($text)) { return 'Unknown' }
    if ($text -ieq 'Any') { return 'Applies' }
    $tokens = @($text -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    if ($tokens.Count -eq 0) { return 'Unknown' }
    $active = @($ActiveProfiles | ForEach-Object { (ConvertTo-PPText $_).Trim() } | Where-Object { $_ })
    if ($active.Count -eq 0) { return 'Unknown' }
    $known = @('Domain', 'Private', 'Public')
    foreach ($token in $tokens) { if ($known -notcontains $token) { return 'Unknown' } }
    foreach ($token in $tokens) { if ($active -contains $token) { return 'Applies' } }
    return 'Not'
}
function Get-PPAddress {
    param($Address)
    $text = (ConvertTo-PPText $Address).Trim()
    if ([string]::IsNullOrWhiteSpace($text)) { return 'Unknown' }
    $tokens = @($text -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    if ($tokens.Count -eq 0) { return 'Unknown' }
    if ($tokens -contains 'Any') { return 'Any' }
    if ($tokens.Count -eq 1 -and $tokens[0] -ieq 'LocalSubnet') { return 'LocalSubnet' }
    return 'Scoped'
}
function Get-PPInterface {
    param($Alias, $Type)
    $aliasText = (ConvertTo-PPText $Alias).Trim()
    $typeText = (ConvertTo-PPText $Type).Trim()
    if ([string]::IsNullOrWhiteSpace($aliasText) -or [string]::IsNullOrWhiteSpace($typeText)) { return 'Unknown' }
    if ($aliasText -ieq 'Any' -and $typeText -ieq 'Any') { return 'Any' }
    return 'Specific'
}
function Get-PPMatch {
    param($ProgramClass, $ServiceClass, $ProtocolClass, $PortClass, $ProfileClass, $RemoteClass, $LocalClass, $InterfaceClass, $Status)
    if ($Status -ne 'OK') { return 'Unknown' }
    if ($ProgramClass -eq 'Other' -or $ProtocolClass -eq 'Other' -or $PortClass -eq 'Other' -or $ProfileClass -eq 'Not') { return 'NotRelevant' }
    if ($ProgramClass -eq 'Unknown' -or $ServiceClass -eq 'Unknown' -or $ProtocolClass -eq 'Unknown' -or $PortClass -eq 'Unknown' -or $ProfileClass -eq 'Unknown' -or $RemoteClass -eq 'Unknown' -or $LocalClass -eq 'Unknown' -or $InterfaceClass -eq 'Unknown') { return 'Unknown' }
    $protocolOk = ($ProtocolClass -eq 'Any' -or $ProtocolClass -eq 'UDP')
    $portOk = ($PortClass -eq 'Any' -or $PortClass -eq 'Match')
    if ($ProgramClass -eq 'Server' -and $ServiceClass -eq 'Any' -and $protocolOk -and $portOk -and $ProfileClass -eq 'Applies') {
        if ($RemoteClass -eq 'Any' -and $LocalClass -eq 'Any' -and $InterfaceClass -eq 'Any') { return 'Definite' }
        return 'Possible'
    }
    if ($ProgramClass -eq 'Any' -and $ServiceClass -eq 'Any' -and $protocolOk -and $portOk -and $ProfileClass -eq 'Applies') { return 'Possible' }
    return 'Unknown'
}
# END PURE CLASSIFIERS

# BEGIN READ-ONLY QUERY
function Add-PPGap {
    param($Summary, $Text)
    if (-not ($Summary.gaps -contains $Text)) { $Summary.gaps += $Text }
}
function Add-PPCount {
    param($Table, $Key)
    $Table[$Key] = [int]$Table[$Key] + 1
}
function Add-PPClass {
    param($Summary, $Group, $Class)
    $suffix = ($Class -creplace '([a-z])([A-Z])', '$1_$2').ToLower()
    Add-PPCount $Summary.coverage ($Group + '_' + $suffix)
}

$summary = [ordered]@{
    query_ok = $false
    active_profiles = @()
    profiles = @()
    enabled_inbound_rules = 0
    primary_status = [ordered]@{ ok = 0; other = 0 }
    allow = [ordered]@{ definite = 0; possible = 0; unknown = 0; not_relevant = 0 }
    block = [ordered]@{ definite = 0; possible = 0; unknown = 0; not_relevant = 0 }
    coverage = @{}
    gaps = @()
    notes = @(
        'Policy candidates only; not proof of reachability.'
        'Disabled inbound rules are excluded.'
        'Missing fields are Unknown, not Any.'
    )
}

$queryOk = $true
try {
    $profileRows = @(Get-NetFirewallProfile -PolicyStore ActiveStore -ErrorAction Stop)
    foreach ($row in $profileRows) {
        $summary.profiles += [ordered]@{
            name = (ConvertTo-PPText $row.Name)
            enabled = [bool]$row.Enabled
            default_inbound = (ConvertTo-PPText $row.DefaultInboundAction)
        }
    }
} catch { $queryOk = $false; Add-PPGap $summary 'firewall_profile_query_failed' }

$active = @()
try {
    $active = @(Get-NetConnectionProfile -ErrorAction Stop | ForEach-Object {
        $category = ConvertTo-PPText $_.NetworkCategory
        if ($category -eq 'DomainAuthenticated') { 'Domain' } else { $category }
    } | Where-Object { $_ } | Select-Object -Unique)
    $summary.active_profiles = @($active)
    if ($active.Count -eq 0) { Add-PPGap $summary 'active_profile_unknown' }
} catch { Add-PPGap $summary 'active_profile_query_failed' }

try {
    $rules = @(Get-NetFirewallRule -PolicyStore ActiveStore -Direction Inbound -Enabled True -ErrorAction Stop)
    $summary.enabled_inbound_rules = $rules.Count
    foreach ($rule in $rules) {
        $app = $null; $svc = $null; $port = $null; $addr = $null; $iface = $null; $ifaceType = $null
        try { $app = Get-NetFirewallApplicationFilter -AssociatedNetFirewallRule $rule -ErrorAction Stop } catch { Add-PPGap $summary 'application_filter_query_failed' }
        try { $svc = Get-NetFirewallServiceFilter -AssociatedNetFirewallRule $rule -ErrorAction Stop } catch { Add-PPGap $summary 'service_filter_query_failed' }
        try { $port = Get-NetFirewallPortFilter -AssociatedNetFirewallRule $rule -ErrorAction Stop } catch { Add-PPGap $summary 'port_filter_query_failed' }
        try { $addr = Get-NetFirewallAddressFilter -AssociatedNetFirewallRule $rule -ErrorAction Stop } catch { Add-PPGap $summary 'address_filter_query_failed' }
        try { $iface = Get-NetFirewallInterfaceFilter -AssociatedNetFirewallRule $rule -ErrorAction Stop } catch { Add-PPGap $summary 'interface_filter_query_failed' }
        try { $ifaceType = Get-NetFirewallInterfaceTypeFilter -AssociatedNetFirewallRule $rule -ErrorAction Stop } catch { Add-PPGap $summary 'interface_type_filter_query_failed' }

        $programClass = Get-PPProgram $app.Program
        $serviceClass = Get-PPService $svc.Service
        $protocolClass = Get-PPProtocol $port.Protocol
        $portClass = Get-PPPort $port.LocalPort
        $profileClass = Get-PPProfile $rule.Profile $active
        $remoteClass = Get-PPAddress $addr.RemoteAddress
        $localClass = Get-PPAddress $addr.LocalAddress
        $interfaceClass = Get-PPInterface $iface.InterfaceAlias $ifaceType.InterfaceType
        $status = (ConvertTo-PPText $rule.PrimaryStatus).Trim()

        if ($status -eq 'OK') { Add-PPCount $summary.primary_status 'ok' }
        else { Add-PPCount $summary.primary_status 'other'; Add-PPGap $summary 'rule_status_not_ok' }

        Add-PPClass $summary 'program' $programClass
        Add-PPClass $summary 'service' $serviceClass
        Add-PPClass $summary 'protocol' $protocolClass
        Add-PPClass $summary 'port' $portClass
        Add-PPClass $summary 'profile' $profileClass
        Add-PPClass $summary 'remote' $remoteClass
        Add-PPClass $summary 'local' $localClass
        Add-PPClass $summary 'interface' $interfaceClass

        $matchClass = Get-PPMatch $programClass $serviceClass $protocolClass $portClass $profileClass $remoteClass $localClass $interfaceClass $status
        $action = (ConvertTo-PPText $rule.Action).Trim()
        if ($action -eq 'Allow' -or $action -eq 'Block') {
            $bucket = if ($action -eq 'Allow') { $summary.allow } else { $summary.block }
            switch ($matchClass) {
                'Definite' { Add-PPCount $bucket 'definite' }
                'Possible' { Add-PPCount $bucket 'possible' }
                'Unknown' { Add-PPCount $bucket 'unknown' }
                default { Add-PPCount $bucket 'not_relevant' }
            }
        } else { Add-PPGap $summary 'unknown_rule_action' }
    }
} catch { $queryOk = $false; Add-PPGap $summary 'rule_query_failed' }

$summary.query_ok = $queryOk
$summary | ConvertTo-Json -Depth 6
# END READ-ONLY QUERY
```

## 分类口径

| 字段 | 取值 | 含义 |
| --- | --- | --- |
| 程序 | `Server` / `Any` / `Other` / `Unknown` | 仅三个已知专服可执行文件名归为 `Server`；缺失或空值为 `Unknown`。 |
| 服务 | `Any` / `Specific` / `Unknown` | 具体服务不自动等同于专服程序。 |
| 协议 | `UDP` / `Any` / `Other` / `Unknown` | 数字 `17` 视为 UDP；缺失不按任意协议处理。 |
| 端口 | `Match` / `Any` / `Other` / `Unknown` | 支持单值、逗号多值、闭区间；范围包含 37016 才算 `Match`；未知记号归 `Unknown`。 |
| 配置文件 | `Applies` / `Not` / `Unknown` | 任一活动配置匹配即 `Applies`；活动配置未知则为 `Unknown`。 |
| 远程/本地地址 | `Any` / `LocalSubnet` / `Scoped` / `Unknown` | 具体地址或范围只标 `Scoped`，不回显值。 |
| 接口 | `Any` / `Specific` / `Unknown` | 别名和类型都明确为 `Any` 才算 `Any`。 |
| 规则匹配 | `Definite` / `Possible` / `Unknown` / `NotRelevant` | `Definite` 仅用于程序明确为专服、服务/协议/端口/配置文件满足且地址/接口均无限制的规则；`Any` 程序规则最多 `Possible`。 |

## 输出与隐私

- 只输出：活动配置文件类别、各配置文件启用状态与默认入站行为、入站已启用规则总数、允许/阻止规则的四类计数、覆盖分类计数、缺口列表、固定说明。
- `coverage` 只列出实际出现的分类键；未出现的键视为 0。
- 不输出：规则名称、规则显示名、程序路径、服务名、地址、接口别名、主机名、账号、GUID、原始过滤器对象或错误原文。
- 缺口使用固定代码，例如 `application_filter_query_failed`，不附带异常文本或路径。
- `notes` 明确说明：计数只是策略候选，不是回环或网络可达性证明；已禁用规则未纳入。

## 长度与语法检查

- 使用本地 PowerShell 语法解析器对代码块做纯文本解析，不执行查询。
- 测算代码块字符数、UTF-16/base64 后的字符数，以及假设使用 `-NoProfile -EncodedCommand` 时的完整命令行长度。
- 本轮实测：代码块 10,217 字符；base64 27,248 字符；完整 `-NoProfile -EncodedCommand` 参数 27,275 字符，距 32,767 上限约 5,492 字符；普通 `-Command` 形式 10,237 字符。
- 语法解析错误 0；不以本次静态检查宣称管理员查询可用。

## 限制

1. 仅覆盖 ActiveStore 中已启用的入站规则；已禁用规则和其他策略存储不在范围内。
2. 规则计数只表示“可能覆盖 UDP 37016 的策略候选”，不能证明端口实际开放、仅回环或历史可达。
3. 过滤器查询失败、字段缺失或生效状态非 `OK` 时一律归为 `Unknown`，不会自动当作 `Any`。
4. 关联过滤器缺失可能表示“无限制”，也可能表示查询失败；本草案保守地保留 `Unknown`，不据此推断为 `Any`。
5. 无法从策略计数判断 NAT、路由器、代理、游戏进程实际绑定地址或运行状态。
6. 结果不解除任务 004 的部署/启动暂停。

## 后续最小步骤

1. Codex 审核本草案、分类口径、长度和测试结果。
2. 如审核通过，由 Codex 单独派发一次正式执行指令，并指定审核版本。
3. 执行前先排除重复尝试；仅在用户本人确认对应 UAC 时，运行一次受限查询。
4. 用户只回传脱敏 JSON 汇总；原始规则、路径和地址不进入仓库或信箱。
5. 若取消、失败、权限不足或状态不明，立即停止，不重试，也不启用备用提权方式。
