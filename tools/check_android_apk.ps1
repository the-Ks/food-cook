param(
  [string]$ApkPath = ''
)

$ErrorActionPreference = 'Stop'

$repoRoot = (Join-Path $PSScriptRoot '..' | Resolve-Path -ErrorAction Stop).Path
if ([string]::IsNullOrWhiteSpace($ApkPath)) {
  $ApkPath = Join-Path $repoRoot 'android\app\build\outputs\apk\debug\app-debug.apk'
}
$ApkPath = [System.IO.Path]::GetFullPath($ApkPath)
if (-not (Test-Path -LiteralPath $ApkPath)) {
  throw "Android APK was not found at $ApkPath."
}

Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [System.IO.Compression.ZipFile]::OpenRead($ApkPath)
try {
  function Read-ApkTextEntry([string]$EntryName) {
    $entry = $archive.GetEntry($EntryName)
    if (-not $entry) {
      throw "APK is missing $EntryName."
    }
    $reader = [System.IO.StreamReader]::new($entry.Open())
    try {
      return $reader.ReadToEnd()
    }
    finally {
      $reader.Dispose()
    }
  }

  $capacitorConfigText = Read-ApkTextEntry 'assets/capacitor.config.json'
  $capacitorConfig = $capacitorConfigText | ConvertFrom-Json
  if ($capacitorConfig.server.androidScheme -ne 'https') {
    throw 'Distributable APK must keep Capacitor androidScheme=https.'
  }
  if ($capacitorConfig.server.url -or $capacitorConfig.server.cleartext -eq $true -or $capacitorConfig.android.allowMixedContent -eq $true) {
    throw 'Distributable APK contains a development server URL or relaxed network setting.'
  }

  $sensitivePattern = '10\.0\.2\.2|sk-[A-Za-z0-9_-]{12,}'
  if ($capacitorConfigText -match $sensitivePattern) {
    throw 'Distributable APK config contains an emulator address or API key.'
  }
  foreach ($entry in $archive.Entries) {
    if ($entry.FullName -notmatch '^assets/public/.+\.(html|js|json)$') { continue }
    $reader = [System.IO.StreamReader]::new($entry.Open())
    try {
      if ($reader.ReadToEnd() -match $sensitivePattern) {
        throw "Distributable APK asset contains an emulator address or API key: $($entry.FullName)"
      }
    }
    finally {
      $reader.Dispose()
    }
  }
}
finally {
  $archive.Dispose()
}

Write-Output "Android APK safety check passed: $ApkPath"
