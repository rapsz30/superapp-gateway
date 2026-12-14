<#
.SYNOPSIS
  Orkestrator pengujian S1-clean (s1a, s1b, s1c @ 100 req/s, 5 repetisi, rotasi jalur, Wait-ContainersCalm).

.DESCRIPTION
  Ketentuan:
  - Stack superapp harus sudah hidup dan healthy sebelum dijalankan; tidak menjalankan docker compose down/build ulang.
  - Skenario s1a, s1b, s1c (100 req/s) dengan parameter k6 identik dengan run-smoke-s1.ps1.
  - 5 repetisi dengan urutan jalur dirotasi per repetisi memakai pola $rotatedPaths dari run-baseline.ps1.
  - Sebelum tiap run, memanggil Wait-ContainersCalm (disalin persis dari run-baseline.ps1: total CPU container < 5%
    pada 2 sampel beruntun, maks 60s, lalu jeda 15s). Run yang tetap tidak calm ditandai not_calm = $true dan tidak dibuang.
  - Pemantauan pasif selama run: cuplik CPU total host setiap 1 detik (Get-Counter) ke CSV per run, dan setelah run
    catat 5 proses teratas menurut CPU (delta TotalProcessorTime) selama jendela run ke JSON per run.
  - Keluaran mentah disimpan ke gateway/tests/v2/smoke-s1-clean/ dan ringkasan dihitung oleh skrip terpisah
    (summarize-s1-clean.ps1) tanpa label lulus/gagal.
#>
param(
    [int]$Repeats = 5
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$inv = [Globalization.CultureInfo]::InvariantCulture

$scriptDir = $PSScriptRoot
$repoRoot = (Resolve-Path (Join-Path $scriptDir '..\..\..\..')).Path
$perfDir = Join-Path $repoRoot 'gateway\tests\perf'
$outDir = Join-Path $repoRoot 'gateway\tests\v2\smoke-s1-clean'
$statsScript = Join-Path $scriptDir 'collect-stats-v2.ps1'
$hostCpuScript = Join-Path $scriptDir 'collect-host-cpu-v2.ps1'
$summaryScript = Join-Path $scriptDir 'summarize-s1-clean.ps1'

if (-not (Test-Path (Join-Path $perfDir 's1-overhead.js'))) {
    throw "Tidak menemukan s1-overhead.js di $perfDir"
}
if (-not (Test-Path $statsScript)) {
    throw "Tidak menemukan collect-stats-v2.ps1 di $statsScript"
}
if (-not (Test-Path $hostCpuScript)) {
    throw "Tidak menemukan collect-host-cpu-v2.ps1 di $hostCpuScript"
}
if (-not (Test-Path $summaryScript)) {
    throw "Tidak menemukan summarize-s1-clean.ps1 di $summaryScript"
}

if (-not (Test-Path $outDir)) {
    New-Item -ItemType Directory -Path $outDir -Force | Out-Null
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

function ConvertTo-TrimmedString($RawOutput) {
    if ($null -eq $RawOutput) { return '' }
    $joined = (@($RawOutput) -join "`n")
    if ([string]::IsNullOrWhiteSpace($joined)) { return '' }
    return $joined.Trim()
}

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

# Disalin persis dari gateway/tests/baseline/run-baseline.ps1 (konstanta dan logika sama)
# Tunggu sampai total CPU seluruh container < 5% pada 2 sampel beruntun (maks 60 detik), lalu jeda 15 detik
function Wait-ContainersCalm([int]$MaxWaitSec = 60, [int]$PostCalmSleepSec = 15) {
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $consecUnder5 = 0
    $lastTotalCpu = 999.0
    while ($sw.Elapsed.TotalSeconds -lt $MaxWaitSec) {
        $lines = @(docker stats --no-stream --format "{{.CPUPerc}}" 2>$null)
        $sumCpu = 0.0
        foreach ($l in $lines) {
            $s = ConvertTo-TrimmedString ($l -replace '%', '')
            $v = 0.0
            if ([double]::TryParse($s, [Globalization.NumberStyles]::Float, $inv, [ref]$v)) {
                $sumCpu += $v
            }
        }
        $lastTotalCpu = [math]::Round($sumCpu, 2)
        if ($lines.Count -gt 0 -and $sumCpu -lt 5.0) {
            $consecUnder5++
            if ($consecUnder5 -ge 2) {
                Start-Sleep -Seconds $PostCalmSleepSec
                return [pscustomobject]@{
                    Calm         = $true
                    WaitedSec    = [math]::Round($sw.Elapsed.TotalSeconds, 1)
                    LastTotalCpu = $lastTotalCpu
                }
            }
        }
        else {
            $consecUnder5 = 0
        }
        Start-Sleep -Seconds 2
    }
    Start-Sleep -Seconds $PostCalmSleepSec
    return [pscustomobject]@{
        Calm         = $false
        WaitedSec    = [math]::Round($sw.Elapsed.TotalSeconds, 1)
        LastTotalCpu = $lastTotalCpu
    }
}

function Get-LlmModelName {
    # Membaca hanya nama model (bukan .env dan bukan API key/token)
    $judulModel = ''
    $matkulModel = ''
    $microModel = ''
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
        Map           = $map
        Summary       = ($summaryParts -join '; ')
        DockerVersion = $dockerVer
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

function Get-ProcessCpuSnapshot {
    $map = @{}
    foreach ($p in (Get-Process -ErrorAction SilentlyContinue)) {
        if ($p.Id -eq 0 -or $p.ProcessName -eq 'Idle') { continue }
        $cpuSec = $null
        try {
            $cpuSec = [double]$p.TotalProcessorTime.TotalSeconds
        }
        catch {
            $cpuSec = $null
        }
        if ($null -eq $cpuSec) { continue }
        $key = "$($p.Id)|$($p.ProcessName)"
        $map[$key] = [pscustomobject]@{
            pid     = $p.Id
            name    = $p.ProcessName
            cpu_sec = $cpuSec
            mem_mb  = [math]::Round($p.WorkingSet64 / 1MB, 1)
        }
    }
    return $map
}

function Get-TopProcessesByDeltaCpu($BeforeMap, $AfterMap, [double]$WallSec, [int]$LogicalCores) {
    $deltas = New-Object System.Collections.Generic.List[object]
    foreach ($key in $AfterMap.Keys) {
        $after = $AfterMap[$key]
        $startedDuring = $false
        $deltaSec = 0.0
        if ($BeforeMap.ContainsKey($key)) {
            $deltaSec = $after.cpu_sec - $BeforeMap[$key].cpu_sec
        }
        else {
            $startedDuring = $true
            $deltaSec = $after.cpu_sec
        }
        if ($deltaSec -lt 0) { $deltaSec = 0.0 }
        $pctTotal = if ($WallSec -gt 0 -and $LogicalCores -gt 0) {
            [math]::Round(($deltaSec / ($WallSec * $LogicalCores)) * 100.0, 2)
        } else { $null }
        $pctSingleCore = if ($WallSec -gt 0) {
            [math]::Round(($deltaSec / $WallSec) * 100.0, 2)
        } else { $null }
        $deltas.Add([pscustomobject]@{
            pid                  = $after.pid
            name                 = $after.name
            delta_cpu_sec        = [math]::Round($deltaSec, 3)
            avg_cpu_host_pct     = $pctTotal
            avg_cpu_1core_pct    = $pctSingleCore
            mem_mb_after         = $after.mem_mb
            started_during_run   = $startedDuring
        })
    }
    return @($deltas.ToArray() | Sort-Object delta_cpu_sec -Descending | Select-Object -First 5)
}

function Get-HostMemorySnapshot {
    $os = Get-CimInstance Win32_OperatingSystem
    $totalKb = [double]$os.TotalVisibleMemorySize
    $freeKb = [double]$os.FreePhysicalMemory
    return [ordered]@{
        free_mem_kb   = [long]$freeKb
        free_mem_mib  = [math]::Round($freeKb / 1024.0, 1)
        total_mem_mib = [math]::Round($totalKb / 1024.0, 1)
        free_mem_pct  = if ($totalKb -gt 0) { [math]::Round(($freeKb / $totalKb) * 100.0, 2) } else { $null }
    }
}

function Get-SingleHostCpuIdle {
    try {
        $samples = (Get-Counter '\Processor(_Total)\% Idle Time' -SampleInterval 1 -MaxSamples 1).CounterSamples
        return [math]::Round([double]($samples | Select-Object -Last 1 -ExpandProperty CookedValue), 2)
    }
    catch {
        return $null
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

# ==============================================================================
# PEMERIKSAAN AWAL: Stack harus sudah hidup dan healthy (tanpa down / build ulang)
# ==============================================================================
Write-Host "=== Memeriksa kesiapan stack superapp ==="
$initReady = Test-StackReady
if (-not $initReady.Ok) {
    Write-Error "ABORT: Stack superapp belum hidup/healthy: $($initReady.Reasons -join '; ')"
    exit 1
}
Write-Host "Stack healthy (seluruh 9 container aktif)."

$commitHash = (git -C $repoRoot rev-parse HEAD).Trim()
$llmModel = Get-LlmModelName
$imgMeta = Get-ImageVersionsMetadata
$logicalCores = [int]([Environment]::ProcessorCount)

$basePaths = @(
    @{ Name = 's1a-healthz-100rps';       Group = 'S1'; Target = 'a'; DurationSec = 30 },
    @{ Name = 's1b-gw-tracks-100rps';     Group = 'S1'; Target = 'b'; DurationSec = 30 },
    @{ Name = 's1c-direct-tracks-100rps'; Group = 'S1'; Target = 'c'; DurationSec = 30 }
)

$abortedMsg = ''

for ($r = 1; $r -le $Repeats; $r++) {
    # Pola rotasi identik dengan gateway/tests/baseline/run-baseline.ps1
    $rotatedPaths = @(
        $basePaths[($r - 1 + 0) % 3],
        $basePaths[($r - 1 + 1) % 3],
        $basePaths[($r - 1 + 2) % 3]
    )
    $rotNames = @($rotatedPaths | ForEach-Object { $_.Name })
    Write-Host ("`n=== Repetisi {0}/{1} | Urutan rotasi: {2} ===" -f $r, $Repeats, ($rotNames -join ' -> '))

    for ($rotIdx = 0; $rotIdx -lt $rotatedPaths.Count; $rotIdx++) {
        $sc = $rotatedPaths[$rotIdx]
        $scName = $sc.Name
        $runTag = "$scName-r$r"

        # 1. Tunggu container tenang dengan definisi persis run-baseline.ps1 (Wait-ContainersCalm)
        $calmInfo = Wait-ContainersCalm -MaxWaitSec 60 -PostCalmSleepSec 15
        $isNotCalm = (-not $calmInfo.Calm)
        if ($isNotCalm) {
            Write-Warning ("  [not_calm] {0}: total CPU container terakhir {1}% setelah {2}s" -f $runTag, $calmInfo.LastTotalCpu, $calmInfo.WaitedSec)
        }

        # 2. Pastikan stack tetap healthy sebelum run
        $healthBefore = Test-StackReady
        if (-not $healthBefore.Ok) {
            $abortedMsg = "ABORT: Stack tidak healthy sebelum ${runTag}: $($healthBefore.Reasons -join '; ')"
            break
        }

        $jsonHost = Join-Path $outDir "$runTag.json"
        $hostCpuCsv = Join-Path $outDir "$runTag-host-cpu.csv"
        $contStatsCsv = Join-Path $outDir "$runTag-container-stats.csv"
        $hostMonitorJson = Join-Path $outDir "$runTag-host-monitor.json"

        Remove-Item $jsonHost, $hostCpuCsv, $contStatsCsv, $hostMonitorJson -Force -ErrorAction SilentlyContinue

        # Parameter k6 identik dengan run-smoke-s1.ps1: warm-up 10s hanya pada r=1
        $warmupSec = if ($r -eq 1) { 10 } else { 0 }

        # Snapshot kondisi host dan proses sebelum jendela run
        $memBefore = Get-HostMemorySnapshot
        $idleBefore = Get-SingleHostCpuIdle
        $procBefore = Get-ProcessCpuSnapshot

        # Jalankan pemantau pasif 1s CPU host dan docker stats di latar belakang selama jendela run
        $hostCpuArgs = "-NoProfile -WindowStyle Hidden -File `"$hostCpuScript`" -CsvPath `"$hostCpuCsv`" -CommitHash `"$commitHash`" -LlmModel `"$llmModel`" -ImagesSummary `"$($imgMeta.Summary)`""
        $contStatsArgs = "-NoProfile -WindowStyle Hidden -File `"$statsScript`" -CsvPath `"$contStatsCsv`" -CommitHash `"$commitHash`" -LlmModel `"$llmModel`" -ImagesSummary `"$($imgMeta.Summary)`""
        $hostCpuProc = Start-Process -FilePath 'powershell.exe' -ArgumentList $hostCpuArgs -PassThru
        $contStatsProc = Start-Process -FilePath 'powershell.exe' -ArgumentList $contStatsArgs -PassThru

        $runStart = [DateTimeOffset]::Now
        $k6Exit = 0
        $k6Out = @()

        try {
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

            $ErrorActionPreference = 'Continue'
            $k6Out = & docker @dockerArgs 2>&1
            $k6Exit = $LASTEXITCODE
            $ErrorActionPreference = 'Stop'
        }
        finally {
            $runEnd = [DateTimeOffset]::Now
            if ($hostCpuProc -and -not $hostCpuProc.HasExited) {
                Stop-Process -Id $hostCpuProc.Id -Force -ErrorAction SilentlyContinue
            }
            if ($contStatsProc -and -not $contStatsProc.HasExited) {
                Stop-Process -Id $contStatsProc.Id -Force -ErrorAction SilentlyContinue
            }
        }

        $wallSec = [math]::Round(($runEnd - $runStart).TotalSeconds, 3)

        # Snapshot proses dan memori setelah jendela run -> top 5 proses menurut delta CPU
        $procAfter = Get-ProcessCpuSnapshot
        $memAfter = Get-HostMemorySnapshot
        $top5Cpu = Get-TopProcessesByDeltaCpu -BeforeMap $procBefore -AfterMap $procAfter -WallSec $wallSec -LogicalCores $logicalCores

        # Hitung statistik sampel 1s Get-Counter dari CSV per run
        $cpuSamples = @()
        if (Test-Path $hostCpuCsv) {
            $cpuSamples = @(Import-Csv -Path $hostCpuCsv -ErrorAction SilentlyContinue)
        }
        $procTimeVals = @($cpuSamples | ForEach-Object {
            $v = 0.0
            if ([double]::TryParse($_.cpu_processor_pct, [Globalization.NumberStyles]::Float, $inv, [ref]$v)) { $v }
        })
        $idleVals = @($cpuSamples | ForEach-Object {
            $v = 0.0
            if ([double]::TryParse($_.cpu_idle_pct, [Globalization.NumberStyles]::Float, $inv, [ref]$v)) { $v }
        })
        $hostCpuStats = [ordered]@{
            samples_count       = $cpuSamples.Count
            cpu_busy_mean_pct   = if ($procTimeVals.Count -gt 0) { [math]::Round(($procTimeVals | Measure-Object -Average).Average, 2) } else { $null }
            cpu_busy_max_pct    = if ($procTimeVals.Count -gt 0) { [math]::Round(($procTimeVals | Measure-Object -Maximum).Maximum, 2) } else { $null }
            cpu_idle_mean_pct   = if ($idleVals.Count -gt 0) { [math]::Round(($idleVals | Measure-Object -Average).Average, 2) } else { $null }
            cpu_idle_min_pct    = if ($idleVals.Count -gt 0) { [math]::Round(($idleVals | Measure-Object -Minimum).Minimum, 2) } else { $null }
        }

        $imgMeta = Get-ImageVersionsMetadata
        $runMeta = New-ResultMetadata -Scope $runTag -LlmModel $llmModel -ImageMeta $imgMeta -LlmCalled $false

        $calmObj = [ordered]@{
            not_calm                     = $isNotCalm
            calm_before                  = $calmInfo.Calm
            calm_wait_sec                = $calmInfo.WaitedSec
            calm_last_total_cpu_pct      = $calmInfo.LastTotalCpu
            threshold_total_cpu_pct      = 5.0
            consecutive_samples_required = 2
            max_wait_sec                 = 60
            post_calm_sleep_sec          = 15
        }

        $hostMonitorObj = [ordered]@{
            metadata                  = $runMeta
            run_tag                   = $runTag
            scenario                  = $scName
            repeat                    = $r
            rotation_index            = $rotIdx
            rotation_order            = $rotNames
            not_calm                  = $isNotCalm
            calm_info                 = $calmObj
            window_started_at         = $runStart.ToString('yyyy-MM-ddTHH:mm:sszzz')
            window_ended_at           = $runEnd.ToString('yyyy-MM-ddTHH:mm:sszzz')
            window_wall_sec           = $wallSec
            logical_cores             = $logicalCores
            host_cpu_idle_before_pct  = $idleBefore
            host_memory_before        = $memBefore
            host_memory_after         = $memAfter
            host_cpu_1s_csv           = "$runTag-host-cpu.csv"
            container_stats_csv       = "$runTag-container-stats.csv"
            host_cpu_1s_summary       = $hostCpuStats
            top_5_processes_note      = 'Delta TotalProcessorTime selama jendela run (Idle PID 0 dikecualikan; proses yang selesai sebelum akhir run tidak termasuk)'
            top_5_processes_by_cpu    = $top5Cpu
        }
        ($hostMonitorObj | ConvertTo-Json -Depth 10) | Set-Content -Path $hostMonitorJson -Encoding utf8

        if (-not (Test-Path $jsonHost)) {
            $abortedMsg = "ABORT: File hasil k6 tidak terbentuk untuk $runTag (exit=$k6Exit). Output: $(Mask-Secrets ($k6Out -join ' '))"
            break
        }

        $summary = Get-Content $jsonHost -Raw | ConvertFrom-Json
        # Hapus setup_data agar token dan email tidak pernah tersimpan
        if ($summary.PSObject.Properties['setup_data']) {
            $summary.PSObject.Properties.Remove('setup_data')
        }

        $summary | Add-Member -MemberType NoteProperty -Name 'metadata' -Value $runMeta -Force
        $summary | Add-Member -MemberType NoteProperty -Name 'not_calm' -Value $isNotCalm -Force
        $summary | Add-Member -MemberType NoteProperty -Name 'calm_info' -Value $calmObj -Force
        $summary | Add-Member -MemberType NoteProperty -Name 'protocol' -Value ([ordered]@{
            scenario       = $scName
            target         = $sc.Target
            rate_rps       = 100
            duration_sec   = $sc.DurationSec
            warmup_sec     = $warmupSec
            repeat         = $r
            rotation_index = $rotIdx
            rotation_order = $rotNames
            started_at     = $runStart.ToString('yyyy-MM-ddTHH:mm:sszzz')
            ended_at       = $runEnd.ToString('yyyy-MM-ddTHH:mm:sszzz')
            wall_sec       = $wallSec
            k6_exit_code   = $k6Exit
        }) -Force
        $summary | Add-Member -MemberType NoteProperty -Name 'host_monitor' -Value ([ordered]@{
            host_cpu_idle_before_pct = $idleBefore
            host_memory_before       = $memBefore
            host_memory_after        = $memAfter
            host_cpu_1s_summary      = $hostCpuStats
            top_5_processes_by_cpu   = $top5Cpu
            host_monitor_file        = "$runTag-host-monitor.json"
            host_cpu_1s_csv          = "$runTag-host-cpu.csv"
            container_stats_csv      = "$runTag-container-stats.csv"
        }) -Force
        ($summary | ConvertTo-Json -Depth 10) | Set-Content -Path $jsonHost -Encoding utf8

        $m = $summary.metrics
        $p50 = Get-K6MetricValue $m 'main_duration' 'p(50)'
        if ($p50 -eq 0) { $p50 = Get-K6MetricValue $m 'main_duration' 'med' }
        $p95 = Get-K6MetricValue $m 'main_duration' 'p(95)'
        $reqs = [int](Get-K6MetricValue $m 'main_reqs' 'count')
        $errRate = Get-K6MetricValue $m 'main_failed' 'value'
        if ($errRate -eq 0) { $errRate = Get-K6MetricValue $m 'main_failed' 'rate' }
        $dropped = [int](Get-K6MetricValue $m 'dropped_iterations' 'count')

        Write-Host ("  [{0}] reqs={1} p50={2:N2}ms p95={3:N2}ms err={4:N2}% dropped={5} not_calm={6} cpu_busy_mean={7}% free_mem={8}MiB" -f `
            $runTag, $reqs, $p50, $p95, ($errRate * 100.0), $dropped, $isNotCalm, $hostCpuStats.cpu_busy_mean_pct, $memBefore.free_mem_mib)

        # Jeda antar run mengikuti run-perf.ps1 V1 (Start-Sleep -Seconds 2) selain Wait-ContainersCalm
        Start-Sleep -Seconds 2

        $healthAfter = Test-StackReady
        if (-not $healthAfter.Ok) {
            $abortedMsg = "ABORT: Stack tidak healthy setelah ${runTag}: $($healthAfter.Reasons -join '; ')"
            break
        }
        if ($k6Exit -eq 99 -or $errRate -gt 0.20) {
            $abortedMsg = ("ABORT: Error rate melampaui 20% ({0:N2}%) pada {1} (exit={2})" -f ($errRate * 100.0), $runTag, $k6Exit)
            break
        }
    }

    if ($abortedMsg) {
        Write-Warning $abortedMsg
        break
    }
}

Write-Host "`n=== Menghitung ringkasan dari data mentah ==="
& $summaryScript -DataDir $outDir

if ($abortedMsg) {
    Write-Error $abortedMsg
    exit 1
}
Write-Host "Selesai. Seluruh data mentah dan ringkasan berada di $outDir"
