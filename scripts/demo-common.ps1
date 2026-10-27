$DemoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$DemoLogDir = Join-Path $DemoRoot 'logs\demo'
$DemoStatePath = Join-Path $DemoLogDir 'state.json'
$DemoPython = Join-Path $DemoRoot '.venv\Scripts\python.exe'

function Test-DemoHttp([string]$Address) {
    try {
        $response = Invoke-WebRequest -Uri $Address -UseBasicParsing -TimeoutSec 7
        return [int]$response.StatusCode -eq 200
    } catch { return $false }
}

function Read-DemoState {
    if (-not (Test-Path -LiteralPath $DemoStatePath)) { return $null }
    try { return Get-Content -LiteralPath $DemoStatePath -Raw | ConvertFrom-Json }
    catch { return $null }
}

function Test-DemoOwnedProcess($ProcessId, $StartTicks, [string]$CommandMarker) {
    if (-not $ProcessId -or -not $StartTicks) { return $false }
    $process = Get-Process -Id ([int]$ProcessId) -ErrorAction SilentlyContinue
    if (-not $process) { return $false }
    try {
        if ($process.StartTime.ToUniversalTime().Ticks -ne [long]$StartTicks) { return $false }
        $details = Get-CimInstance Win32_Process -Filter "ProcessId=$([int]$ProcessId)"
        return [bool]($details -and $details.CommandLine -like "*$CommandMarker*")
    } catch { return $false }
}

function Get-DemoStamp($Process) {
    return $Process.StartTime.ToUniversalTime().Ticks
}

function Write-DemoState($State) {
    New-Item -ItemType Directory -Path $DemoLogDir -Force | Out-Null
    $temporary = "$DemoStatePath.tmp"
    $State | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $temporary -Encoding utf8
    Move-Item -LiteralPath $temporary -Destination $DemoStatePath -Force
}
