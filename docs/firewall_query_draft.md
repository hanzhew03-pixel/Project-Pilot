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
function To-PPText { param($v) if($null -eq $v){return ''}; if($v -is [array]){return (($v|ForEach-Object{[string]$_}) -join ',')}; return [string]$v }
function Get-PPOn { param($v) $t=(To-PPText $v).Trim(); if($t -ieq 'True' -or $t -eq '1'){'Enabled'}elseif($t -ieq 'False' -or $t -eq '0'){'Disabled'}else{'Unknown'} }
function Get-PPStat { param($p,$e) if((To-PPText $p).Trim() -ieq 'OK' -and (To-PPText $e).Trim() -ieq 'Full'){'ActiveCandidate'}else{'Unknown'} }
function Get-PPName { param($n) $t=(To-PPText $n).Trim(); if($t -ieq 'DomainAuthenticated'){'Domain'}elseif($t -ieq 'Domain' -or $t -ieq 'Private' -or $t -ieq 'Public'){$t}else{'Unknown'} }
function Get-PPProg { param($p) $t=(To-PPText $p).Trim(); if([string]::IsNullOrWhiteSpace($t)){'Unknown'}elseif($t -ieq 'Any'){'Any'}else{$n=[IO.Path]::GetFileName($t); if($n -ieq 'NorthstarLauncher.exe' -or $n -ieq 'Titanfall2.exe' -or $n -ieq 'r2ds.exe'){'Candidate'}else{'Other'}} }
function Get-PPSvc { param($s) $t=(To-PPText $s).Trim(); if([string]::IsNullOrWhiteSpace($t)){'Unknown'}elseif($t -ieq 'Any'){'Any'}else{'Specific'} }
function Get-PPProto { param($p) $t=(To-PPText $p).Trim(); if([string]::IsNullOrWhiteSpace($t)){'Unknown'}elseif($t -ieq 'Any'){'Any'}elseif($t -ieq 'UDP' -or $t -eq '17'){'UDP'}elseif($t -ieq 'TCP' -or $t -eq '6' -or $t -ieq 'ICMPv4' -or $t -eq '1' -or $t -ieq 'ICMPv6' -or $t -eq '58'){'Other'}else{'Unknown'} }
function Get-PPPort { param($v)
    $t=(To-PPText $v).Trim(); if([string]::IsNullOrWhiteSpace($t)){return 'Unknown'}
    $tokens=@($t -split ','|ForEach-Object{$_.Trim()}|Where-Object{$_}); if($tokens.Count -eq 0){return 'Unknown'}
    if($tokens -contains 'Any' -or $tokens -contains '*'){return 'Any'}
    $match=$false; $other=$false; $unknown=$false
    foreach($token in $tokens){
        if($token -match '^([0-9]+)-([0-9]+)$'){
            $lo=[int]$matches[1]; $hi=[int]$matches[2]
            if($lo -gt $hi -or $hi -gt 65535){$unknown=$true}elseif($lo -le 37016 -and 37016 -le $hi){$match=$true}else{$other=$true}
        }elseif($token -match '^[0-9]+$'){
            $n=[int]$token; if($n -gt 65535){$unknown=$true}elseif($n -eq 37016){$match=$true}else{$other=$true}
        }else{$unknown=$true}
    }
    if($unknown){'Unknown'}elseif($match){'Match'}elseif($other){'Other'}else{'Unknown'}
}
function Get-PPRPort { param($v)
    $t=(To-PPText $v).Trim(); if([string]::IsNullOrWhiteSpace($t)){return 'Unknown'}
    $tokens=@($t -split ','|ForEach-Object{$_.Trim()}|Where-Object{$_}); if($tokens.Count -eq 0){return 'Unknown'}
    if($tokens -contains 'Any' -or $tokens -contains '*'){return 'Any'}
    foreach($token in $tokens){
        if($token -match '^([0-9]+)-([0-9]+)$'){if([int]$matches[1] -gt [int]$matches[2] -or [int]$matches[2] -gt 65535){return 'Unknown'}}
        elseif($token -match '^[0-9]+$'){if([int]$token -gt 65535){return 'Unknown'}}
        else{return 'Unknown'}
    }
    'Restricted'
}
function Get-PPProf { param($p,$a)
    $t=(To-PPText $p).Trim(); if([string]::IsNullOrWhiteSpace($t)){return 'Unknown'}
    $active=@($a|ForEach-Object{(To-PPText $_).Trim()}|Where-Object{$_}); if($active.Count -eq 0){return 'Unknown'}
    if($t -ieq 'Any'){return 'Applies'}
    $tokens=@($t -split ','|ForEach-Object{$_.Trim()}|Where-Object{$_}); if($tokens.Count -eq 0){return 'Unknown'}
    $known=@('Domain','Private','Public')
    foreach($token in $tokens){if($known -notcontains $token){return 'Unknown'}}
    foreach($token in $tokens){if($active -contains $token){return 'Applies'}}
    if($active -contains 'Unknown'){return 'Unknown'}
    'Not'
}
function Get-PPAddr { param($v)
    $t=(To-PPText $v).Trim(); if([string]::IsNullOrWhiteSpace($t)){return 'Unknown'}
    $tokens=@($t -split ','|ForEach-Object{$_.Trim()}|Where-Object{$_}); if($tokens.Count -eq 0){return 'Unknown'}
    if($tokens -contains 'Any'){return 'Any'}
    if($tokens -contains '*'){return 'Unknown'}
    if($tokens.Count -eq 1 -and $tokens[0] -ieq 'LocalSubnet'){return 'LocalSubnet'}
    'Scoped'
}
function Get-PPIface { param($a,$t) $x=(To-PPText $a).Trim(); $y=(To-PPText $t).Trim(); if([string]::IsNullOrWhiteSpace($x) -or [string]::IsNullOrWhiteSpace($y)){'Unknown'}elseif($x -ieq 'Any' -and $y -ieq 'Any'){'Any'}else{'Specific'} }
function Get-PPMatch { param($on,$stat,$prog,$svc,$proto,$port,$rport,$prof,$remote,$local,$iface)
    if($on -eq 'Disabled' -or $prog -eq 'Other' -or $proto -eq 'Other' -or $port -eq 'Other' -or $prof -eq 'Not'){return 'NotRelevant'}
    if($on -ne 'Enabled' -or $stat -ne 'ActiveCandidate' -or $prog -eq 'Unknown' -or $svc -eq 'Unknown' -or $proto -eq 'Unknown' -or $port -eq 'Unknown' -or $rport -eq 'Unknown' -or $prof -eq 'Unknown' -or $remote -eq 'Unknown' -or $local -eq 'Unknown' -or $iface -eq 'Unknown'){return 'Unknown'}
    if($svc -ne 'Any' -or $prof -ne 'Applies'){return 'Unknown'}
    if(($proto -eq 'UDP' -or $proto -eq 'Any') -and ($port -eq 'Match' -or $port -eq 'Any') -and ($prog -eq 'Candidate' -or $prog -eq 'Any')){'Possible'}else{'Unknown'}
}
# END PURE CLASSIFIERS

# BEGIN READ-ONLY QUERY
function Add-PPGap { param($s,$t) if(-not ($s.gaps -contains $t)){$s.gaps += $t} }
function Add-PPCount { param($t,$k) $t[$k]=[int]$t[$k]+1 }
function Get-PPSingle {
    param($rows,$label,$s,[ref]$complete)
    $items=@($rows|Where-Object{$null -ne $_})
    if($items.Count -eq 1){return $items[0]}
    if($items.Count -eq 0){Add-PPGap $s ($label+'_filter_missing')}else{Add-PPGap $s ($label+'_filter_multiple')}
    $complete.Value=$false; return $null
}
$summary=[ordered]@{
    query_ok=$false; query_state='incomplete'; active_profiles=@(); profiles=@()
    enabled_inbound_rules=0
    allow=[ordered]@{possible=0;unknown=0;not_relevant=0}
    block=[ordered]@{possible=0;unknown=0;not_relevant=0}
    gaps=@(); notes=@('Candidates only; not reachability.')
}
$complete=$true; $failure=$null
try {
    $profileRows=@(Get-NetFirewallProfile -PolicyStore ActiveStore -ErrorAction Stop)
    if($profileRows.Count -eq 0){$failure='profile_query_empty'; throw}
    foreach($row in $profileRows){
        $name=Get-PPName $row.Name; $on=Get-PPOn $row.Enabled; $def=(To-PPText $row.DefaultInboundAction).Trim()
        if($def -notin @('Allow','Block')){$def='Unknown'}
        if($name -eq 'Unknown' -or $on -eq 'Unknown' -or $def -eq 'Unknown'){$complete=$false; Add-PPGap $summary 'profile_field_unknown'}
        $summary.profiles += [ordered]@{name=$name;enabled=$on;default_inbound=$def}
    }
    $activeRaw=@(Get-NetConnectionProfile -ErrorAction Stop)
    if($activeRaw.Count -eq 0){$failure='active_profile_empty'; throw}
    $active=@()
    foreach($conn in $activeRaw){$cat=Get-PPName $conn.NetworkCategory; if($cat -eq 'Unknown'){$complete=$false; Add-PPGap $summary 'active_profile_unknown_category'}; $active += $cat}
    $active=@($active|Select-Object -Unique); $summary.active_profiles=@($active)
    $rules=@(Get-NetFirewallRule -PolicyStore ActiveStore -Direction Inbound -Enabled True -ErrorAction Stop)
    $summary.enabled_inbound_rules=$rules.Count
    foreach($rule in $rules){
        $on=Get-PPOn $rule.Enabled; $stat=Get-PPStat $rule.PrimaryStatus $rule.EnforcementStatus
        $appRows=@(); $svcRows=@(); $portRows=@(); $addrRows=@(); $ifaceRows=@(); $typeRows=@()
        try{$appRows=@(Get-NetFirewallApplicationFilter -AssociatedNetFirewallRule $rule -ErrorAction Stop)}catch{$failure='filter_query_failed'; throw}
        try{$svcRows=@(Get-NetFirewallServiceFilter -AssociatedNetFirewallRule $rule -ErrorAction Stop)}catch{$failure='filter_query_failed'; throw}
        try{$portRows=@(Get-NetFirewallPortFilter -AssociatedNetFirewallRule $rule -ErrorAction Stop)}catch{$failure='filter_query_failed'; throw}
        try{$addrRows=@(Get-NetFirewallAddressFilter -AssociatedNetFirewallRule $rule -ErrorAction Stop)}catch{$failure='filter_query_failed'; throw}
        try{$ifaceRows=@(Get-NetFirewallInterfaceFilter -AssociatedNetFirewallRule $rule -ErrorAction Stop)}catch{$failure='filter_query_failed'; throw}
        try{$typeRows=@(Get-NetFirewallInterfaceTypeFilter -AssociatedNetFirewallRule $rule -ErrorAction Stop)}catch{$failure='filter_query_failed'; throw}
        $app=Get-PPSingle $appRows 'application' $summary ([ref]$complete)
        $svc=Get-PPSingle $svcRows 'service' $summary ([ref]$complete)
        $port=Get-PPSingle $portRows 'port' $summary ([ref]$complete)
        $addr=Get-PPSingle $addrRows 'address' $summary ([ref]$complete)
        $iface=Get-PPSingle $ifaceRows 'interface' $summary ([ref]$complete)
        $type=Get-PPSingle $typeRows 'interface_type' $summary ([ref]$complete)
        $prog=Get-PPProg $app.Program; $service=Get-PPSvc $svc.Service; $proto=Get-PPProto $port.Protocol
        $localPort=Get-PPPort $port.LocalPort; $remotePort=Get-PPRPort $port.RemotePort
        $prof=Get-PPProf $rule.Profile $active; $remote=Get-PPAddr $addr.RemoteAddress; $local=Get-PPAddr $addr.LocalAddress
        $ifaceClass=Get-PPIface $iface.InterfaceAlias $type.InterfaceType
        $match=Get-PPMatch $on $stat $prog $service $proto $localPort $remotePort $prof $remote $local $ifaceClass
        if($match -eq 'Unknown'){$complete=$false; Add-PPGap $summary 'rule_field_unknown'}
        $action=(To-PPText $rule.Action).Trim()
        if($action -eq 'Allow' -or $action -eq 'Block'){
            $bucket=if($action -eq 'Allow'){$summary.allow}else{$summary.block}
            switch($match){'Possible'{Add-PPCount $bucket 'possible'};'Unknown'{Add-PPCount $bucket 'unknown'};default{Add-PPCount $bucket 'not_relevant'}}
        }else{$complete=$false; Add-PPGap $summary 'unknown_rule_action'}
    }
}catch{if(-not $failure){$failure='unexpected_query_failure'}}
if($failure){
    [ordered]@{query_ok=$false;query_state='failed';failure=$failure;notes=@('Query stopped; no rule counts emitted.')}|ConvertTo-Json -Depth 4
    return
}
$summary.query_ok=$complete; if($complete){$summary.query_state='ok'}
$summary|ConvertTo-Json -Depth 6
# END READ-ONLY QUERY
```

## 分类口径

| 字段 | 取值 | 含义 |
| --- | --- | --- |
| 启用状态 | `Enabled` / `Disabled` / `Unknown` | 显式映射 `True/False/1/0`；缺失、`NotConfigured` 或无法识别均为 `Unknown`。 |
| 规则状态 | `ActiveCandidate` / `Unknown` | 仅 `PrimaryStatus=OK` 且 `EnforcementStatus=Full` 为候选；其余为未知。 |
| 程序 | `Candidate` / `Any` / `Other` / `Unknown` | 仅文件名命中三个已知专服名称记为 `Candidate`；完整应用身份未核实，最多 `Possible`。 |
| 服务 | `Any` / `Specific` / `Unknown` | 具体服务不自动等同于专服程序。 |
| 协议 | `UDP` / `Any` / `Other` / `Unknown` | 数字 `17` 为 UDP；已识别的 TCP/ICMP 为 `Other`；无法识别为 `Unknown`，不直接排除。 |
| 本地端口 | `Match` / `Any` / `Other` / `Unknown` | 支持单值、逗号多值、闭区间；反向、越界或未知记号均为 `Unknown`。 |
| 远端端口 | `Any` / `Restricted` / `Unknown` | `Any` 为无限制；有效限制为 `Restricted`；缺失、反向或越界为 `Unknown`。 |
| 配置文件 | `Applies` / `Not` / `Unknown` | 活动配置为空时即使规则为 `Any` 也返回 `Unknown`；活动配置含未知类别时非匹配为 `Unknown`。 |
| 地址 | `Any` / `LocalSubnet` / `Scoped` / `Unknown` | 具体地址或范围只标 `Scoped`，不回显值。 |
| 接口 | `Any` / `Specific` / `Unknown` | 别名和类型都明确为 `Any` 才算 `Any`。 |
| 匹配 | `Possible` / `Unknown` / `NotRelevant` | 不再有 `Definite`；明确排除才记 `NotRelevant`，其余候选最多 `Possible`。 |

## 输出与隐私

- 只输出：活动配置类别白名单、配置文件名/启用状态/默认入站动作白名单、入站已启用规则总数、允许/阻止规则的 `Possible/Unknown/NotRelevant` 计数、缺口列表、固定说明。
- 不输出：规则名称、规则显示名、程序路径、服务名、地址、接口别名、主机名、账号、GUID、原始过滤器对象或错误原文。
- 配置类别只输出 `Domain/Private/Public/Unknown`；默认入站动作只输出 `Allow/Block/Unknown`；拒绝回显任意原文。
- 缺口使用固定代码，例如 `application_filter_missing`，不附带异常文本或路径。
- `query_state` 为 `ok`、`incomplete`、`failed`；只有完整成功才 `query_ok=true`。
- 查询异常会停止并只输出固定脱敏失败摘要，不输出部分计数，也不逐条重试。

## 长度与语法检查

- 使用本地 PowerShell 语法解析器对代码块做纯文本解析，不执行查询。
- 代码块 10,147 字符（LF）；按 CRLF 计算 10,280 字符。
- UTF-16/base64 后 27,416 字符；完整 `-NoProfile -EncodedCommand` 参数 27,443 字符，距 32,767 上限约 5,324 字符。
- 普通 `-NoProfile -Command` 形式 10,167 字符。
- PowerShell 语法解析错误 0；解析过程未执行查询。
- 程序路径、规则名和地址是运行时查询结果，不作为命令行参数传入；上述长度已计代码块中的引号与 CRLF 换行。
- 不以本次静态检查宣称管理员查询可用。

## 限制

1. 草案未执行；当前活动配置、默认行为和实际规则仍未获得。
2. 仅覆盖 ActiveStore 中已启用的入站规则；已禁用规则和其他策略存储不在范围内。
3. 程序只按文件名识别，未核实完整应用身份、签名或实际进程；地址、接口、安全/用户限制也未完全核实，因此只输出 `Possible`，不输出 `Definite`。
4. 规则计数只表示“可能覆盖 UDP 37016 的策略候选”，不能证明端口实际开放、仅回环、局域网可达或历史可达。
5. 过滤器缺失、多重结果、字段缺失或状态未知时不会当成单个完整过滤器；汇总会标为 `incomplete`，该规则记 `Unknown`。
6. 查询异常时只输出固定失败摘要；不继续逐条查询或重试。
7. 无法从策略计数判断 NAT、路由器、代理、游戏进程实际绑定地址或运行状态。
8. 结果不解除任务 004 的部署/启动暂停。

## 关于“仅确认 UAC 后自动取得结果”

在当前约束下（不含启动器、不提权、不写文件），**普通权限端无法自动取得管理员进程的输出**：

- 查询必须在用户本人打开或确认的管理员 PowerShell 窗口中运行；结果留在该窗口。
- 用户至少需要手动复制脱敏 JSON 并回传，不能只点一次 UAC 就自动落盘或回传。
- 若要求“仅确认 UAC，普通权限端自动取得结果”，需要另行授权启动器/输出捕获/临时文件方案；本轮不提供，也不以任何方式绕过该限制。

## 后续最小步骤

1. Codex 审核本草案、分类口径、长度和测试结果。
2. 如审核通过，由 Codex 单独派发一次正式执行指令，并指定审核版本。
3. 执行前先排除重复尝试；仅在用户本人确认对应 UAC 时，运行一次受限查询。
4. 用户手动复制脱敏 JSON 汇总；原始规则、路径和地址不进入仓库或信箱。
5. 若取消、失败、权限不足或状态不明，立即停止，不重试，也不启用备用提权方式。
