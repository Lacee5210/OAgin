@echo off
setlocal
set VERSION=9.6.0
set EXPECTED_SHA256=bbaeb2fef8710818cf0e261201dab964c572f92b942812df0c3620d62a529a01
set BASE=%USERPROFILE%\.gradle\oagin-gradle-%VERSION%
set DIST=%BASE%\gradle-%VERSION%
set GRADLE=%DIST%\bin\gradle.bat
if exist "%GRADLE%" goto run
if not exist "%BASE%" mkdir "%BASE%"
echo OAgin: downloading Gradle %VERSION%...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $u='https://services.gradle.org/distributions/gradle-%VERSION%-bin.zip'; $z='%BASE%\gradle-%VERSION%-bin.zip'; Invoke-WebRequest -Uri $u -OutFile $z; $actual=(Get-FileHash -Algorithm SHA256 -LiteralPath $z).Hash.ToLowerInvariant(); if ($actual -ne '%EXPECTED_SHA256%') { Remove-Item $z -Force; throw 'Gradle distribution checksum mismatch; refusing to execute it.' }; Expand-Archive -LiteralPath $z -DestinationPath '%BASE%' -Force; Remove-Item $z -Force"
if errorlevel 1 exit /b 1
:run
call "%GRADLE%" %*
exit /b %ERRORLEVEL%
