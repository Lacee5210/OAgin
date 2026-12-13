[CmdletBinding()]
param(
    [string]$SdkRoot = (Join-Path $env:LOCALAPPDATA 'Android\Sdk'),
    [string]$Msys2Root = 'C:\msys64',
    [string]$Xash3dSourceDir = '',
    [string]$GzdoomCommit = '',
    [ValidateRange(1,32)][int]$Jobs = 2,
    [switch]$PreflightOnly,
    [switch]$AssembleApk
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (-not [Environment]::Is64BitOperatingSystem) { throw '64-bit Windows is required.' }
$osBuild = [int](Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop).BuildNumber
if ($osBuild -lt 22000) { throw "Windows 11 (build 22000 or newer) is required; detected build $osBuild." }
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$Bash = Join-Path $Msys2Root 'usr\bin\bash.exe'
if (-not (Test-Path $Bash)) { throw "MSYS2 Bash not found: $Bash. Run Bootstrap-OAginWindowsArm64.ps1 first." }
if (-not (Test-Path (Join-Path $SdkRoot 'ndk\28.2.13676358\source.properties'))) {
    throw "Android NDK r28c is missing under $SdkRoot. Run the Windows bootstrap script."
}
if (-not (Test-Path (Join-Path $SdkRoot 'platforms\android-36\android.jar'))) {
    throw "Android SDK Platform 36 is missing under $SdkRoot. Run the Windows bootstrap script."
}

function Convert-ToMsysPath([string]$Path) {
    $full = [IO.Path]::GetFullPath($Path)
    if ($full -notmatch '^([A-Za-z]):\\(.*)$') { throw "Expected a local drive path, got: $full" }
    return '/' + $Matches[1].ToLowerInvariant() + '/' + ($Matches[2] -replace '\\','/')
}

function Convert-ToWindowsForwardPath([string]$Path) {
    return [IO.Path]::GetFullPath($Path).Replace('\','/')
}

function Quote-Bash([string]$Value) {
    return "'" + ($Value -replace "'", "'\''") + "'"
}

function Resolve-Jdk21 {
    $candidates = @()
    if ($env:JAVA_HOME) { $candidates += $env:JAVA_HOME }
    $javaCommand = Get-Command java.exe -ErrorAction SilentlyContinue
    if ($javaCommand) {
        $candidates += (Split-Path (Split-Path $javaCommand.Source -Parent) -Parent)
    }
    foreach ($base in @(
        (Join-Path $env:ProgramFiles 'Eclipse Adoptium'),
        (Join-Path $env:ProgramFiles 'Microsoft'),
        (Join-Path $env:ProgramFiles 'Java'),
        (Join-Path $env:ProgramFiles 'Android\Android Studio\jbr')
    )) {
        if (Test-Path $base) {
            $candidates += Get-ChildItem -Path $base -Directory -ErrorAction SilentlyContinue |
                Where-Object { $_.Name -match '(^|[^0-9])21([^0-9]|$)|jdk-21|jbr' } |
                ForEach-Object { $_.FullName }
            if ((Split-Path $base -Leaf) -eq 'jbr') { $candidates += $base }
        }
    }
    foreach ($home in ($candidates | Select-Object -Unique)) {
        $java = Join-Path $home 'bin\java.exe'
        $javac = Join-Path $home 'bin\javac.exe'
        if (-not (Test-Path $java) -or -not (Test-Path $javac)) { continue }
        $versionText = (& $java -version 2>&1 | Out-String)
        if ($versionText -match 'version "21\.') { return (Resolve-Path $home).Path }
    }
    return $null
}

$env:MSYSTEM = 'UCRT64'
$env:CHERE_INVOKING = 'yes'
$env:MSYS2_PATH_TYPE = 'inherit'
$jdkHome = Resolve-Jdk21
if (-not $jdkHome) { throw 'JDK 21 not found. Run Bootstrap-OAginWindowsArm64.ps1 or install Temurin 21.' }
# Forward-slash drive paths are understood by MSYS2 and remain valid for native
# Windows Java/Gradle/CMake processes launched from the MSYS2 shell.
$env:JAVA_HOME = Convert-ToWindowsForwardPath $jdkHome
$env:Path = (Join-Path $jdkHome 'bin') + ';' + $env:Path
$env:ANDROID_SDK_ROOT = Convert-ToWindowsForwardPath $SdkRoot
$env:ANDROID_HOME = $env:ANDROID_SDK_ROOT
$env:ANDROID_NDK_R27 = Convert-ToWindowsForwardPath (Join-Path $SdkRoot 'ndk\27.2.12479018')
$env:ANDROID_NDK_OPENJK = Convert-ToWindowsForwardPath (Join-Path $SdkRoot 'ndk\28.2.13676358')
$env:ANDROID_NDK_XASH = Convert-ToWindowsForwardPath (Join-Path $SdkRoot 'ndk\29.0.14206865')
$env:ANDROID_NDK_HOME = $env:ANDROID_NDK_OPENJK
$env:ANDROID_NDK_ROOT = $env:ANDROID_NDK_OPENJK
$env:OAGIN_BUILD_JOBS = [string]$Jobs
$env:JOBS = [string]$Jobs
$env:CMAKE_BUILD_PARALLEL_LEVEL = [string]$Jobs
$env:OAGIN_ROOT_WIN = $ProjectRoot
$env:OAGIN_GZDOOM_COMMIT = $GzdoomCommit
$env:XASH3D_SOURCE_DIR = if ($Xash3dSourceDir) { Convert-ToWindowsForwardPath $Xash3dSourceDir } else { '' }

$rootPosix = Convert-ToMsysPath $ProjectRoot
$command = "cd $(Quote-Bash $rootPosix) && bash scripts/verify_android_builder_env.sh"
Write-Host "OAgin source: $ProjectRoot"
Write-Host "Android SDK:  $SdkRoot"
Write-Host "Build host:   Windows 11 x64 / MSYS2 UCRT64 / Android NDK windows-x86_64"
Write-Host "Build jobs:   $Jobs"

& $Bash --login -c $command
if ($LASTEXITCODE -ne 0) { throw "OAgin Windows build preflight failed (exit $LASTEXITCODE)." }
if ($PreflightOnly) {
    Write-Host 'PASS: Windows host / SDK / NDK preflight completed. No engine compilation was started.' -ForegroundColor Green
    exit 0
}

if ([string]::IsNullOrWhiteSpace($GzdoomCommit) -or $GzdoomCommit -notmatch '^[0-9a-fA-F]{40}$') {
    throw 'Set -GzdoomCommit to the reviewed 40-character GZDoom Android-port commit.'
}
if ([string]::IsNullOrWhiteSpace($Xash3dSourceDir) -or -not (Test-Path (Join-Path $Xash3dSourceDir '.git'))) {
    throw 'Set -Xash3dSourceDir to a full recursive Xash3D FWGS Git checkout (not the uploaded ZIP snapshot).'
}
$env:OAGIN_NATIVE_ONLY = if ($AssembleApk) { '0' } else { '1' }
$command = "cd $(Quote-Bash $rootPosix) && bash scripts/build_oagin_all_arm64.sh"
Write-Host 'Starting the 11 currently integrated native ARM64 engine build paths...' -ForegroundColor Cyan
& $Bash --login -c $command
if ($LASTEXITCODE -ne 0) { throw "OAgin ARM64 build failed (exit $LASTEXITCODE). See the first compiler or verifier error above." }
Write-Host 'PASS: OAgin native ARM64 build pipeline completed.' -ForegroundColor Green
if (-not $AssembleApk) { Write-Host 'Native libraries were built and staged. APK packaging was intentionally skipped.' }
