# Build kobo-scroll-ring on Windows with NickelTC installed as a WSL
# distribution named "nickeltc" (see README, "Building from source").
# Output: dist\KoboRoot.tgz and the release files.
#
#   powershell -ExecutionPolicy Bypass -File scripts\build_wsl.ps1

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$drive = $repo.Substring(0, 1).ToLower()
$linuxRepo = '/mnt/' + $drive + ($repo.Substring(2) -replace '\\', '/')

wsl -d nickeltc -u root --exec bash "$linuxRepo/scripts/build.sh"
if ($LASTEXITCODE -ne 0) { throw "Build failed (exit code $LASTEXITCODE)." }
Write-Host ""
Write-Host "OK: $repo\dist\KoboRoot.tgz"
