# UDP 37016 临时外部入站阻止方案（待 Codex 审核，未执行）

- 状态：**离线草案，未执行**。不触发 UAC，不修改防火墙，不启动游戏或专服。
- 用途：仅供 Codex 审核；通过后须另发正式执行指令。
- 范围：仅创建、核验、清理一条本次新增的入站 Block 规则；不修改已有规则、默认策略、出站或接口。
- 非目标：不验证网络可达性，不启动游戏/专服，不读取真实日志，不执行端口探测。

## 地址覆盖

远程源地址使用显式 CIDR 列表，不使用 `Any`：

- IPv4：8 个 CIDR，覆盖 `0.0.0.0/1` 中除 `127.0.0.0/8` 外的部分，以及 `128.0.0.0/1`；因此显式排除整个 `127.0.0.0/8`。
- IPv6：`::/128`、从 `::2/127` 到 `4000::/2` 的 126 个前缀，以及 `8000::/1`；共 128 个 CIDR，覆盖除 `::1` 外的全部 IPv6 地址。
- `::1` 和 IPv4 回环不进入 RemoteAddress；本地回环不在阻止列表内。
- 地址条目总数固定为 **136**；创建前检查数量，创建后核对实际 RemoteAddress 集合。
- Windows Firewall 对单条规则地址条目上限、IPv6 CIDR 的规范化表示未在本机离线核实；若创建失败或实际集合不一致，中止并清理，不猜测定价或改用 `Any`。

## 策略存储与不确定性

- 计划在 `PersistentStore` 创建，`ActiveStore` 只读核验；不假定 `ActiveStore` 可写。
- `PersistentStore` 是否可写、规则何时出现在 `ActiveStore`、GPO/第三方策略是否覆盖，均**未在本机离线验证**。预检或创建后核验失败即中止。
- 不使用 `netsh` 文本解析作为成功依据；以结构化 `Get-NetFirewall*` 返回值为准。
- 若策略存储或地址表示与预期不符，停止并清理本次新增对象，不尝试其他存储或绕过方式。

## 主方案

```powershell
$ErrorActionPreference = 'Stop'
$store = 'PersistentStore'
$active = 'ActiveStore'
$port = 37016
$ownerToken = [guid]::NewGuid().ToString('N')
$ruleName = 'ProjectPilot.TempBlock.37016.' + $ownerToken
$displayName = 'Project Pilot temporary 37016 inbound block ' + $ownerToken
$description = 'ProjectPilot.TempBlock.37016; owner=' + $ownerToken
$deadline = [DateTime]::UtcNow.AddSeconds(60)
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
    $bytes = New-Object byte[] 16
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

function Assert-PPDeadline {
    if ([DateTime]::UtcNow -gt $deadline) { throw 'timeout' }
}
function Get-PPRuleRows {
    param($PolicyStore)
    return @(Get-NetFirewallRule -PolicyStore $PolicyStore -Name $ruleName -ErrorAction SilentlyContinue)
}
function Test-PPRuleShape {
    param($Rule)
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
    $actual = @($addr[0].RemoteAddress | ForEach-Object { ([string]$_).ToLowerInvariant() } | Sort-Object -Unique)
    $expected = @($remoteAddresses | ForEach-Object { $_.ToLowerInvariant() } | Sort-Object -Unique)
    if ($actual.Count -ne $expected.Count) { return $false }
    if (@(Compare-Object -ReferenceObject $expected -DifferenceObject $actual).Count -ne 0) { return $false }
    $iface = @(Get-NetFirewallInterfaceFilter -AssociatedNetFirewallRule $Rule -ErrorAction Stop)
    if ($iface.Count -ne 1 -or [string]$iface[0].InterfaceAlias -ne 'Any') { return $false }
    $type = @(Get-NetFirewallInterfaceTypeFilter -AssociatedNetFirewallRule $Rule -ErrorAction Stop)
    if ($type.Count -ne 1 -or [string]$type[0].InterfaceType -ne 'Any') { return $false }
    return $true
}

$planResult = 'failed'
$reason = 'none'
$cleanup = 'not_run'
$residue = 'unknown'
$createStarted = $false
Write-Output "OWNER_TOKEN=$ownerToken"
Write-Output "RULE_NAME=$ruleName"

try {
    try {
        $udp = @(Get-NetUDPEndpoint -LocalPort $port -ErrorAction Stop)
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
        if ([string]$profile.Enabled -ne 'True') {
            $reason = 'policy_unavailable'; throw 'abort'
        }
    }
    foreach ($policyStore in @($store, $active)) {
        $existing = @(Get-NetFirewallRule -PolicyStore $policyStore -Name $ruleName -ErrorAction SilentlyContinue)
        if ($existing.Count -ne 0) { $reason = 'name_conflict'; throw 'abort' }
    }
    $old = @(Get-NetFirewallRule -PolicyStore $store -DisplayName 'Project Pilot temporary 37016 inbound block*' -ErrorAction SilentlyContinue)
    if ($old.Count -ne 0) { $reason = 'residue_found'; throw 'abort' }
    Assert-PPDeadline

    try {
        $createStarted = $true
        $created = New-NetFirewallRule -PolicyStore $store -Name $ruleName -DisplayName $displayName -Description $description -Direction Inbound -Action Block -Protocol UDP -LocalPort $port -RemoteAddress $remoteAddresses -Profile Any -Enabled True -ErrorAction Stop
    } catch {
        $reason = 'create_failed'; throw 'abort'
    }
    Assert-PPDeadline
    $persistent = @(Get-PPRuleRows $store)
    $effective = @(Get-PPRuleRows $active)
    if ($persistent.Count -ne 1 -or $effective.Count -ne 1) {
        $reason = 'store_mismatch'; throw 'abort'
    }
    if (-not (Test-PPRuleShape $persistent[0])) {
        $reason = 'rule_mismatch'; throw 'abort'
    }
    if (-not (Test-PPRuleShape $effective[0])) {
        $reason = 'effective_rule_mismatch'; throw 'abort'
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
    try {
        $persistent = @(Get-PPRuleRows $store)
        $effective = @(Get-PPRuleRows $active)
        $all = @($persistent) + @($effective)
        $owned = @($all | Where-Object {
            $null -ne $_ -and [string]$_.Name -eq $ruleName -and
            [string]$_.DisplayName -eq $displayName -and
            [string]$_.Description -eq $description
        })
        if ($all.Count -eq 0) {
            $cleanup = 'nothing_to_remove'; $residue = 'false'
        } elseif (-not $createStarted) {
            $cleanup = 'not_created'; $residue = 'unknown'
        } elseif ($owned.Count -eq 0) {
            $cleanup = 'owner_mismatch'; $residue = 'unknown'
        } else {
            Remove-NetFirewallRule -PolicyStore $store -Name $ruleName -ErrorAction Stop
            for ($i = 0; $i -lt 10; $i++) {
                $persistent = @(Get-PPRuleRows $store)
                $effective = @(Get-PPRuleRows $active)
                if ($persistent.Count -eq 0 -and $effective.Count -eq 0) { break }
                Start-Sleep -Milliseconds 500
            }
            if ($persistent.Count -eq 0 -and $effective.Count -eq 0) {
                $cleanup = 'ok'; $residue = 'false'
            } else {
                $cleanup = 'residue'; $residue = 'true'
            }
        }
    } catch {
        $cleanup = 'cleanup_failed'; $residue = 'unknown'
    }
}
if ($planResult -eq 'ok' -and $cleanup -notin @('ok', 'nothing_to_remove')) {
    $planResult = 'cleanup_failed'
}
Write-Output "PLAN_RESULT=$planResult"
Write-Output "PLAN_REASON=$reason"
Write-Output "CLEANUP_STATUS=$cleanup"
Write-Output "RESIDUE=$residue"
```

## 固定输出

只输出 `OWNER_TOKEN`、`RULE_NAME`、`PLAN_RESULT`、`PLAN_REASON`、`CLEANUP_STATUS`、`RESIDUE`。不输出地址、规则原文、用户路径或异常原文。

可能的结果码：

- `ok`：创建、两存储核验、清理、无残留均通过。
- `aborted`：预检/创建/核验中止；`PLAN_REASON` 为 `port_in_use`、`name_conflict`、`residue_found`、`policy_unavailable`、`address_list_invalid`、`store_mismatch`、`rule_mismatch`、`effective_rule_mismatch`、`timeout`、`create_failed` 等固定码。
- `cleanup_failed`：操作失败或清理/复核失败；`CLEANUP_STATUS`/`RESIDUE` 说明。
- `CLEANUP_STATUS=not_created`：预检中止且发现既有对象，本次未进入创建，不删除。
- `CLEANUP_STATUS=owner_mismatch`：发现同名但归属标记不符，不删除。
- `RESIDUE=true/unknown`：清理后仍有对象或无法确认；必须人工按精确恢复步骤处理。

## 强制终止后的精确恢复

`finally` 不能覆盖进程被强制终止、断电或终端崩溃。若主方案没有输出最终状态：

1. 使用创建前输出的 `OWNER_TOKEN`/`RULE_NAME`。
2. 只按精确名称查询 `PersistentStore` 和 `ActiveStore`。
3. 仅当 `Name`、`DisplayName`、`Description` 与记录完全一致时，按精确名称删除 PersistentStore 中的对象；不按通配、DisplayName 或模糊匹配删除。
4. 删除后复核两个存储均无该名称。
5. 若归属标记不符或无法确认，保留对象并报告，不自行删除。

```powershell
$ruleName = 'ProjectPilot.TempBlock.37016.<OWNER_TOKEN>'
$displayName = 'Project Pilot temporary 37016 inbound block <OWNER_TOKEN>'
$description = 'ProjectPilot.TempBlock.37016; owner=<OWNER_TOKEN>'
$rows = @()
foreach ($s in @('PersistentStore', 'ActiveStore')) {
    $rows += @(Get-NetFirewallRule -PolicyStore $s -Name $ruleName -ErrorAction SilentlyContinue)
}
$owned = @($rows | Where-Object {
    $null -ne $_ -and [string]$_.Name -eq $ruleName -and
    [string]$_.DisplayName -eq $displayName -and
    [string]$_.Description -eq $description
})
if ($rows.Count -gt 0 -and $owned.Count -eq 0) {
    Write-Output 'RECOVERY_RESULT=owner_mismatch'
} elseif ($owned.Count -gt 0) {
    Remove-NetFirewallRule -PolicyStore 'PersistentStore' -Name $ruleName -ErrorAction Stop
    Start-Sleep -Milliseconds 1000
}
$left = @()
foreach ($s in @('PersistentStore', 'ActiveStore')) {
    $left += @(Get-NetFirewallRule -PolicyStore $s -Name $ruleName -ErrorAction SilentlyContinue)
}
if ($left.Count -eq 0) { Write-Output 'RECOVERY_RESULT=no_residue' }
else { Write-Output 'RECOVERY_RESULT=residue_unknown' }
```

## 限制

- 本方案不启动游戏或专服，不验证实际连接、监听范围、防火墙生效后的真实流量或隔离。
- 规则存在期间不等待信箱或用户输入；创建、核验、清理在同一本机流程完成。
- 规则存在时间上限 60 秒；超时也进入 finally 清理。
- 不修改默认策略、已有规则、出站规则或接口；只新增并删除本次唯一命名对象。
- 需要 Codex 另发执行指令和用户本人确认 UAC；本轮不执行。

## 后续最小步骤

1. Codex 审核地址列表、策略存储假设、清理与恢复逻辑。
2. 审核通过后另发正式执行指令，指定本文件版本。
3. 执行前由用户本人确认 UAC；仅运行一次。
4. 只回传固定输出和脱敏摘要；异常按精确恢复步骤处理。
5. 若无法确认规则归属或两存储残留，停止并报告，不重试、不使用通配删除。
