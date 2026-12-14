# UDP 37016 临时外部入站阻止方案（待 Codex 审核，未执行）

- 状态：**离线草案，未执行**。不触发 UAC，不修改防火墙，不启动游戏或专服。
- 用途：仅供 Codex 审核；通过后须另发正式执行指令。
- 范围：仅创建、核验、清理一条本次新增的入站 Block 规则；不修改已有规则、默认策略、出站或接口。
- 非目标：不验证网络可达性，不启动游戏/专服，不读取真实日志，不执行端口探测。

## 创建前：窗口外留存恢复标识

在普通权限窗口先运行以下一步，记录输出的 32 位小写十六进制 token；不要把 token 生成放进提权窗口：

```powershell
$ownerToken = [guid]::NewGuid().ToString('N')
Write-Output "OWNER_TOKEN=$ownerToken"
```

将 `<OWNER_TOKEN>` 替换为主方案和恢复方案中的 token。主方案先验证 `^[0-9a-f]{32}$` 再创建规则，并输出 `CREATE_STARTED` 以确认是否进入创建尝试。没有记录 token 或未确认创建尝试时，不得运行恢复删除。

## 地址覆盖

远程源地址使用显式 CIDR 列表，不使用 `Any`：

- IPv4：8 个 CIDR，覆盖 `0.0.0.0/1` 中除 `127.0.0.0/8` 外的部分，以及 `128.0.0.0/1`；显式排除整个 `127.0.0.0/8`。
- IPv6：`::/128`、从 `::2/127` 到 `4000::/2` 的 126 个前缀，以及 `8000::/1`；共 128 个 CIDR，覆盖除 `::1` 外的全部 IPv6 地址。
- 地址条目总数固定为 **136**。创建前核对数量、不含 `Any`/回环；创建后把实际 RemoteAddress 按 IPv4/IPv6 规范化集合比较，任何未知表示（范围、主机名、`Any` 等）都拒绝。
- Windows Firewall 对单条规则地址条目上限、IPv6 CIDR 的规范化表示未在本机离线核实；若创建失败或实际集合不一致，中止并清理。

## 策略存储与不确定性

- 计划在 `PersistentStore` 创建，`ActiveStore` 只读核验；不假定 `ActiveStore` 可写。
- `PersistentStore` 是否可写、规则何时出现在 `ActiveStore`、GPO/第三方策略是否覆盖，均**未在本机离线验证**。预检或创建后核验失败即中止。
- 清理归属只以 `PersistentStore` 中唯一、精确名称、owner 标记和全部规则属性一致的持久对象为准；`ActiveStore` 副本不能证明持久对象归属，其缺失（0 条）不阻止清理已核实的持久对象，但其查询失败或残留必须报告为未知/残留。
- 不使用 `netsh` 文本解析作为成功依据；以结构化 `Get-NetFirewall*` 返回值为准。
- 所有规则查询使用全量查询后按精确名称/前缀筛选，不使用 `-Name` 查找的“未找到”异常，也不使用 `SilentlyContinue`；查询失败与确切无匹配严格区分，查询失败时预检中止、复核记未知。

## 主方案

```powershell
$ErrorActionPreference = 'Stop'
$store = 'PersistentStore'
$active = 'ActiveStore'
$port = 37016
$ownerToken = '<OWNER_TOKEN>'
if ($ownerToken -notmatch '^[0-9a-f]{32}$') {
    Write-Output 'CREATE_STARTED=false'
    Write-Output 'PLAN_RESULT=aborted'
    Write-Output 'PLAN_REASON=invalid_owner_token'
    Write-Output 'CLEANUP_STATUS=not_run'
    Write-Output 'RESIDUE=unknown'
    return
}
$ruleName = 'ProjectPilot.TempBlock.37016.' + $ownerToken
$displayName = 'Project Pilot temporary 37016 inbound block ' + $ownerToken
$description = 'ProjectPilot.TempBlock.37016; owner=' + $ownerToken
$deadline = [DateTime]::UtcNow.AddSeconds(60)
$planResult = 'failed'
$reason = 'none'
$cleanup = 'not_run'
$residue = 'unknown'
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
function ConvertTo-PPNetwork {
    param($Text)
    $value = ([string]$Text).Trim()
    if ([string]::IsNullOrWhiteSpace($value)) { throw 'address' }
    if ($value -ieq 'Any') { throw 'address_any' }
    $parts = $value.Split('/')
    if ($parts.Count -gt 2) { throw 'address' }
    $ip = [System.Net.IPAddress]::Parse($parts[0])
    $max = 32
    if ($ip.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetworkV6) { $max = 128 }
    if ($parts.Count -eq 2) {
        $prefix = 0
        if (-not [int]::TryParse($parts[1], [ref]$prefix)) { throw 'address' }
    } else {
        $prefix = $max
    }
    if ($prefix -lt 0 -or $prefix -gt $max) { throw 'address' }
    $bytes = $ip.GetAddressBytes()
    $full = [int][math]::Floor($prefix / 8)
    $rem = $prefix % 8
    for ($j = 0; $j -lt $bytes.Length; $j++) {
        if ($j -lt $full) { continue }
        elseif ($j -eq $full -and $rem -gt 0) {
            $mask = (0xFF -shl (8 - $rem)) -band 0xFF
            $bytes[$j] = $bytes[$j] -band $mask
        } else {
            $bytes[$j] = 0
        }
    }
    return ([System.Net.IPAddress]::new($bytes).ToString().ToLowerInvariant() + '/' + [string]$prefix)
}
function Get-PPRemoteSet {
    param($Values)
    return @($Values | ForEach-Object { ConvertTo-PPNetwork $_ } | Sort-Object -Unique)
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
        $expected = @(Get-PPRemoteSet $remoteAddresses)
        $actual = @(Get-PPRemoteSet @($addr[0].RemoteAddress))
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
Write-Output "OWNER_TOKEN=$ownerToken"
Write-Output "RULE_NAME=$ruleName"
try {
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
        if ([string]$profile.Enabled -ne 'True') {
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
        $createStarted = $true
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
        $allPersistent = @(Get-PPAllRules $store)
        $allActive = @(Get-PPAllRules $active)
    } catch {
        $cleanup = 'cleanup_query_failed'; $residue = 'unknown'
        $allPersistent = $null
    }
    if ($null -ne $allPersistent) {
        try {
            $persistent = @($allPersistent | Where-Object { [string]$_.Name -eq $ruleName })
            $effective = @($allActive | Where-Object { [string]$_.Name -eq $ruleName })
            if (-not $createStarted) {
                if (($persistent.Count + $effective.Count) -eq 0) {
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
                try {
                    $leftP = @(Get-PPRuleRows $store)
                    $leftA = @(Get-PPRuleRows $active)
                } catch {
                    $cleanup = 'residue_query_failed'; $residue = 'unknown'
                    $leftP = $null
                }
                if ($null -ne $leftP) {
                    if ($leftP.Count -eq 0 -and $leftA.Count -eq 0) {
                        $cleanup = 'ok'; $residue = 'false'
                    } else {
                        $cleanup = 'residue'; $residue = 'true'
                    }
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
Write-Output "CREATE_STARTED=$createStarted"
Write-Output "PLAN_RESULT=$planResult"
Write-Output "PLAN_REASON=$reason"
Write-Output "CLEANUP_STATUS=$cleanup"
Write-Output "RESIDUE=$residue"
```

## 固定输出

只输出 `OWNER_TOKEN`、`RULE_NAME`、`CREATE_STARTED`、`PLAN_RESULT`、`PLAN_REASON`、`CLEANUP_STATUS`、`RESIDUE`。不输出地址、规则原文、用户路径或异常原文。

可能的结果码：

- `ok`：创建、两存储核验、清理、无残留均通过。
- `aborted`：预检/创建/核验中止；`PLAN_REASON` 为固定码（如 `port_in_use`、`name_conflict`、`residue_found`、`policy_unavailable`、`rule_query_failed`、`store_mismatch`、`rule_mismatch`、`effective_rule_mismatch`、`timeout`、`create_failed`、`invalid_owner_token`）。
- `cleanup_failed`：操作失败或清理/复核失败；`CLEANUP_STATUS`/`RESIDUE` 说明。
- `CLEANUP_STATUS=not_created`：预检中止且发现既有对象，本次未进入创建，不删除。
- `CLEANUP_STATUS=persistent_missing`/`persistent_duplicate`/`persistent_mismatch`：持久对象缺失、重复或属性/归属不一致，不删除。
- `CLEANUP_STATUS=cleanup_query_failed`/`residue_query_failed`：查询失败，不能报告无残留。
- `RESIDUE=true/unknown`：清理后仍有对象或无法确认；必须人工按精确恢复步骤处理。

## 强制终止后的精确恢复

`finally` 不能覆盖进程被强制终止、断电或终端崩溃；60 秒是协作式超时，不保证在阻塞调用或强制退出时自动清理。恢复必须使用创建前在提权窗口外记录并核验格式的 `<OWNER_TOKEN>`，并由它派生名称。仅当 `CREATE_STARTED=true` 时才运行删除；若未确认创建尝试，只做只读查询。

```powershell
$ErrorActionPreference = 'Stop'
$ownerToken = '<OWNER_TOKEN>'
if ($ownerToken -notmatch '^[0-9a-f]{32}$') {
    Write-Output 'RECOVERY_RESULT=invalid_token'
    return
}
$ruleName = 'ProjectPilot.TempBlock.37016.' + $ownerToken
$displayName = 'Project Pilot temporary 37016 inbound block ' + $ownerToken
$description = 'ProjectPilot.TempBlock.37016; owner=' + $ownerToken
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
function ConvertTo-PPNetwork {
    param($Text)
    $value = ([string]$Text).Trim()
    if ([string]::IsNullOrWhiteSpace($value)) { throw 'address' }
    if ($value -ieq 'Any') { throw 'address_any' }
    $parts = $value.Split('/')
    if ($parts.Count -gt 2) { throw 'address' }
    $ip = [System.Net.IPAddress]::Parse($parts[0])
    $max = 32
    if ($ip.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetworkV6) { $max = 128 }
    if ($parts.Count -eq 2) {
        $prefix = 0
        if (-not [int]::TryParse($parts[1], [ref]$prefix)) { throw 'address' }
    } else {
        $prefix = $max
    }
    if ($prefix -lt 0 -or $prefix -gt $max) { throw 'address' }
    $bytes = $ip.GetAddressBytes()
    $full = [int][math]::Floor($prefix / 8)
    $rem = $prefix % 8
    for ($j = 0; $j -lt $bytes.Length; $j++) {
        if ($j -lt $full) { continue }
        elseif ($j -eq $full -and $rem -gt 0) {
            $mask = (0xFF -shl (8 - $rem)) -band 0xFF
            $bytes[$j] = $bytes[$j] -band $mask
        } else {
            $bytes[$j] = 0
        }
    }
    return ([System.Net.IPAddress]::new($bytes).ToString().ToLowerInvariant() + '/' + [string]$prefix)
}
function Get-PPRemoteSet {
    param($Values)
    return @($Values | ForEach-Object { ConvertTo-PPNetwork $_ } | Sort-Object -Unique)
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
        $expected = @(Get-PPRemoteSet $remoteAddresses)
        $actual = @(Get-PPRemoteSet @($addr[0].RemoteAddress))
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

说明：恢复块只核验精确身份/归属、持久对象唯一性、端口与地址过滤条件后按精确名称删除；不按 DisplayName 通配删除，不把 ActiveStore 副本作为归属依据。若 `RECOVERY_RESULT` 不是 `no_residue`，保留对象并报告，不重试、不改用通配删除。

## 限制

- 本方案不启动游戏或专服，不验证实际连接、监听范围、防火墙生效后的真实流量或隔离。
- 规则存在期间不等待信箱或用户输入；创建、核验、清理在同一本机流程完成。
- 60 秒是协作式上限，不能抢占阻塞的 cmdlet 或覆盖进程强制终止；强制终止按恢复步骤处理。
- 不修改默认策略、已有规则、出站规则或接口；只新增并删除本次唯一命名对象。
- 需要 Codex 另发执行指令和用户本人确认 UAC；本轮不执行。

## 后续最小步骤

1. Codex 审核地址列表、策略存储假设、清理与恢复逻辑。
2. 审核通过后另发正式执行指令，指定本文件版本。
3. 在普通权限窗口生成并记录 token；执行前由用户本人确认 UAC；仅运行一次。
4. 只回传固定输出和脱敏摘要；异常按精确恢复步骤处理。
5. 若无法确认规则归属、查询失败或两存储残留，停止并报告，不重试、不使用通配删除。
