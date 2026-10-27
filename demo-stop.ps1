$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'scripts\demo-common.ps1')
$state = Read-DemoState
if (-not $state) {
    Write-Host 'No demo.ps1 processes are recorded. Nothing stopped.'
    exit 0
}
$stopped = 0
if (Test-DemoOwnedProcess $state.backend_pid $state.backend_started 'omnivoice.cli') {
    Stop-Process -Id ([int]$state.backend_pid) -ErrorAction Stop
    $stopped++
}
if (Test-DemoOwnedProcess $state.tunnel_pid $state.tunnel_started 'cloudflared') {
    Stop-Process -Id ([int]$state.tunnel_pid) -ErrorAction Stop
    $stopped++
}
Remove-Item -LiteralPath $DemoStatePath -Force -ErrorAction SilentlyContinue
Write-Host "Demo-owned processes stopped: $stopped. Other processes were untouched."
