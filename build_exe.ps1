$ErrorActionPreference = "Continue"

$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Error "Virtual environment .venv tidak ditemukan. Jalankan setup venv terlebih dahulu."
    exit 1
}

$hasPyInstaller = & $py -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('PyInstaller') else 1)"
if ($LASTEXITCODE -ne 0) {
    Write-Host "Menginstal PyInstaller ke .venv..."
    & $py -m pip install pyinstaller
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Gagal menginstal PyInstaller."
        exit $LASTEXITCODE
    }
}

if (Test-Path "build") { Remove-Item -Recurse -Force "build" }
if (Test-Path "dist\KoveGuardAI") { Remove-Item -Recurse -Force "dist\KoveGuardAI" }

Write-Host "Membuild KoveGuardAI.exe..."
& $py -m PyInstaller --noconfirm kove_guard.spec
if ($LASTEXITCODE -ne 0) {
    Write-Error "PyInstaller build gagal dengan exit code $LASTEXITCODE."
    exit $LASTEXITCODE
}

$exePath = "dist\KoveGuardAI\KoveGuardAI.exe"
if (-not (Test-Path $exePath)) {
    Write-Error "Build selesai tetapi $exePath tidak ditemukan."
    exit 1
}

Write-Host ""
Write-Host "Selesai! Aplikasi Windows siap dijalankan di:"
Write-Host "  $exePath"
