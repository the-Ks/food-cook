$ErrorActionPreference = 'Stop'

$androidDir = Join-Path $PSScriptRoot '..\android' | Resolve-Path -ErrorAction Stop
$gradleWrapper = Join-Path $androidDir 'gradlew.bat'

if (-not (Get-Command java -ErrorAction SilentlyContinue)) {
  $javaFromHome = if ($env:JAVA_HOME) { Join-Path $env:JAVA_HOME 'bin\java.exe' } else { $null }
  if ($javaFromHome -and (Test-Path -LiteralPath $javaFromHome)) {
    $env:Path = "$(Split-Path -Parent $javaFromHome);$env:Path"
  }
  else {
    throw "Java was not found. Install the Android Studio JDK or JDK 17+, then set JAVA_HOME."
  }
}

$sdkCandidates = @(
  $env:ANDROID_HOME,
  $env:ANDROID_SDK_ROOT,
  (Join-Path $env:LOCALAPPDATA 'Android\Sdk')
) | Where-Object { $_ -and (Test-Path -LiteralPath $_) }
$localProperties = Join-Path $androidDir 'local.properties'
if (-not $sdkCandidates -and -not (Test-Path -LiteralPath $localProperties)) {
  throw "Android SDK was not found. Install Android Studio/SDK or set sdk.dir in android\local.properties."
}

if (-not (Test-Path -LiteralPath $gradleWrapper)) {
  throw "Android Gradle wrapper not found at $gradleWrapper. Run 'npm run mobile:add' first."
}

$apk = Join-Path $androidDir 'app\build\outputs\apk\debug\app-debug.apk'

& $gradleWrapper '-p' $androidDir 'assembleDebug'
if ($LASTEXITCODE -ne 0) {
  throw "Android debug build failed with exit code $LASTEXITCODE."
}

if (-not (Test-Path -LiteralPath $apk)) {
  throw "Android build completed but APK was not found at $apk."
}

& (Join-Path $PSScriptRoot 'check_android_apk.ps1') -ApkPath $apk
if ($LASTEXITCODE -ne 0) {
  throw "Android APK safety check failed with exit code $LASTEXITCODE."
}

Write-Output "APK: $([System.IO.Path]::GetFullPath($apk))"
