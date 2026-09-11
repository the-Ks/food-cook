param(
  [string]$Target = 'emulator-5554',
  [string]$LiveReloadHost = '10.0.2.2',
  [int]$Port = 4173
)

$ErrorActionPreference = 'Stop'

if (-not (Get-Command npx.cmd -ErrorAction SilentlyContinue)) {
  throw 'npx.cmd was not found. Install Node.js and the project dependencies first.'
}

$healthUri = "http://127.0.0.1:$Port/health"
try {
  $health = Invoke-RestMethod -Uri $healthUri -TimeoutSec 5
}
catch {
  throw "Food-Cook development server is not running at $healthUri. Start 'python tools/vision_proxy_server.py' first."
}
if (-not $health.ok) {
  throw "Food-Cook development server health check failed at $healthUri."
}

$runExitCode = 0
try {
  & npx.cmd 'cap' 'run' 'android' '--live-reload' '--host' $LiveReloadHost '--port' $Port '--target' $Target
  $runExitCode = $LASTEXITCODE
}
finally {
  # Capacitor temporarily writes server.url for live reload. Always restore the
  # generated Android assets so a later distributable APK cannot inherit it.
  & npx.cmd 'cap' 'sync' 'android'
  if ($LASTEXITCODE -ne 0) {
    Write-Warning 'Capacitor sync could not restore generated Android assets. Run npm run mobile:sync before building an APK.'
  }
}

if ($runExitCode -ne 0) {
  throw "Android emulator deployment failed with exit code $runExitCode."
}
