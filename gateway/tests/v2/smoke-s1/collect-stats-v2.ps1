param(
    [Parameter(Mandatory = $true)][string]$CsvPath,
    [Parameter(Mandatory = $true)][string]$CommitHash,
    [Parameter(Mandatory = $true)][string]$LlmModel,
    [Parameter(Mandatory = $true)][string]$ImagesSummary
)

function CsvEscape([string]$Value) {
    if ($null -eq $Value) { return '""' }
    $escaped = $Value.Replace('"', '""')
    return "`"$escaped`""
}

if (-not (Test-Path $CsvPath)) {
    "timestamp_utc,container,cpu_perc,mem_usage,mem_perc,commit_hash,llm_model,images_summary" | Set-Content -Path $CsvPath -Encoding utf8
}

$metaSuffix = "," + (CsvEscape $CommitHash) + "," + (CsvEscape $LlmModel) + "," + (CsvEscape $ImagesSummary)

while ($true) {
    $ts = [DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ')
    $lines = @(docker stats --no-stream --format "{{.Name}},{{.CPUPerc}},{{.MemUsage}},{{.MemPerc}}" 2>$null)
    foreach ($l in $lines) {
        if ($l) {
            "$ts,$l$metaSuffix" | Add-Content -Path $CsvPath -Encoding utf8
        }
    }
    Start-Sleep -Seconds 2
}
