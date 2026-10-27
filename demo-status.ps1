$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'scripts\demo-common.ps1')
$state = Read-DemoState
Write-Host 'OMNIVOICE FINAL DEMO STATUS'
if (-not $state) {
    Write-Host 'Local backend       NOT STARTED BY demo.ps1'
    Write-Host 'Cloudflare          NOT STARTED BY demo.ps1'
    Write-Host 'Run .\demo.ps1 -Reset'
    exit 1
}
$local = "http://127.0.0.1:$($state.port)"
$settingsCheck = & $DemoPython (Join-Path $DemoRoot 'scripts\demo_control.py') check `
    --env-file (Join-Path $DemoRoot '.env')
$settingsReady = $LASTEXITCODE -eq 0 -and $settingsCheck -match '^READY:'
$fixtureCheck = & $DemoPython (Join-Path $DemoRoot 'scripts\demo_control.py') fixture `
    --env-file (Join-Path $DemoRoot '.env')
$fixtureReady = $LASTEXITCODE -eq 0 -and $fixtureCheck -match '^READY:'
$backend = (Test-DemoOwnedProcess $state.backend_pid $state.backend_started 'omnivoice.cli') -and
    (Test-DemoHttp "$local/healthz") -and (Test-DemoHttp "$local/readyz")
$tunnel = Test-DemoOwnedProcess $state.tunnel_pid $state.tunnel_started 'cloudflared'
$public = $tunnel -and $state.public_origin -and (Test-DemoHttp "$($state.public_origin)/healthz") -and
    (Test-DemoHttp "$($state.public_origin)/readyz")
Write-Host "Local backend       $(if($backend){'READY'}else{'BLOCKED'})"
Write-Host "Database            $(if($settingsReady){'READY'}else{'BLOCKED'})"
Write-Host "Gnani STT           $(if($settingsReady){'CONFIGURED'}else{'BLOCKED'})"
Write-Host "Groq LLM            $(if($settingsReady){'CONFIGURED'}else{'BLOCKED'})"
Write-Host "Gnani TTS           $(if($settingsReady){'CONFIGURED'}else{'BLOCKED'})"
Write-Host "Cloudflare          $(if($tunnel){'READY'}else{'BLOCKED'})"
Write-Host "Public health       $(if($public){'READY'}else{'BLOCKED'})"
Write-Host "Vobiz line          $(if($settingsReady){'READY'}else{'BLOCKED'})"
Write-Host "Demo fixture        $(if($fixtureReady){'READY'}else{'BLOCKED'})"
$carrier = 'MANUAL UPDATE'
if ($public) {
    $result = & $DemoPython (Join-Path $DemoRoot 'scripts\demo_control.py') carrier `
        --env-file (Join-Path $DemoRoot '.env') --origin $state.public_origin
    if ($LASTEXITCODE -eq 0 -and $result -match 'CARRIER: READY') { $carrier = 'READY' }
}
Write-Host "Vobiz Answer URL    $carrier"
Write-Host "Operations Console  $(if($backend -and (Test-DemoHttp "$local/")){'READY'}else{'BLOCKED'})"
Write-Host "LOCAL: $local"
if ($state.public_origin) { Write-Host "PUBLIC HOST: $(([uri]$state.public_origin).Host)" }
if ($settingsReady -and $fixtureReady -and $backend -and $public -and $carrier -eq 'READY') { exit 0 }
exit 1
