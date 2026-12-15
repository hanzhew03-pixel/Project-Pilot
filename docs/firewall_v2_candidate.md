# Phase 2 临时规则诊断 v2 候选

仅供离线审查。以下纯函数不访问系统、不启动进程、不操作规则。原锁定方案保持不变。

子端只在本次尝试身份与规则名已经核对、清理流程已结束后调用。输入为创建标志布尔值和四个内部字符串。22 包括未知和清理风险。121 表示创建前中止，122 表示生效未确认，123 表示创建开始后的其他中止。三个中止码均要求无残留报告，均不得视为成功。

父端须从已锁定版本及本次进程的等候结果取得上下文，不能从返回码猜测版本。只输出阶段提示，不还原七字段，不证明真实清理或隔离。旧版 21 保留原意。v2 不产生 21，收到时按版本不符处理。不得使用旧版只认识 20/21/22 的启动映射处理 v2。

```powershell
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
```

## 接入条件

必须先在 Windows PowerShell 5.1 以无害桩验证，再审核完整候选差异、启动版本及哈希、受保护审计记录的读取与异常恢复方案。不得改变 Full 判据、原有归属检查和清理条件。未知结果停止，不重试。R-004-40 仍暂停。
