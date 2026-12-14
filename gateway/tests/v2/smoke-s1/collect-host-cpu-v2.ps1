param(
    [Parameter(Mandatory = $true)][string]$CsvPath,
    [Parameter(Mandatory = $true)][string]$CommitHash,
    [Parameter(Mandatory = $true)][string]$LlmModel,
    [Parameter(Mandatory = $true)][string]$ImagesSummary
)

$inv = [Globalization.CultureInfo]::InvariantCulture

function CsvEscape([string]$Value) {
    if ($null -eq $Value) { return '""' }
    $escaped = $Value.Replace('"', '""')
    return "`"$escaped`""
}

if (-not (Test-Path $CsvPath)) {
    "timestamp_local,timestamp_utc,cpu_processor_pct,cpu_idle_pct,commit_hash,llm_model,images_summary" | Set-Content -Path $CsvPath -Encoding utf8
}

$metaSuffix = "," + (CsvEscape $CommitHash) + "," + (CsvEscape $LlmModel) + "," + (CsvEscape $ImagesSummary)
$counters = @('\Processor(_Total)\% Processor Time', '\Processor(_Total)\% Idle Time')

while ($true) {
    try {
        $res = Get-Counter -Counter $counters -SampleInterval 1 -MaxSamples 1 -ErrorAction Stop
        $tsLocal = [DateTimeOffset]::Now.ToString('yyyy-MM-ddTHH:mm:ss.fffzzz')
        $tsUtc = [DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ss.fffZ')
        $procPct = ''
        $idlePct = ''
        foreach ($s in $res.CounterSamples) {
            $val = [math]::Round([double]$s.CookedValue, 2).ToString($inv)
            if ($s.Path -like '*% processor time') {
                $procPct = $val
            }
            elseif ($s.Path -like '*% idle time') {
                $idlePct = $val
            }
        }
        "$tsLocal,$tsUtc,$procPct,$idlePct$metaSuffix" | Add-Content -Path $CsvPath -Encoding utf8
    }
    catch {
        Start-Sleep -Seconds 1
    }
}
