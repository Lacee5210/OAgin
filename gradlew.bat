@echo off
setlocal
set VERSION=9.6.0
set EXPECTED_SHA256=bbaeb2fef8710818cf0e261201dab964c572f92b942812df0c3620d62a529a01
set ROOT=%~dp0
set BASE=%USERPROFILE%\.gradle\oagin-gradle-%VERSION%
set DIST=%BASE%\gradle-%VERSION%
set GRADLE=%DIST%\bin\gradle.bat
set REPO_ARCHIVE=%ROOT%gradle\distributions\gradle-%VERSION%-bin.zip
if exist "%GRADLE%" goto run
if not exist "%BASE%" mkdir "%BASE%"
echo OAgin: preparing Gradle %VERSION%...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $root='%ROOT%'; $repoZip='%REPO_ARCHIVE%'; $cacheZip='%BASE%\gradle-%VERSION%-bin.zip'; $expected='%EXPECTED_SHA256%'; if (Test-Path -LiteralPath $repoZip) { $first=(Get-Content -LiteralPath $repoZip -TotalCount 1 -ErrorAction SilentlyContinue); if ($first -eq 'version https://git-lfs.github.com/spec/v1') { $git=Get-Command git -ErrorAction SilentlyContinue; if (-not $git) { throw 'Gradle is stored in Git LFS. Install Git for Windows with Git LFS, then run git lfs pull.' }; & git -C $root lfs pull --include='gradle/distributions/gradle-%VERSION%-bin.zip' --exclude=''; if ($LASTEXITCODE -ne 0) { throw 'Git LFS could not download the repository Gradle archive.' } }; Copy-Item -LiteralPath $repoZip -Destination $cacheZip -Force } else { $url='https://github.com/gradle/gradle-distributions/releases/download/v%VERSION%/gradle-%VERSION%-bin.zip'; Invoke-WebRequest -Uri $url -OutFile $cacheZip }; $actual=(Get-FileHash -Algorithm SHA256 -LiteralPath $cacheZip).Hash.ToLowerInvariant(); if ($actual -ne $expected) { Remove-Item -LiteralPath $cacheZip -Force; throw 'Gradle distribution checksum mismatch; refusing to execute it.' }; Expand-Archive -LiteralPath $cacheZip -DestinationPath '%BASE%' -Force; Remove-Item -LiteralPath $cacheZip -Force"
if errorlevel 1 exit /b 1
:run
call "%GRADLE%" %*
exit /b %ERRORLEVEL%
