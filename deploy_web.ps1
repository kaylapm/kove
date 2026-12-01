# Deploy website statis KOVE + installer langsung ke Vercel (Production)
$ErrorActionPreference = "Stop"

$sourceExe = Join-Path $PSScriptRoot "dist_installer\KoveGuardAI-Setup-0.1.0.exe"
$webDownloadsDir = Join-Path $PSScriptRoot "web\downloads"
$targetExe = Join-Path $webDownloadsDir "KoveGuardAI-Setup-0.1.0.exe"

if (Test-Path $sourceExe) {
    New-Item -ItemType Directory -Path $webDownloadsDir -Force | Out-Null
    Copy-Item -Path $sourceExe -Destination $targetExe -Force
    $sizeMb = [math]::Round((Get-Item $targetExe).Length / 1MB, 2)
    Write-Host "[1/2] Sinkronisasi installer selesai ($sizeMb MB): $targetExe" -ForegroundColor Green
} elseif (-not (Test-Path $targetExe)) {
    Write-Warning "Installer belum ditemukan di dist_installer maupun web\downloads. Website tetap akan dideploy tanpa file .exe lokal."
}

Write-Host "[2/2] Menjalankan deploy production ke Vercel..." -ForegroundColor Cyan
Write-Host "(Jika belum login, browser akan terbuka otomatis untuk otorisasi akun Vercel.)" -ForegroundColor DarkGray

Push-Location $PSScriptRoot
try {
    npx --yes vercel --prod
} finally {
    Pop-Location
}
