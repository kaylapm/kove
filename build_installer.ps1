param(
    [switch]$RebuildExe
)

$ErrorActionPreference = "Continue"

$exePath = "dist\KoveGuardAI\KoveGuardAI.exe"
$needBuild = $RebuildExe -or -not (Test-Path $exePath)
if (-not $needBuild) {
    $exeTime = (Get-Item $exePath).LastWriteTime
    if ((Get-Item "kove_guard.spec").LastWriteTime -gt $exeTime -or
        (Get-Item "assets\kove_guard.ico").LastWriteTime -gt $exeTime) {
        $needBuild = $true
    }
}
if ($needBuild) {
    Write-Host "Memastikan build KoveGuardAI.exe terbaru tersedia..."
    & .\build_exe.ps1
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Build .exe gagal. Pembuatan installer dibatalkan."
        exit $LASTEXITCODE
    }
}

$isccCandidates = @(
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe",
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
)

$iscc = $null
$cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($cmd) {
    $iscc = $cmd.Source
} else {
    foreach ($candidate in $isccCandidates) {
        if (Test-Path $candidate) {
            $iscc = $candidate
            break
        }
    }
}

if (-not $iscc) {
    Write-Host ""
    Write-Host "Inno Setup 6 (ISCC.exe) belum terinstal." -ForegroundColor Yellow
    Write-Host "Instal dulu melalui PowerShell dengan perintah:"
    Write-Host "  winget install JRSoftware.InnoSetup" -ForegroundColor Cyan
    Write-Host "Lalu jalankan ulang: .\build_installer.ps1"
    exit 1
}

if (Test-Path "dist_installer") { Remove-Item -Recurse -Force "dist_installer" }

Write-Host "Membuat installer + uninstaller resmi menggunakan Inno Setup..."
& $iscc "installer.iss"
if ($LASTEXITCODE -ne 0) {
    Write-Error "Inno Setup compiler gagal dengan exit code $LASTEXITCODE."
    exit $LASTEXITCODE
}

$setupExe = "dist_installer\KoveGuardAI-Setup-0.1.0.exe"
if (-not (Test-Path $setupExe)) {
    Write-Error "Installer selesai dikompilasi tetapi $setupExe tidak ditemukan."
    exit 1
}

Write-Host ""
Write-Host "Selesai! Installer + Uninstaller resmi tersedia di:"
Write-Host "  $setupExe"
