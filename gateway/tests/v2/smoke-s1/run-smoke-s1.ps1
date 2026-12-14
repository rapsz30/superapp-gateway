<#
.SYNOPSIS
  Orkestrator pengujian V2 (Skripsi) untuk:
  1) Clean rebuild & startup Docker Compose (down lalu up -d --build)
  2) Smoke test penuh (gateway/auth/smoke-test.ps1)
  3) S1 overhead decomposition (s1a, s1b, s1c @ 100 req/s, 3 ulangan) mengikuti protokol run-perf.ps1
  4) Perbandingan terhadap baseline V1 (gateway/tests/perf/out-backup-20261030/summary-medians.json)

.NOTES
  Mematuhi docs/test-v2/RULES.md:
  - Tidak mengubah services/, gateway/nginx/, gateway/auth/, atau gateway/tests/perf/
  - Menyimpan seluruh data mentah di gateway/tests/v2/smoke-s1/
  - Menyertakan metadata (commit hash, tanggal/jam, model LLM, versi image) di setiap berkas hasil
  - Tidak pernah mencetak isi .env, API key, atau token
#>
param(
    [int]$Repeats = 3,
    [int]$HealthyTimeoutSec = 240,
    [switch]$SkipCleanRebuild = $false,
    [switch]$SkipSmoke = $false,
    [switch]$SkipS1 = $false
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$inv = [Globalization.CultureInfo]::InvariantCulture

$outDir = $PSScriptRoot
$repoRoot = (Resolve-Path (Join-Path $outDir '..\..\..\..')).Path
$perfDir = Join-Path $repoRoot 'gateway\tests\perf'
$smokeScript = Join-Path $repoRoot 'gateway\auth\smoke-test.ps1'
$v1SummaryPath = Join-Path $perfDir 'out-backup-20261030\summary-medians.json'
$statsScript = Join-Path $outDir 'collect-stats-v2.ps1'

if (-not (Test-Path (Join-Path $perfDir 's1-overhead.js'))) {
    throw "Tidak menemukan s1-overhead.js di $perfDir"
}
if (-not (Test-Path $smokeScript)) {
    throw "Tidak menemukan smoke-test.ps1 di $smokeScript"
}

Set-Location $repoRoot

$expectedServices = @(
    @{ Service = 'microcred-api'; HasHealth = $true },
    @{ Service = 'microcred-worker'; HasHealth = $false },
    @{ Service = 'db'; HasHealth = $true },
    @{ Service = 'redis'; HasHealth = $true },
    @{ Service = 'judul-api'; HasHealth = $true },
    @{ Service = 'pocketbase'; HasHealth = $true },
    @{ Service = 'matkul'; HasHealth = $true },
    @{ Service = 'auth-verifier'; HasHealth = $true },
    @{ Service = 'nginx'; HasHealth = $true }
)

function Mask-Secrets([string]$Text) {
    if (-not $Text) { return '' }
    $t = $Text -replace 'eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]*', '<redacted-jwt>'
    $t = $t -replace '(?i)Bearer\s+[A-Za-z0-9_\-\.]+', 'Bearer <redacted>'
    return $t
}

function Get-ContainerSnapshots {
    $prevErr = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $raw = @(docker compose ps -a --format '{{.Service}}|{{.Name}}|{{.Image}}|{{.Status}}|{{.ID}}' 2>$null)
    $list = New-Object System.Collections.Generic.List[object]
    foreach ($line in $raw) {
        if (-not $line) { continue }
        $p = $line.Split('|')
        if ($p.Count -lt 5) { continue }
        $imgId = ''
        try {
            $imgId = (docker inspect --format '{{.Image}}' $p[4] 2>$null | Select-Object -First 1).Trim()
        }
        catch {
            $imgId = ''
        }
        $list.Add([pscustomobject]@{
            name     = $p[1]
            service  = $p[0]
            image    = $p[2]
            status   = $p[3]
            image_id = $imgId
        })
    }
    $ErrorActionPreference = $prevErr
    return $list.ToArray()
}

function Test-StackReady {
    $snaps = @(Get-ContainerSnapshots)
    $bySvc = @{}
    foreach ($s in $snaps) {
        $bySvc[$s.service] = $s
    }
    $problems = New-Object System.Collections.Generic.List[string]
    foreach ($exp in $expectedServices) {
        $svc = $exp.Service
        if (-not $bySvc.ContainsKey($svc)) {
            $problems.Add("Service $svc tidak ditemukan")
            continue
        }
        $st = $bySvc[$svc].status
        if ($st -notmatch '^Up ') {
            $problems.Add("$svc tidak Up ($st)")
            continue
        }
        if ($exp.HasHealth) {
            if ($st -notmatch '\(healthy\)') {
                $problems.Add("$svc belum healthy ($st)")
            }
        }
        elseif ($st -match 'unhealthy|starting|Exited|Dead|Restarting') {
            $problems.Add("$svc status bermasalah ($st)")
        }
    }
    return [pscustomobject]@{
        Ok         = ($problems.Count -eq 0)
        Reasons    = $problems.ToArray()
        Containers = $snaps
    }
}

function Test-StackHealthyPerf {
    # Mengikuti pola Test-StackHealthy pada gateway/tests/perf/run-perf.ps1
    $lines = @(docker ps --filter "label=com.docker.compose.project=superapp" --format "{{.Names}}|{{.Status}}" 2>$null)
    if ($lines.Count -lt 9) {
        return [pscustomobject]@{ Ok = $false; Reason = "Jumlah container aktif kurang dari 9 (ditemukan $($lines.Count))" }
    }
    foreach ($line in $lines) {
        $parts = $line.Split('|')
        $name = $parts[0]
        $st = $parts[1]
        if ($st -match 'unhealthy|starting|Exited|Dead|Restarting') {
            return [pscustomobject]@{ Ok = $false; Reason = "Container $name berstatus tidak sehat: $st" }
        }
    }
    return [pscustomobject]@{ Ok = $true; Reason = 'Semua container healthy' }
}

function Get-LlmModelName {
    # Membaca hanya nama model (bukan .env dan bukan API key/token)
    $judulModel = ''
    $microModel = ''
    $matkulModel = ''
    try {
        $ErrorActionPreference = 'Continue'
        $outJ = docker compose exec -T judul-api python -c "from config.settings import settings; print(settings.OPENAI_MODEL)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $outJ) { $judulModel = "judul=" + ($outJ | Select-Object -Last 1).Trim() }
        $outMk = docker compose exec -T matkul node -e "console.log(process.env.OPENAI_MODEL || 'gpt-6-luna')" 2>$null
        if ($LASTEXITCODE -eq 0 -and $outMk) { $matkulModel = "matkul=" + ($outMk | Select-Object -Last 1).Trim() }
        $outM = docker compose exec -T microcred-api poetry run python -c "from src.core.config import get_settings; print(get_settings().openai_model)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $outM) { $microModel = "microcred=" + ($outM | Select-Object -Last 1).Trim() }
        $ErrorActionPreference = 'Stop'
    }
    catch {
        $ErrorActionPreference = 'Stop'
    }
    $models = @($judulModel, $matkulModel, $microModel | Where-Object { $_ })
    if ($models.Count -gt 0) {
        return ($models -join '; ')
    }
    return 'gpt-6-luna (default kode)'
}

function Get-ImageVersionsMetadata {
    $snaps = @(Get-ContainerSnapshots)
    $map = [ordered]@{}
    $summaryParts = New-Object System.Collections.Generic.List[string]
    foreach ($s in ($snaps | Sort-Object service)) {
        $shortId = if ($s.image_id -and $s.image_id.Length -ge 19) { $s.image_id.Substring(0, 19) } else { $s.image_id }
        $map[$s.service] = [ordered]@{
            container = $s.name
            image     = $s.image
            image_id  = $s.image_id
        }
        $summaryParts.Add("$($s.service)=$($s.image)($shortId)")
    }

    $k6ImgId = ''
    $k6Digest = ''
    try {
        $ErrorActionPreference = 'Continue'
        $k6ImgId = (docker image inspect grafana/k6:latest --format '{{.Id}}' 2>$null | Select-Object -First 1).Trim()
        $k6Digest = (docker image inspect grafana/k6:latest --format '{{index .RepoDigests 0}}' 2>$null | Select-Object -First 1).Trim()
        $ErrorActionPreference = 'Stop'
    }
    catch {
        $ErrorActionPreference = 'Stop'
    }
    if ($k6ImgId -or $k6Digest) {
        $map['grafana/k6'] = [ordered]@{
            image       = 'grafana/k6:latest'
            image_id    = $k6ImgId
            repo_digest = $k6Digest
        }
        $shortK6 = if ($k6ImgId -and $k6ImgId.Length -ge 19) { $k6ImgId.Substring(0, 19) } else { $k6ImgId }
        $summaryParts.Add("grafana/k6=grafana/k6:latest($shortK6)")
    }

    $dockerVer = ''
    try { $dockerVer = (docker version --format '{{.Server.Version}}' 2>$null | Select-Object -First 1).Trim() } catch {}

    return [pscustomobject]@{
        Map            = $map
        Summary        = ($summaryParts -join '; ')
        DockerVersion  = $dockerVer
    }
}

function New-ResultMetadata([string]$Scope, [string]$LlmModel, $ImageMeta, [bool]$LlmCalled) {
    $commit = (git -C $repoRoot rev-parse HEAD).Trim()
    return [ordered]@{
        commit_hash    = $commit
        recorded_at    = [DateTimeOffset]::Now.ToString('yyyy-MM-ddTHH:mm:sszzz')
        scope          = $Scope
        llm_model      = $LlmModel
        llm_called     = $LlmCalled
        docker_version = $ImageMeta.DockerVersion
        image_versions = $ImageMeta.Map
    }
}

function Get-HostConditionSnapshot([string]$ScenarioName, [int]$RepeatNum) {
    $ts = [DateTimeOffset]::Now.ToString('yyyy-MM-ddTHH:mm:sszzz')
    $cpuIdle = $null
    try {
        $samples = (Get-Counter '\Processor(_Total)\% Idle Time' -SampleInterval 1 -MaxSamples 2).CounterSamples
        $cpuIdle = [math]::Round([double]($samples | Select-Object -Last 1 -ExpandProperty CookedValue), 2)
    }
    catch {
        $cpuIdle = $null
    }

    $os = Get-CimInstance Win32_OperatingSystem
    $totalKb = [double]$os.TotalVisibleMemorySize
    $freeKb = [double]$os.FreePhysicalMemory
    $freeMib = [math]::Round($freeKb / 1024.0, 1)
    $totalMib = [math]::Round($totalKb / 1024.0, 1)
    $freePct = if ($totalKb -gt 0) { [math]::Round(($freeKb / $totalKb) * 100.0, 2) } else { $null }

    $topProcs = @(Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 6 | ForEach-Object {
        [ordered]@{
            name   = $_.ProcessName
            mem_mb = [math]::Round($_.WorkingSet64 / 1MB, 1)
        }
    })

    return [ordered]@{
        recorded_at      = $ts
        scenario         = $ScenarioName
        repeat           = $RepeatNum
        cpu_idle_pct     = $cpuIdle
        free_mem_kb      = [long]$freeKb
        free_mem_mib     = $freeMib
        total_mem_mib    = $totalMib
        free_mem_pct     = $freePct
        top_processes    = $topProcs
    }
}

function Get-Median([double[]]$Values) {
    if (-not $Values -or $Values.Count -eq 0) { return $null }
    $sorted = @($Values | Sort-Object)
    $n = $sorted.Count
    if ($n % 2 -eq 1) { return [double]$sorted[[int](($n - 1) / 2)] }
    return ([double]$sorted[$n / 2 - 1] + [double]$sorted[$n / 2]) / 2.0
}

function Get-MinMax([double[]]$Values) {
    if (-not $Values -or $Values.Count -eq 0) { return $null }
    $m = $Values | Measure-Object -Minimum -Maximum
    return [ordered]@{
        min = [math]::Round([double]$m.Minimum, 2)
        max = [math]::Round([double]$m.Maximum, 2)
    }
}

function ConvertTo-MiB([string]$MemStr) {
    if (-not $MemStr) { return 0.0 }
    $used = ($MemStr -split '/')[0].Trim()
    if ($used -match '^([\d\.]+)\s*GiB$') { return [double]::Parse($Matches[1], $inv) * 1024.0 }
    if ($used -match '^([\d\.]+)\s*MiB$') { return [double]::Parse($Matches[1], $inv) }
    if ($used -match '^([\d\.]+)\s*KiB$') { return [double]::Parse($Matches[1], $inv) / 1024.0 }
    if ($used -match '^([\d\.]+)\s*B$') { return [double]::Parse($Matches[1], $inv) / (1024.0 * 1024.0) }
    return 0.0
}

function Get-PeakContainerStats([string]$CsvPath) {
    $peaks = [ordered]@{}
    if (-not (Test-Path $CsvPath)) { return $peaks }
    $rows = Import-Csv -Path $CsvPath -ErrorAction SilentlyContinue
    foreach ($r in $rows) {
        $c = $r.container
        if (-not $c) { continue }
        $cpuStr = ($r.cpu_perc -replace '%', '').Trim()
        $cpu = 0.0
        [void][double]::TryParse($cpuStr, [Globalization.NumberStyles]::Float, $inv, [ref]$cpu)
        $memMib = ConvertTo-MiB $r.mem_usage
        if (-not $peaks.Contains($c)) {
            $peaks[$c] = [ordered]@{ peak_cpu_pct = $cpu; peak_mem_mib = [math]::Round($memMib, 1) }
        }
        else {
            if ($cpu -gt $peaks[$c].peak_cpu_pct) { $peaks[$c].peak_cpu_pct = $cpu }
            if ($memMib -gt $peaks[$c].peak_mem_mib) { $peaks[$c].peak_mem_mib = [math]::Round($memMib, 1) }
        }
    }
    return $peaks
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

# ==============================================================================
# TAHAP 1: Bersihkan dan bangun ulang stack (docker compose down -> up -d --build)
# ==============================================================================
$commitHash = (git -C $repoRoot rev-parse HEAD).Trim()

if (-not $SkipCleanRebuild) {
    Write-Host "=== [1/4] Docker Compose down & up -d --build ==="
    $downStart = [DateTimeOffset]::Now
    $ErrorActionPreference = 'Continue'
    $downOut = & docker compose down 2>&1
    $downExit = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    $downEnd = [DateTimeOffset]::Now

    if ($downExit -ne 0) {
        throw "docker compose down gagal (exit=$downExit): $($downOut -join ' ')"
    }

    $upStart = [DateTimeOffset]::Now
    $ErrorActionPreference = 'Continue'
    $upOut = & docker compose up -d --build 2>&1
    $upExit = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    $upEnd = [DateTimeOffset]::Now

    $deadline = (Get-Date).AddSeconds($HealthyTimeoutSec)
    $readyState = $null
    while ((Get-Date) -lt $deadline) {
        $readyState = Test-StackReady
        if ($readyState.Ok) { break }
        Start-Sleep -Seconds 5
    }

    $llmModelNow = Get-LlmModelName
    $imgMetaNow = Get-ImageVersionsMetadata
    $stackStatus = [ordered]@{
        metadata        = (New-ResultMetadata -Scope 'stack-clean-rebuild' -LlmModel $llmModelNow -ImageMeta $imgMetaNow -LlmCalled $false)
        down_started_at = $downStart.ToString('yyyy-MM-ddTHH:mm:sszzz')
        down_ended_at   = $downEnd.ToString('yyyy-MM-ddTHH:mm:sszzz')
        down_exit_code  = $downExit
        up_started_at   = $upStart.ToString('yyyy-MM-ddTHH:mm:sszzz')
        up_ended_at     = $upEnd.ToString('yyyy-MM-ddTHH:mm:sszzz')
        up_exit_code    = $upExit
        all_healthy     = [bool]($readyState -and $readyState.Ok)
        unhealthy_notes = if ($readyState) { $readyState.Reasons } else { @('Status tidak terbaca') }
        up_output_tail  = if ($upExit -ne 0) { @($upOut | Select-Object -Last 30 | ForEach-Object { Mask-Secrets "$_" }) } else { @() }
        containers      = if ($readyState) { $readyState.Containers } else { @() }
    }
    ($stackStatus | ConvertTo-Json -Depth 8) | Set-Content -Path (Join-Path $outDir 'stack-build-status.json') -Encoding utf8

    if ($upExit -ne 0 -or -not $readyState.Ok) {
        throw "Stack gagal healthy setelah build (up_exit=$upExit): $($readyState.Reasons -join '; ')"
    }
    Write-Host "Semua 9 container aktif dan healthy."
}

$llmModel = Get-LlmModelName
$imgMeta = Get-ImageVersionsMetadata

# ==============================================================================
# TAHAP 2: Jalankan smoke-test.ps1 lengkap
# ==============================================================================
if (-not $SkipSmoke) {
    Write-Host "`n=== [2/4] Menjalankan gateway/auth/smoke-test.ps1 ==="
    $smokeStart = [DateTimeOffset]::Now
    $ErrorActionPreference = 'Continue'
    $smokeLines = @(& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $smokeScript 2>&1 | ForEach-Object { Mask-Secrets "$_" })
    $smokeExit = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    $smokeEnd = [DateTimeOffset]::Now

    $smokeLogPath = Join-Path $outDir 'smoke-test-console.log'
    $logHeader = @(
        "# commit_hash=$commitHash",
        "# recorded_at=$($smokeEnd.ToString('yyyy-MM-ddTHH:mm:sszzz'))",
        "# llm_model=$llmModel",
        "# images=$($imgMeta.Summary)"
    )
    ($logHeader + $smokeLines) | Set-Content -Path $smokeLogPath -Encoding utf8

    $checks = New-Object System.Collections.Generic.List[object]
    $currentGroup = ''
    $idx = 0
    foreach ($line in $smokeLines) {
        if ($line -match '^==\s+Ringkasan:') { continue }
        if ($line -match '^==\s+(.+)$') {
            $currentGroup = $Matches[1].Trim()
            continue
        }
        if ($line -match '^(PASS|FAIL)\s{2,}(.+?)\s{2,}\((.*)\)\s*$') {
            $idx++
            $checks.Add([pscustomobject]@{
                index  = $idx
                group  = $currentGroup
                name   = $Matches[2].Trim()
                status = $Matches[1]
                passed = ($Matches[1] -eq 'PASS')
                info   = $Matches[3].Trim()
            })
        }
        elseif ($line -match '^FAIL\s+(.+)$') {
            $idx++
            $checks.Add([pscustomobject]@{
                index  = $idx
                group  = $currentGroup
                name   = $Matches[1].Trim()
                status = 'FAIL'
                passed = $false
                info   = 'early-abort'
            })
        }
    }

    $passCount = @($checks | Where-Object { $_.passed }).Count
    $failCount = @($checks | Where-Object { -not $_.passed }).Count
    $postSmokeReady = Test-StackReady
    if (-not $postSmokeReady.Ok) {
        $postDeadline = (Get-Date).AddSeconds(30)
        while ((Get-Date) -lt $postDeadline) {
            Start-Sleep -Seconds 3
            $postSmokeReady = Test-StackReady
            if ($postSmokeReady.Ok) { break }
        }
    }

    $smokeRaw = [ordered]@{
        metadata          = (New-ResultMetadata -Scope 'smoke-test' -LlmModel $llmModel -ImageMeta $imgMeta -LlmCalled $true)
        started_at        = $smokeStart.ToString('yyyy-MM-ddTHH:mm:sszzz')
        ended_at          = $smokeEnd.ToString('yyyy-MM-ddTHH:mm:sszzz')
        exit_code         = $smokeExit
        total_checks      = $checks.Count
        passed_checks     = $passCount
        failed_checks     = $failCount
        paper_check_count = 39
        post_smoke_ready  = $postSmokeReady.Ok
        post_smoke_notes  = $postSmokeReady.Reasons
        checks            = $checks.ToArray()
    }
    ($smokeRaw | ConvertTo-Json -Depth 8) | Set-Content -Path (Join-Path $outDir 'smoke-test-raw.json') -Encoding utf8
    Write-Host "Smoke test selesai: total=$($checks.Count), pass=$passCount, fail=$failCount, exit=$smokeExit"

    if (-not $postSmokeReady.Ok) {
        throw "Stack belum pulih healthy setelah smoke-test.ps1: $($postSmokeReady.Reasons -join '; ')"
    }
}

# ==============================================================================
# TAHAP 3: Jalankan S1 (s1a, s1b, s1c @ 100 req/s x 3 ulangan)
# ==============================================================================
if (-not $SkipS1) {
    Write-Host "`n=== [3/4] Menjalankan S1 (100 req/s x $Repeats ulangan) ==="
    $initHealth = Test-StackHealthyPerf
    if (-not $initHealth.Ok) {
        throw "ABORT: Stack tidak healthy sebelum S1 dimulai: $($initHealth.Reason)"
    }

    $hostCsvPath = Join-Path $outDir 'host-conditions.csv'
    "recorded_at,scenario,repeat,cpu_idle_pct,free_mem_kb,free_mem_mib,total_mem_mib,free_mem_pct,commit_hash,llm_model,images_summary" | Set-Content -Path $hostCsvPath -Encoding utf8
    $hostSnapshots = New-Object System.Collections.Generic.List[object]

    $scenarios = @(
        @{ Name = 's1a-healthz-100rps';       Group = 'S1'; Target = 'a'; DurationSec = 30 },
        @{ Name = 's1b-gw-tracks-100rps';     Group = 'S1'; Target = 'b'; DurationSec = 30 },
        @{ Name = 's1c-direct-tracks-100rps'; Group = 'S1'; Target = 'c'; DurationSec = 30 }
    )

    $s1Results = New-Object System.Collections.Generic.List[object]
    $v1Map = @{}
    if (Test-Path $v1SummaryPath) {
        $v1List = Get-Content $v1SummaryPath -Raw | ConvertFrom-Json
        foreach ($item in $v1List) {
            if ($item -and $item.scenario) { $v1Map[$item.scenario] = $item }
        }
    }

    # Pastikan image grafana/k6:latest tercatat setelah pull/run pertama kali juga
    foreach ($sc in $scenarios) {
        $scName = $sc.Name
        $statsCsv = Join-Path $outDir "stats-$scName.csv"
        if (Test-Path $statsCsv) { Remove-Item $statsCsv -Force }

        Write-Host "`n--- Skenario S1: $scName ($Repeats ulangan) ---"
        $argStr = "-NoProfile -WindowStyle Hidden -File `"$statsScript`" -CsvPath `"$statsCsv`" -CommitHash `"$commitHash`" -LlmModel `"$llmModel`" -ImagesSummary `"$($imgMeta.Summary)`""
        $statsProc = Start-Process -FilePath 'powershell.exe' -ArgumentList $argStr -PassThru

        $runMetrics = New-Object System.Collections.Generic.List[object]
        $abortedMsg = ''

        try {
            for ($r = 1; $r -le $Repeats; $r++) {
                $healthBefore = Test-StackHealthyPerf
                if (-not $healthBefore.Ok) {
                    $abortedMsg = "ABORT: Stack tidak healthy sebelum $scName r${r}: $($healthBefore.Reason)"
                    break
                }

                $hostCond = Get-HostConditionSnapshot -ScenarioName $scName -RepeatNum $r
                $hostSnapshots.Add([pscustomobject]$hostCond)
                $hostRow = "{0},{1},{2},{3},{4},{5},{6},{7},`"{8}`",`"{9}`",`"{10}`"" -f `
                    $hostCond.recorded_at, $scName, $r, $hostCond.cpu_idle_pct, $hostCond.free_mem_kb, `
                    $hostCond.free_mem_mib, $hostCond.total_mem_mib, $hostCond.free_mem_pct, `
                    $commitHash, $llmModel, ($imgMeta.Summary.Replace('"', '""'))
                $hostRow | Add-Content -Path $hostCsvPath -Encoding utf8

                Write-Host ("  [Host pre-r{0}] CPU_idle={1}% FreeMem={2} MiB ({3}%)" -f $r, $hostCond.cpu_idle_pct, $hostCond.free_mem_mib, $hostCond.free_mem_pct)

                $runTag = "$scName-r$r"
                $jsonHost = Join-Path $outDir "$runTag.json"
                if (Test-Path $jsonHost) { Remove-Item $jsonHost -Force }

                # Mengikuti run-perf.ps1 baris 260: warm-up 10 detik hanya pada r=1
                $warmupSec = if ($r -eq 1) { 10 } else { 0 }

                $dockerArgs = @(
                    'run', '--rm',
                    '--network', 'superapp_default',
                    '-v', "${perfDir}:/scripts:ro",
                    '-v', "${outDir}:/out",
                    '-e', 'BASE=http://nginx',
                    '-e', 'DIRECT_MICROCRED=http://microcred-api:8000',
                    '-e', "WARMUP_SEC=$warmupSec",
                    '-e', "TARGET=$($sc.Target)",
                    '-e', 'RATE=100',
                    'grafana/k6', 'run',
                    '--quiet',
                    '--summary-export', "/out/$runTag.json",
                    '/scripts/s1-overhead.js'
                )

                $runStart = [DateTimeOffset]::Now
                $ErrorActionPreference = 'Continue'
                $k6Out = & docker @dockerArgs 2>&1
                $k6Exit = $LASTEXITCODE
                $ErrorActionPreference = 'Stop'
                $runEnd = [DateTimeOffset]::Now

                if (-not (Test-Path $jsonHost)) {
                    $abortedMsg = "ABORT: File hasil k6 tidak terbentuk untuk $runTag (exit=$k6Exit). Output: $(Mask-Secrets ($k6Out -join ' '))"
                    break
                }

                # Refresh image metadata setelah k6 berjalan agar k6 image ID pasti terekam
                $imgMeta = Get-ImageVersionsMetadata

                $summary = Get-Content $jsonHost -Raw | ConvertFrom-Json
                # Hapus setup_data agar token dan email tidak pernah tersimpan
                if ($summary.PSObject.Properties['setup_data']) {
                    $summary.PSObject.Properties.Remove('setup_data')
                }

                # Sisipkan metadata wajib Rule 3 + kondisi host ke setiap berkas JSON mentah
                $runMeta = New-ResultMetadata -Scope "$scName-r$r" -LlmModel $llmModel -ImageMeta $imgMeta -LlmCalled $false
                $summary | Add-Member -MemberType NoteProperty -Name 'metadata' -Value $runMeta -Force
                $summary | Add-Member -MemberType NoteProperty -Name 'protocol' -Value ([ordered]@{
                    scenario       = $scName
                    target         = $sc.Target
                    rate_rps       = 100
                    duration_sec   = $sc.DurationSec
                    warmup_sec     = $warmupSec
                    repeat         = $r
                    started_at     = $runStart.ToString('yyyy-MM-ddTHH:mm:sszzz')
                    ended_at       = $runEnd.ToString('yyyy-MM-ddTHH:mm:sszzz')
                    k6_exit_code   = $k6Exit
                }) -Force
                $summary | Add-Member -MemberType NoteProperty -Name 'host_condition_before' -Value $hostCond -Force
                ($summary | ConvertTo-Json -Depth 10) | Set-Content -Path $jsonHost -Encoding utf8

                $m = $summary.metrics
                $p50 = Get-K6MetricValue $m 'main_duration' 'p(50)'
                if ($p50 -eq 0) { $p50 = Get-K6MetricValue $m 'main_duration' 'med' }
                $p95 = Get-K6MetricValue $m 'main_duration' 'p(95)'
                $p99 = Get-K6MetricValue $m 'main_duration' 'p(99)'
                $avg = Get-K6MetricValue $m 'main_duration' 'avg'
                $reqs = Get-K6MetricValue $m 'main_reqs' 'count'
                $errRate = Get-K6MetricValue $m 'main_failed' 'value'
                if ($errRate -eq 0) { $errRate = Get-K6MetricValue $m 'main_failed' 'rate' }
                $dropped = Get-K6MetricValue $m 'dropped_iterations' 'count'
                $vusMax = Get-K6MetricValue $m 'vus_max' 'value'
                if ($vusMax -eq 0) { $vusMax = Get-K6MetricValue $m 'vus_max' 'max' }
                $insuffVus = [bool](($k6Out -join "`n") -match 'Insufficient VUs')
                $timeouts = Get-K6MetricValue $m 'main_timeouts' 'count'
                $s200 = Get-K6MetricValue $m 'main_status_200' 'count'
                $s400 = Get-K6MetricValue $m 'main_status_400' 'count'
                $s401 = Get-K6MetricValue $m 'main_status_401' 'count'
                $s413 = Get-K6MetricValue $m 'main_status_413' 'count'
                $s503 = Get-K6MetricValue $m 'main_status_503' 'count'
                $s5xx = Get-K6MetricValue $m 'main_status_5xx' 'count'
                $rps = if ($sc.DurationSec -gt 0) { $reqs / [double]$sc.DurationSec } else { 0.0 }

                Write-Host ("  [r{0}] reqs={1} rps={2:N2} p50={3:N2}ms p95={4:N2}ms p99={5:N2}ms err={6:N2}% dropped={7}" -f $r, $reqs, $rps, $p50, $p95, $p99, ($errRate * 100.0), $dropped)

                $runMetrics.Add([pscustomobject]@{
                    repeat                   = $r
                    warmup_sec               = $warmupSec
                    reqs                     = $reqs
                    rps                      = $rps
                    p50_ms                   = $p50
                    p95_ms                   = $p95
                    p99_ms                   = $p99
                    avg_ms                   = $avg
                    err_rate_pct             = $errRate * 100.0
                    dropped_iterations       = $dropped
                    vus_max                  = $vusMax
                    insufficient_vus_warning = $insuffVus
                    timeouts                 = $timeouts
                    status_200               = $s200
                    status_400               = $s400
                    status_401               = $s401
                    status_413               = $s413
                    status_503               = $s503
                    status_5xx               = $s5xx
                    host_cpu_idle_pct        = $hostCond.cpu_idle_pct
                    host_free_mem_mib        = $hostCond.free_mem_mib
                })

                Start-Sleep -Seconds 2

                $healthAfter = Test-StackHealthyPerf
                if (-not $healthAfter.Ok) {
                    $abortedMsg = "ABORT: Stack tidak healthy setelah ${runTag}: $($healthAfter.Reason)"
                    break
                }
                if ($k6Exit -eq 99 -or $errRate -gt 0.20) {
                    $abortedMsg = ("ABORT: Error rate melampaui 20% ({0:N2}%) pada {1} (exit={2})" -f ($errRate * 100.0), $runTag, $k6Exit)
                    break
                }
            }
        }
        finally {
            if ($statsProc -and -not $statsProc.HasExited) {
                Stop-Process -Id $statsProc.Id -Force -ErrorAction SilentlyContinue
            }
        }

        $peaks = Get-PeakContainerStats -CsvPath $statsCsv
        $p50Vals = @($runMetrics | ForEach-Object { [double]$_.p50_ms })
        $p95Vals = @($runMetrics | ForEach-Object { [double]$_.p95_ms })
        $p99Vals = @($runMetrics | ForEach-Object { [double]$_.p99_ms })
        $avgVals = @($runMetrics | ForEach-Object { [double]$_.avg_ms })

        $v2p50 = [math]::Round((Get-Median $p50Vals), 2)
        $v2p95 = [math]::Round((Get-Median $p95Vals), 2)
        $v1Comp = $null
        if ($v1Map.ContainsKey($scName)) {
            $v1Item = $v1Map[$scName]
            $v1p50Vals = @($v1Item.runs | ForEach-Object { [double]$_.p50_ms })
            $v1p95Vals = @($v1Item.runs | ForEach-Object { [double]$_.p95_ms })
            $v1Comp = [ordered]@{
                v1_p50_ms        = [double]$v1Item.p50_ms
                v2_p50_ms        = $v2p50
                delta_p50_ms     = [math]::Round($v2p50 - [double]$v1Item.p50_ms, 2)
                v1_p50_range_ms  = Get-MinMax $v1p50Vals
                v2_p50_range_ms  = Get-MinMax $p50Vals
                v1_p95_ms        = [double]$v1Item.p95_ms
                v2_p95_ms        = $v2p95
                delta_p95_ms     = [math]::Round($v2p95 - [double]$v1Item.p95_ms, 2)
                v1_p95_range_ms  = Get-MinMax $v1p95Vals
                v2_p95_range_ms  = Get-MinMax $p95Vals
            }
        }

        $scSummary = [ordered]@{
            scenario                 = $scName
            group                    = $sc.Group
            repeats                  = $runMetrics.Count
            aborted                  = [bool]($abortedMsg -ne '')
            abort_reason             = $abortedMsg
            p50_ms                   = $v2p50
            p50_range_ms             = Get-MinMax $p50Vals
            p95_ms                   = $v2p95
            p95_range_ms             = Get-MinMax $p95Vals
            p99_ms                   = [math]::Round((Get-Median $p99Vals), 2)
            p99_range_ms             = Get-MinMax $p99Vals
            avg_ms                   = [math]::Round((Get-Median $avgVals), 2)
            reqs                     = [math]::Round((Get-Median ($runMetrics | ForEach-Object { [double]$_.reqs })), 0)
            throughput_rps           = [math]::Round((Get-Median ($runMetrics | ForEach-Object { [double]$_.rps })), 2)
            error_rate_pct           = [math]::Round((Get-Median ($runMetrics | ForEach-Object { [double]$_.err_rate_pct })), 2)
            dropped_iterations       = [math]::Round((Get-Median ($runMetrics | ForEach-Object { [double]$_.dropped_iterations })), 0)
            vus_max                  = [math]::Round((Get-Median ($runMetrics | ForEach-Object { [double]$_.vus_max })), 0)
            insufficient_vus_warning = [bool](($runMetrics | Where-Object { $_.insufficient_vus_warning }).Count -gt 0)
            timeouts                 = [math]::Round((Get-Median ($runMetrics | ForEach-Object { [double]$_.timeouts })), 0)
            status_200               = [math]::Round((Get-Median ($runMetrics | ForEach-Object { [double]$_.status_200 })), 0)
            container_peaks          = $peaks
            v1_comparison            = $v1Comp
            runs                     = $runMetrics.ToArray()
        }
        $s1Results.Add([pscustomobject]$scSummary)

        if ($abortedMsg) {
            Write-Warning $abortedMsg
            break
        }
    }

    $hostJson = [ordered]@{
        metadata  = (New-ResultMetadata -Scope 's1-host-conditions' -LlmModel $llmModel -ImageMeta $imgMeta -LlmCalled $false)
        snapshots = $hostSnapshots.ToArray()
    }
    ($hostJson | ConvertTo-Json -Depth 8) | Set-Content -Path (Join-Path $outDir 'host-conditions.json') -Encoding utf8

    # Hitung overhead gateway - direct (s1b - s1c) dan bandingkan dengan V1
    $s1b = $s1Results | Where-Object { $_.scenario -eq 's1b-gw-tracks-100rps' } | Select-Object -First 1
    $s1c = $s1Results | Where-Object { $_.scenario -eq 's1c-direct-tracks-100rps' } | Select-Object -First 1
    $overhead = $null
    if ($s1b -and $s1c) {
        $v2DeltaP50 = [math]::Round([double]$s1b.p50_ms - [double]$s1c.p50_ms, 2)
        $v2DeltaP95 = [math]::Round([double]$s1b.p95_ms - [double]$s1c.p95_ms, 2)
        $v1DeltaP50 = if ($s1b.v1_comparison -and $s1c.v1_comparison) { [math]::Round($s1b.v1_comparison.v1_p50_ms - $s1c.v1_comparison.v1_p50_ms, 2) } else { $null }
        $v1DeltaP95 = if ($s1b.v1_comparison -and $s1c.v1_comparison) { [math]::Round($s1b.v1_comparison.v1_p95_ms - $s1c.v1_comparison.v1_p95_ms, 2) } else { $null }
        $overhead = [ordered]@{
            v2_gw_minus_direct_p50_ms = $v2DeltaP50
            v2_gw_minus_direct_p95_ms = $v2DeltaP95
            v1_gw_minus_direct_p50_ms = $v1DeltaP50
            v1_gw_minus_direct_p95_ms = $v1DeltaP95
        }
    }

    $summaryPayload = [ordered]@{
        metadata            = (New-ResultMetadata -Scope 's1-summary-medians' -LlmModel $llmModel -ImageMeta $imgMeta -LlmCalled $false)
        v1_reference_file   = 'gateway/tests/perf/out-backup-20261030/summary-medians.json'
        gateway_overhead    = $overhead
        scenarios           = $s1Results.ToArray()
    }
    ($summaryPayload | ConvertTo-Json -Depth 10) | Set-Content -Path (Join-Path $outDir 's1-summary-medians.json') -Encoding utf8
    Write-Host "`nS1 selesai. Output disimpan di $outDir"
}
