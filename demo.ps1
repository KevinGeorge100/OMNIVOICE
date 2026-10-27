param(
    [switch]$Reset,
    [int]$Port = 8000,
    [switch]$NoBrowser,
    [switch]$SkipCarrierUpdate
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'scripts\demo-common.ps1')
Set-Location -LiteralPath $DemoRoot
$envFile = Join-Path $DemoRoot '.env'
if (-not (Test-Path -LiteralPath $DemoPython -PathType Leaf)) { throw 'Python venv missing: .venv\Scripts\python.exe' }
if (-not (Test-Path -LiteralPath $envFile -PathType Leaf)) { throw 'Private .env is missing.' }
if (-not (Test-Path -LiteralPath (Join-Path $DemoRoot 'models\silero_vad.onnx'))) {
    throw 'Silero VAD model is missing.'
}
$cloudflared = Get-Command cloudflared -ErrorAction SilentlyContinue
if (-not $cloudflared) { throw 'cloudflared is missing from PATH.' }

$prior = Read-DemoState
if ($prior) {
    $owned = (Test-DemoOwnedProcess $prior.backend_pid $prior.backend_started 'omnivoice.cli') -or
        (Test-DemoOwnedProcess $prior.tunnel_pid $prior.tunnel_started 'cloudflared')
    if ($owned) {
        if (-not $Reset) {
            Write-Host 'A demo.ps1 session is already recorded. Checking it instead of starting duplicates.'
            & (Join-Path $DemoRoot 'demo-status.ps1')
            exit $LASTEXITCODE
        }
        $activeCheck = & $DemoPython (Join-Path $DemoRoot 'scripts\demo_control.py') active `
            --env-file $envFile
        if ($LASTEXITCODE -ne 0) { throw ($activeCheck -join ' ') }
        & (Join-Path $DemoRoot 'demo-stop.ps1')
    } else {
        Remove-Item -LiteralPath $DemoStatePath -Force -ErrorAction SilentlyContinue
    }
}

$config = & $DemoPython (Join-Path $DemoRoot 'scripts\demo_control.py') check --env-file $envFile
if ($LASTEXITCODE -ne 0) { throw ($config -join ' ') }
Write-Host '[OK] Python, database, Gnani, Groq and Vobiz line'
if ($Reset) {
    $result = & $DemoPython (Join-Path $DemoRoot 'scripts\demo_control.py') reset --env-file $envFile
    if ($LASTEXITCODE -ne 0) { throw ($result -join ' ') }
    Write-Host '[OK] Marked demo fixture refreshed without deleting call evidence'
}
$fixtureCheck = & $DemoPython (Join-Path $DemoRoot 'scripts\demo_control.py') fixture `
    --env-file $envFile
if ($LASTEXITCODE -ne 0) { throw ($fixtureCheck -join ' ') }

if ($Port -lt 1 -or $Port -gt 65535) { throw 'Invalid local port.' }
$chosen = $null
foreach ($candidate in $Port..([Math]::Min($Port + 10, 65535))) {
    $listener = Get-NetTCPConnection -LocalPort $candidate -State Listen -ErrorAction SilentlyContinue
    if (-not $listener) { $chosen = $candidate; break }
}
if (-not $chosen) { throw 'No free demo port found in the selected range.' }
if ($chosen -ne $Port) { Write-Host "Port $Port is occupied; using $chosen without touching its process." }
$local = "http://127.0.0.1:$chosen"
New-Item -ItemType Directory -Path $DemoLogDir -Force | Out-Null
$runId = Get-Date -Format 'yyyyMMdd-HHmmss'
$tunnelOut = Join-Path $DemoLogDir "$runId-cloudflared.out.log"
$tunnelErr = Join-Path $DemoLogDir "$runId-cloudflared.err.log"
$backendOut = Join-Path $DemoLogDir "$runId-backend.out.log"
$backendErr = Join-Path $DemoLogDir "$runId-backend.err.log"
$preflightLog = Join-Path $DemoLogDir "$runId-preflight.log"
$tunnel = $null
$backend = $null
$origin = $null

try {
    $tunnel = Start-Process -FilePath $cloudflared.Source -ArgumentList @(
        'tunnel', '--url', $local, '--no-autoupdate', '--loglevel', 'info'
    ) -WindowStyle Hidden -PassThru -RedirectStandardOutput $tunnelOut -RedirectStandardError $tunnelErr
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        Start-Sleep -Seconds 1
        if ($tunnel.HasExited) { break }
        $messages = ''
        if (Test-Path -LiteralPath $tunnelErr) { $messages += Get-Content -LiteralPath $tunnelErr -Raw }
        if (Test-Path -LiteralPath $tunnelOut) { $messages += Get-Content -LiteralPath $tunnelOut -Raw }
        # Cloudflare logs api.trycloudflare.com first; it is not the assigned tunnel.
        $matches = @([regex]::Matches($messages, 'https://([a-z0-9-]+)\.trycloudflare\.com') |
            Where-Object { $_.Groups[1].Value -ne 'api' })
        if ($matches.Count -gt 0) { $origin = $matches[-1].Value; break }
    }
    if ($origin) { Write-Host "[OK] Cloudflare host: $(([uri]$origin).Host)" }
    else { Write-Host '[BLOCKED] Cloudflare did not provide a usable hostname.' }

    $oldOrigin = [Environment]::GetEnvironmentVariable('OMNI_PUBLIC_BASE_URL', 'Process')
    try {
        # The child inherits the current origin. The private .env remains untouched.
        $env:OMNI_PUBLIC_BASE_URL = if ($origin) { $origin } else { '' }
        $backend = Start-Process -FilePath $DemoPython -ArgumentList @(
            '-m', 'omnivoice.cli', 'serve', '--host', '127.0.0.1', '--port', "$chosen",
            '--env-file', "`"$envFile`""
        ) -WorkingDirectory $DemoRoot -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput $backendOut -RedirectStandardError $backendErr
    } finally {
        [Environment]::SetEnvironmentVariable('OMNI_PUBLIC_BASE_URL', $oldOrigin, 'Process')
    }
    $localReady = $false
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        if ($backend.HasExited) { break }
        if ((Test-DemoHttp "$local/healthz") -and (Test-DemoHttp "$local/readyz")) {
            $localReady = $true
            break
        }
        Start-Sleep -Seconds 1
    }
    if (-not $localReady) { throw "Local backend failed; inspect $backendErr" }
    Write-Host '[OK] Local health and readiness'

    $state = [ordered]@{
        port = $chosen
        public_origin = $origin
        backend_pid = $backend.Id
        backend_started = Get-DemoStamp $backend
        tunnel_pid = if ($tunnel -and -not $tunnel.HasExited) { $tunnel.Id } else { $null }
        tunnel_started = if ($tunnel -and -not $tunnel.HasExited) { Get-DemoStamp $tunnel } else { $null }
        database_status = 'READY'
        provider_status = 'CONFIGURED'
        line_status = 'READY'
        carrier_status = 'MANUAL UPDATE'
        backend_log = $backendErr
        tunnel_log = $tunnelErr
        preflight_log = $preflightLog
    }
    Write-DemoState $state
    if (-not $NoBrowser) {
        try { Start-Process $local | Out-Null; Write-Host '[OK] Operations Console opened' }
        catch { Write-Host "[WARN] Open the Console manually at $local" }
    }

    if (-not $origin) {
        Write-Host 'LOCAL DEMO READY; PUBLIC PSTN DEMO BLOCKED.'
        Write-Host "Cloudflare log: $tunnelErr"
        exit 1
    }
    $publicReady = $false
    for ($attempt = 0; $attempt -lt 15; $attempt++) {
        if ((Test-DemoHttp "$origin/healthz") -and (Test-DemoHttp "$origin/readyz")) {
            $publicReady = $true
            break
        }
        Start-Sleep -Seconds 2
    }
    if (-not $publicReady) {
        Write-Host 'LOCAL DEMO READY; PUBLIC PSTN DEMO BLOCKED.'
        Write-Host "Cloudflare log: $tunnelErr"
        exit 1
    }
    Write-Host '[OK] Public health and readiness'

    $preflightPassed = $false
    for ($attempt = 1; $attempt -le 3; $attempt++) {
        & $DemoPython (Join-Path $DemoRoot 'scripts\vobiz_demo_preflight.py') `
            --env-file $envFile --public-base $origin --local-base $local `
            --require-business-demo *> $preflightLog
        if ($LASTEXITCODE -eq 0) { $preflightPassed = $true; break }
        if ($attempt -lt 3) { Start-Sleep -Seconds 2 }
    }
    if (-not $preflightPassed) {
        Write-Host 'LOCAL DEMO READY; VOBIZ PREFLIGHT BLOCKED.'
        Write-Host "Preflight log: $preflightLog"
        exit 1
    }
    Write-Host '[OK] Vobiz webhook, WSS and synthetic fixture preflight'

    $mode = if ($SkipCarrierUpdate) { 'carrier' } else { 'carrier-update' }
    $carrierResult = & $DemoPython (Join-Path $DemoRoot 'scripts\demo_control.py') $mode `
        --env-file $envFile --origin $origin
    if ($LASTEXITCODE -ne 0) { throw 'Vobiz Answer URL check failed safely.' }
    $state.carrier_status = ($carrierResult -join ' ') -replace '^CARRIER: ', ''
    Write-DemoState $state
    if ($state.carrier_status -eq 'READY') {
        Write-Host '[OK] Vobiz Answer URL matches the current public hostname'
        Write-Host 'OMNIVOICE DEMO READY'
    } elseif ($state.carrier_status -eq 'MANUAL_UPDATE') {
        if ($SkipCarrierUpdate) {
            Write-Host 'Vobiz update intentionally skipped; clipboard was not changed.'
        } else {
            Write-Host 'Vobiz Answer URL copied to clipboard.'
            Write-Host 'MANUAL STEP REQUIRED: Paste the clipboard URL into the Vobiz Answer URL field and save.'
        }
        Write-Host 'LOCAL DEMO READY; PSTN DEMO AWAITS VOBIZ UPDATE.'
    } else {
        Write-Host 'LOCAL DEMO READY; VOBIZ URL UPDATE BLOCKED (clipboard unavailable).'
    }
    Write-Host "LOCAL: $local"
    Write-Host "PUBLIC HOST: $(([uri]$origin).Host)"
    Write-Host 'Run .\demo-status.ps1 to recheck; .\demo-stop.ps1 stops only demo-owned processes.'
    if ($state.carrier_status -ne 'READY') { exit 1 }
} catch {
    Write-Host 'DEMO START FAILED. No credentials or protected URLs were printed.'
    if ($backendErr) { Write-Host "Backend log: $backendErr" }
    if ($tunnelErr) { Write-Host "Tunnel log: $tunnelErr" }
    if ($backend -and -not $backend.HasExited -and -not (Read-DemoState)) {
        Stop-Process -Id $backend.Id -ErrorAction SilentlyContinue
    }
    if ($tunnel -and -not $tunnel.HasExited -and -not (Read-DemoState)) {
        Stop-Process -Id $tunnel.Id -ErrorAction SilentlyContinue
    }
    exit 1
}
