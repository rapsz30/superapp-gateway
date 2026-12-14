<#
.SYNOPSIS
  Menghitung ringkasan hasil uji S1-clean dari data mentah di gateway/tests/v2/smoke-s1-clean/.

.DESCRIPTION
  Membaca berkas JSON mentah per run (s1a, s1b, s1c, r1..rN), termasuk run yang ditandai not_calm
  (tidak membuang data apa pun). Menghitung median dan rentang [min, max] p50 dan p95 per jalur,
  serta selisih berpasangan per repetisi (gateway - direct dari blok rotasi yang sama) beserta
  median dan rentangnya. Tidak mencantumkan label lulus atau gagal.
#>
param(
    [string]$DataDir = ''
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8

$scriptDir = $PSScriptRoot
$repoRoot = (Resolve-Path (Join-Path $scriptDir '..\..\..\..')).Path
if (-not $DataDir) {
    $DataDir = Join-Path $repoRoot 'gateway\tests\v2\smoke-s1-clean'
}
if (-not (Test-Path $DataDir)) {
    throw "Direktori data mentah tidak ditemukan: $DataDir"
}

function Get-Median([double[]]$Values) {
    if (-not $Values -or $Values.Count -eq 0) { return $null }
    $sorted = @($Values | Sort-Object)
    $n = $sorted.Count
    if ($n % 2 -eq 1) { return [double]$sorted[[int](($n - 1) / 2)] }
    return ([double]$sorted[$n / 2 - 1] + [double]$sorted[$n / 2]) / 2.0
}

function Get-RangeObj([double[]]$Values) {
    if (-not $Values -or $Values.Count -eq 0) { return $null }
    $m = $Values | Measure-Object -Minimum -Maximum
    return [ordered]@{
        min = [math]::Round([double]$m.Minimum, 2)
        max = [math]::Round([double]$m.Maximum, 2)
    }
}

function Get-K6MetricValue($MetricsObj, [string]$MetricName, [string]$PropName, [double]$DefaultVal = 0.0) {
    if ($null -eq $MetricsObj) { return $DefaultVal }
    $mProp = $MetricsObj.PSObject.Properties[$MetricName]
    if (-not $mProp -or $null -eq $mProp.Value) { return $DefaultVal }
    $valObj = $mProp.Value
    if ($valObj.PSObject.Properties['values'] -and $null -ne $valObj.values) { $valObj = $valObj.values }
    $p = $valObj.PSObject.Properties[$PropName]
    if (-not $p -or $null -eq $p.Value) { return $DefaultVal }
    return [double]$p.Value
}

function CsvEscape([string]$Value) {
    if ($null -eq $Value) { return '""' }
    return "`"$($Value.Replace('"', '""'))`""
}

$scenarios = @('s1a-healthz-100rps', 's1b-gw-tracks-100rps', 's1c-direct-tracks-100rps')
$allRunsByScenario = @{}
$firstMeta = $null

foreach ($sc in $scenarios) {
    $files = @(Get-ChildItem -Path $DataDir -Filter "$sc-r*.json" -File | Where-Object { $_.Name -match "^$([regex]::Escape($sc))-r\d+\.json$" })
    $parsedList = New-Object System.Collections.Generic.List[object]
    foreach ($f in $files) {
        $j = Get-Content $f.FullName -Raw | ConvertFrom-Json
        if ($null -eq $firstMeta -and $j.PSObject.Properties['metadata']) {
            $firstMeta = $j.metadata
        }
        $m = $j.metrics
        $p50 = Get-K6MetricValue $m 'main_duration' 'p(50)'
        if ($p50 -eq 0) { $p50 = Get-K6MetricValue $m 'main_duration' 'med' }
        $p95 = Get-K6MetricValue $m 'main_duration' 'p(95)'
        $p99 = Get-K6MetricValue $m 'main_duration' 'p(99)'
        $avg = Get-K6MetricValue $m 'main_duration' 'avg'
        $reqs = [int](Get-K6MetricValue $m 'main_reqs' 'count')
        $errRate = Get-K6MetricValue $m 'main_failed' 'value'
        if ($errRate -eq 0) { $errRate = Get-K6MetricValue $m 'main_failed' 'rate' }
        $dropped = [int](Get-K6MetricValue $m 'dropped_iterations' 'count')

        $rep = if ($j.PSObject.Properties['protocol'] -and $null -ne $j.protocol.repeat) {
            [int]$j.protocol.repeat
        }
        elseif ($f.Name -match '-r(\d+)\.json$') {
            [int]$Matches[1]
        }
        else { 0 }

        $notCalm = if ($j.PSObject.Properties['not_calm']) { [bool]$j.not_calm } else { $false }
        $rotOrder = if ($j.PSObject.Properties['protocol'] -and $j.protocol.PSObject.Properties['rotation_order']) {
            @($j.protocol.rotation_order)
        } else { @() }
        $rotIdx = if ($j.PSObject.Properties['protocol'] -and $j.protocol.PSObject.Properties['rotation_index']) {
            [int]$j.protocol.rotation_index
        } else { $null }

        $parsedList.Add([pscustomobject]@{
            file            = $f.Name
            scenario        = $sc
            repeat          = $rep
            rotation_index  = $rotIdx
            rotation_order  = $rotOrder
            not_calm        = $notCalm
            reqs            = $reqs
            p50_ms          = [math]::Round($p50, 4)
            p95_ms          = [math]::Round($p95, 4)
            p99_ms          = [math]::Round($p99, 4)
            avg_ms          = [math]::Round($avg, 4)
            err_rate_pct    = [math]::Round($errRate * 100.0, 4)
            dropped         = $dropped
        })
    }
    $allRunsByScenario[$sc] = @($parsedList.ToArray() | Sort-Object repeat)
}

$scenarioSummaries = New-Object System.Collections.Generic.List[object]
foreach ($sc in $scenarios) {
    $runs = @($allRunsByScenario[$sc])
    $p50Vals = @($runs | ForEach-Object { [double]$_.p50_ms })
    $p95Vals = @($runs | ForEach-Object { [double]$_.p95_ms })
    $notCalmCount = @($runs | Where-Object { $_.not_calm }).Count

    $p50Med = Get-Median $p50Vals
    $p95Med = Get-Median $p95Vals

    $scenarioSummaries.Add([pscustomobject]@{
        scenario       = $sc
        repeats        = $runs.Count
        not_calm_count = $notCalmCount
        p50_median_ms  = if ($null -ne $p50Med) { [math]::Round($p50Med, 2) } else { $null }
        p50_range_ms   = Get-RangeObj $p50Vals
        p95_median_ms  = if ($null -ne $p95Med) { [math]::Round($p95Med, 2) } else { $null }
        p95_range_ms   = Get-RangeObj $p95Vals
        runs           = $runs
    })
}

# Selisih berpasangan per repetisi (gateway dikurangi direct dari blok rotasi yang sama)
$gwByRep = @{}
foreach ($r in $allRunsByScenario['s1b-gw-tracks-100rps']) { $gwByRep[$r.repeat] = $r }
$dirByRep = @{}
foreach ($r in $allRunsByScenario['s1c-direct-tracks-100rps']) { $dirByRep[$r.repeat] = $r }

$commonRepeats = @($gwByRep.Keys | Where-Object { $dirByRep.ContainsKey($_) } | Sort-Object)
$pairedList = New-Object System.Collections.Generic.List[object]
$deltaP50Vals = New-Object System.Collections.Generic.List[double]
$deltaP95Vals = New-Object System.Collections.Generic.List[double]

foreach ($rep in $commonRepeats) {
    $gw = $gwByRep[$rep]
    $dr = $dirByRep[$rep]
    $d50 = [math]::Round([double]$gw.p50_ms - [double]$dr.p50_ms, 4)
    $d95 = [math]::Round([double]$gw.p95_ms - [double]$dr.p95_ms, 4)
    $deltaP50Vals.Add($d50)
    $deltaP95Vals.Add($d95)
    $pairedList.Add([pscustomobject]@{
        repeat          = $rep
        rotation_order  = $gw.rotation_order
        gw_p50_ms       = [math]::Round([double]$gw.p50_ms, 2)
        direct_p50_ms   = [math]::Round([double]$dr.p50_ms, 2)
        delta_p50_ms    = [math]::Round($d50, 2)
        gw_p95_ms       = [math]::Round([double]$gw.p95_ms, 2)
        direct_p95_ms   = [math]::Round([double]$dr.p95_ms, 2)
        delta_p95_ms    = [math]::Round($d95, 2)
        gw_not_calm     = $gw.not_calm
        direct_not_calm = $dr.not_calm
    })
}

$d50Arr = $deltaP50Vals.ToArray()
$d95Arr = $deltaP95Vals.ToArray()
$d50Med = Get-Median $d50Arr
$d95Med = Get-Median $d95Arr

$commitHash = if ($firstMeta -and $firstMeta.commit_hash) { $firstMeta.commit_hash } else { (git -C $repoRoot rev-parse HEAD).Trim() }
$llmModel = if ($firstMeta -and $firstMeta.llm_model) { $firstMeta.llm_model } else { 'gpt-6-luna' }
$imgVersions = if ($firstMeta -and $firstMeta.image_versions) { $firstMeta.image_versions } else { @{} }
$dockerVer = if ($firstMeta -and $firstMeta.docker_version) { $firstMeta.docker_version } else { '' }
$nowStr = [DateTimeOffset]::Now.ToString('yyyy-MM-ddTHH:mm:sszzz')

$summaryObj = [ordered]@{
    metadata = [ordered]@{
        commit_hash    = $commitHash
        recorded_at    = $nowStr
        scope          = 's1-clean-summary'
        llm_model      = $llmModel
        llm_called     = $false
        docker_version = $dockerVer
        image_versions = $imgVersions
    }
    data_dir                     = $DataDir
    scenarios                    = $scenarioSummaries.ToArray()
    paired_gateway_minus_direct  = [ordered]@{
        paired_repeats_count = $pairedList.Count
        delta_p50_median_ms  = if ($null -ne $d50Med) { [math]::Round($d50Med, 2) } else { $null }
        delta_p50_range_ms   = Get-RangeObj $d50Arr
        delta_p95_median_ms  = if ($null -ne $d95Med) { [math]::Round($d95Med, 2) } else { $null }
        delta_p95_range_ms   = Get-RangeObj $d95Arr
        per_repeat           = $pairedList.ToArray()
    }
}

$outJsonPath = Join-Path $DataDir 's1-clean-summary.json'
($summaryObj | ConvertTo-Json -Depth 10) | Set-Content -Path $outJsonPath -Encoding utf8

# Simpan juga CSV selisih berpasangan dengan metadata wajib
$outCsvPath = Join-Path $DataDir 's1-clean-paired-summary.csv'
"repeat,rotation_order,gw_p50_ms,direct_p50_ms,delta_p50_ms,gw_p95_ms,direct_p95_ms,delta_p95_ms,gw_not_calm,direct_not_calm,commit_hash,recorded_at,llm_model" | Set-Content -Path $outCsvPath -Encoding utf8
foreach ($p in $pairedList) {
    $rotStr = ($p.rotation_order -join ' -> ')
    $row = "{0},{1},{2},{3},{4},{5},{6},{7},{8},{9},{10},{11},{12}" -f `
        $p.repeat, (CsvEscape $rotStr), $p.gw_p50_ms, $p.direct_p50_ms, $p.delta_p50_ms, `
        $p.gw_p95_ms, $p.direct_p95_ms, $p.delta_p95_ms, $p.gw_not_calm, $p.direct_not_calm, `
        (CsvEscape $commitHash), (CsvEscape $nowStr), (CsvEscape $llmModel)
    $row | Add-Content -Path $outCsvPath -Encoding utf8
}

Write-Host "Ringkasan S1-clean disimpan ke:"
Write-Host "  - $outJsonPath"
Write-Host "  - $outCsvPath"
