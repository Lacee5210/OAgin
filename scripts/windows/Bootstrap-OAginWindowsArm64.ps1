[CmdletBinding()]
param(
    [string]$SdkRoot = (Join-Path $env:LOCALAPPDATA 'Android\Sdk'),
    [string]$Msys2Root = 'C:\msys64',
    [switch]$SkipMsys2Install,
    [switch]$SkipSdkInstall,
    [switch]$SkipNdkInstall,
    [switch]$SkipPackageUpdate
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Write-Step([string]$Message) { Write-Host "`n==> $Message" -ForegroundColor Cyan }
function Stop-With([string]$Message) { throw $Message }

function Resolve-Jdk21 {
    $candidates = @()
    if ($env:JAVA_HOME) { $candidates += $env:JAVA_HOME }
    $javaCommand = Get-Command java.exe -ErrorAction SilentlyContinue
    if ($javaCommand) {
        $candidate = Split-Path (Split-Path $javaCommand.Source -Parent) -Parent
        $candidates += $candidate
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
        if ($versionText -match 'version "21\.') {
            return (Resolve-Path $home).Path
        }
    }
    return $null
}

Write-Step 'Windows 11 / x64 host verification'
if (-not [Environment]::Is64BitOperatingSystem) { Stop-With '64-bit Windows is required.' }
$osBuild = [int](Get-CimInstance -ClassName Win32_OperatingSystem -ErrorAction Stop).BuildNumber
if ($osBuild -lt 22000) { Stop-With "Windows 11 (build 22000 or newer) is required; detected build $osBuild." }
Write-Step 'Install or locate MSYS2 (not WSL)'
$bash = Join-Path $Msys2Root 'usr\bin\bash.exe'
if (-not (Test-Path $bash)) {
    if ($SkipMsys2Install) { Stop-With "MSYS2 Bash not found at $bash. Install MSYS2 x64, then rerun." }
    $winget = Get-Command winget.exe -ErrorAction SilentlyContinue
    if (-not $winget) { Stop-With 'winget was not found. Install MSYS2 manually from https://www.msys2.org/ and rerun with -SkipMsys2Install.' }
    Write-Host 'Installing MSYS2 through WinGet...'
    & winget.exe install --exact --id MSYS2.MSYS2 --accept-package-agreements --accept-source-agreements --silent
    if ($LASTEXITCODE -ne 0) { Stop-With "WinGet could not install MSYS2 (exit $LASTEXITCODE). Install it manually from https://www.msys2.org/." }
}
if (-not (Test-Path $bash)) { Stop-With "MSYS2 Bash is still missing: $bash" }

$env:MSYSTEM = 'UCRT64'
$env:CHERE_INVOKING = 'yes'
$env:MSYS2_PATH_TYPE = 'inherit'
if (-not $SkipPackageUpdate) {
    Write-Step 'Update MSYS2 package database and runtime'
    & $bash --login -c 'pacman --noconfirm -Syu'
    if ($LASTEXITCODE -ne 0) { Stop-With "MSYS2 system update failed (exit $LASTEXITCODE). Reopen PowerShell and rerun the bootstrap." }
    # A second pass completes upgrades that require a fresh MSYS2 process.
    & $bash --login -c 'pacman --noconfirm -Su'
    if ($LASTEXITCODE -ne 0) { Stop-With "MSYS2 follow-up update failed (exit $LASTEXITCODE). Reopen PowerShell and rerun the bootstrap." }
}
Write-Step 'Install native Windows build utilities in MSYS2 UCRT64'
$packages = @(
    'bash', 'coreutils', 'findutils', 'grep', 'sed', 'gawk', 'make', 'perl', 'python',
    'git', 'curl', 'unzip', 'zip', 'tar', 'diffutils', 'patch', 'file', 'binutils',
    'autoconf', 'automake', 'libtool', 'pkgconf', 'which',
    'mingw-w64-ucrt-x86_64-cmake', 'mingw-w64-ucrt-x86_64-ninja',
    'mingw-w64-ucrt-x86_64-gcc'
)
$packageCommand = 'pacman --noconfirm -S --needed ' + ($packages -join ' ')
& $bash --login -c $packageCommand
if ($LASTEXITCODE -ne 0) { Stop-With "MSYS2 package installation failed (exit $LASTEXITCODE)." }

Write-Step 'Locate JDK 21'
$jdkHome = Resolve-Jdk21
if (-not $jdkHome) {
    $winget = Get-Command winget.exe -ErrorAction SilentlyContinue
    if ($winget) {
        Write-Host 'JDK 21 not found; installing Eclipse Temurin 21...'
        & winget.exe install --exact --id EclipseAdoptium.Temurin.21.JDK --accept-package-agreements --accept-source-agreements --silent
        if ($LASTEXITCODE -eq 0) { $jdkHome = Resolve-Jdk21 }
    }
}
if (-not $jdkHome) { Stop-With 'JDK 21 is required. Install Eclipse Temurin 21 (or Android Studio with JBR 21), then rerun this script.' }
$env:JAVA_HOME = $jdkHome
[Environment]::SetEnvironmentVariable('JAVA_HOME', $jdkHome, 'User')
$env:Path = (Join-Path $jdkHome 'bin') + ';' + $env:Path
Write-Host "JAVA_HOME=$jdkHome"

if (-not $SkipSdkInstall) {
    Write-Step 'Install Windows Android SDK command-line tools'
    New-Item -ItemType Directory -Force -Path $SdkRoot | Out-Null
    $sdkManager = Join-Path $SdkRoot 'cmdline-tools\latest\bin\sdkmanager.bat'
    if (-not (Test-Path $sdkManager)) {
        $archive = Join-Path $env:TEMP 'commandlinetools-win-15859902_latest.zip'
        $url = 'https://dl.google.com/android/repository/commandlinetools-win-15859902_latest.zip'
        $expectedSha256 = '90ae805d20434428bffcb699c290860f19bb5f66a67e6b330067e3de801fb04a'
        if (-not (Test-Path $archive)) {
            Invoke-WebRequest -Uri $url -OutFile $archive
        }
        $actualSha256 = (Get-FileHash -Path $archive -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actualSha256 -ne $expectedSha256) {
            Remove-Item -Path $archive -Force -ErrorAction SilentlyContinue
            Stop-With "Android command-line-tools checksum mismatch. Expected $expectedSha256, got $actualSha256."
        }
        $temporary = Join-Path $env:TEMP ('oagin-sdk-tools-' + [Guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Force -Path $temporary | Out-Null
        try {
            Expand-Archive -Path $archive -DestinationPath $temporary -Force
            $source = Join-Path $temporary 'cmdline-tools'
            if (-not (Test-Path (Join-Path $source 'bin\sdkmanager.bat'))) { Stop-With 'Unexpected Windows command-line-tools archive layout.' }
            $destination = Join-Path $SdkRoot 'cmdline-tools\latest'
            New-Item -ItemType Directory -Force -Path $destination | Out-Null
            Copy-Item -Path (Join-Path $source '*') -Destination $destination -Recurse -Force
        }
        finally { Remove-Item -Path $temporary -Recurse -Force -ErrorAction SilentlyContinue }
    }
    if (-not (Test-Path $sdkManager)) { Stop-With "sdkmanager.bat not found: $sdkManager" }

    Write-Step 'Accept Android SDK licences'
    & $sdkManager "--sdk_root=$SdkRoot" --licenses
    if ($LASTEXITCODE -ne 0) { Stop-With "Android SDK licence acceptance did not complete (exit $LASTEXITCODE)." }

    Write-Step 'Install pinned Android SDK / NDK packages for the OAgin engines'
    $sdkPackages = @(
        'platform-tools', 'platforms;android-35', 'platforms;android-36',
        'build-tools;36.0.0', 'cmake;3.22.1'
    )
    & $sdkManager "--sdk_root=$SdkRoot" --install @sdkPackages
    if ($LASTEXITCODE -ne 0) { Stop-With "Android SDK package installation failed (exit $LASTEXITCODE)." }
}

if (-not $SkipNdkInstall) {
    Write-Step 'Download and verify the exact Windows NDK builds required by OAgin'
    # NDK r27c/r28c/r29 are deliberate project pins. NDK r30 is newer, but is
    # not substituted until every engine has passed a separate compatibility run.
    $ndkPackages = @(
        @{ Revision = '27.2.12479018'; Archive = 'android-ndk-r27c-windows.zip'; Sha1 = 'ac5f7762764b1f15341094e148ad4f847d050c38' },
        @{ Revision = '28.2.13676358'; Archive = 'android-ndk-r28c-windows.zip'; Sha1 = '086bba43ff2f5eb0e387b15c8278bb4e0d89ba1d' },
        @{ Revision = '29.0.14206865'; Archive = 'android-ndk-r29-windows.zip'; Sha1 = 'ab3bb30fbb9e6903666d60c55d11e78b04e07472' }
    )
    $ndkRoot = Join-Path $SdkRoot 'ndk'
    New-Item -ItemType Directory -Force -Path $ndkRoot | Out-Null
    foreach ($item in $ndkPackages) {
        $target = Join-Path $ndkRoot $item.Revision
        $sourceProperties = Join-Path $target 'source.properties'
        if (Test-Path $sourceProperties) {
            $installedRevision = (Get-Content $sourceProperties | Where-Object { $_ -match '^Pkg\.Revision\s*=' } | Select-Object -First 1) -replace '^Pkg\.Revision\s*=\s*', ''
            if ($installedRevision -eq $item.Revision) {
                Write-Host "NDK $($item.Revision) already installed; skipping download."
                continue
            }
        }
        $archivePath = Join-Path $env:TEMP $item.Archive
        $url = 'https://dl.google.com/android/repository/' + $item.Archive
        if (-not (Test-Path $archivePath)) {
            Write-Host "Downloading $($item.Archive) (large archive; this may take time)..."
            $partialArchive = $archivePath + '.partial'
            Remove-Item -Path $partialArchive -Force -ErrorAction SilentlyContinue
            try {
                Invoke-WebRequest -Uri $url -OutFile $partialArchive
                Move-Item -Path $partialArchive -Destination $archivePath -Force
            }
            catch {
                Remove-Item -Path $partialArchive -Force -ErrorAction SilentlyContinue
                throw
            }
        }
        $actualSha1 = (Get-FileHash -Path $archivePath -Algorithm SHA1).Hash.ToLowerInvariant()
        if ($actualSha1 -ne $item.Sha1) {
            Remove-Item -Path $archivePath -Force -ErrorAction SilentlyContinue
            Stop-With "NDK archive checksum mismatch for $($item.Archive). Expected $($item.Sha1), got $actualSha1."
        }
        $temporary = Join-Path $env:TEMP ('oagin-ndk-' + [Guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Force -Path $temporary | Out-Null
        try {
            Expand-Archive -Path $archivePath -DestinationPath $temporary -Force
            $extracted = Get-ChildItem -Path $temporary -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'source.properties') } | Select-Object -First 1
            if (-not $extracted) { Stop-With "Unexpected NDK archive layout in $($item.Archive)." }
            $revisionLine = Get-Content (Join-Path $extracted.FullName 'source.properties') | Where-Object { $_ -match '^Pkg\.Revision\s*=' } | Select-Object -First 1
            $actualRevision = $revisionLine -replace '^Pkg\.Revision\s*=\s*', ''
            if ($actualRevision -ne $item.Revision) { Stop-With "NDK revision mismatch: expected $($item.Revision), archive contains $actualRevision." }
            if (Test-Path $target) { Remove-Item -Path $target -Recurse -Force }
            Move-Item -Path $extracted.FullName -Destination $target
        }
        finally { Remove-Item -Path $temporary -Recurse -Force -ErrorAction SilentlyContinue }
        # Keep the SDK install, discard the 700–800 MB compressed archive to save disk.
        Remove-Item -Path $archivePath -Force -ErrorAction SilentlyContinue
        Write-Host "Installed verified Windows NDK $($item.Revision)." -ForegroundColor Green
    }
}

Write-Step 'Bootstrap completed'
Write-Host "ANDROID_SDK_ROOT=$SdkRoot"
Write-Host "ANDROID_NDK_R27=$(Join-Path $SdkRoot 'ndk\27.2.12479018')"
Write-Host "ANDROID_NDK_OPENJK=$(Join-Path $SdkRoot 'ndk\28.2.13676358')"
Write-Host "ANDROID_NDK_XASH=$(Join-Path $SdkRoot 'ndk\29.0.14206865')"
Write-Host 'Next: run scripts/windows/Invoke-OAginArm64Build.ps1 -PreflightOnly.'
