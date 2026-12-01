# KOVE — Website Resmi (Kove Sleeve & Kove Guard AI)

Subfolder ini berisi website statis resmi **KOVE** yang mempromosikan dua produk terintegrasi:
1. **Kove Sleeve** — Sleeve laptop 3-in-1 (*Protective Sleeve*, *Ergonomic Foldable Stand 15°–25°*, dan *Foldable Side Privacy Screen* panel kanan–kiri dengan bagian atas terbuka) untuk laptop 13–14 inci.
2. **Kove Guard AI** — Aplikasi pendamping Edge AI 100% on-device untuk Windows 10/11 (< 100 MB RAM) dengan antarmuka **Living Notch**, **Frosted Glassmorphism Privacy Shield**, dan unduhan installer 1-klik langsung dari `web/downloads/KoveGuardAI-Setup-0.1.0.exe` (`46,65 MB`).

## Preview Lokal

Jalankan HTTP server lokal di PowerShell (disarankan agar tombol download `.exe` berjalan lewat HTTP seperti di Vercel):
```powershell
python -m http.server 8080 -d web
```
Lalu buka `http://localhost:8080`.

## Deploy Live ke Vercel

Konfigurasi Vercel sudah disiapkan di root repo:
- `vercel.json` (`outputDirectory: "web"`, `buildCommand: null`, plus header `Content-Type: application/octet-stream` dan `Content-Disposition: attachment` untuk `downloads/*.exe`).
- `.vercelignore` (hanya mengunggah `web/` + `vercel.json`, ~51 MB total, aman di bawah batas 100 MB Vercel Hobby).
- `web/vercel.json` (cadangan jika Vercel di-set `Root Directory = web`).

### Cara 1 — Langsung dari Terminal (1 Perintah)
```powershell
.\deploy_web.ps1
```
Script ini menyalin versi terbaru `dist_installer\KoveGuardAI-Setup-0.1.0.exe` ke `web\downloads\` lalu menjalankan `npx --yes vercel --prod`. Pada pemakaian pertama, browser akan terbuka untuk login Vercel.

### Cara 2 — Lewat GitHub + Vercel Dashboard
1. Push repository ini ke GitHub (pastikan `web/downloads/KoveGuardAI-Setup-0.1.0.exe`, `vercel.json`, dan `.vercelignore` ikut ter-commit).
2. Di Vercel Dashboard → **Add New Project** → pilih repo → biarkan **Framework Preset: Other** dan langsung **Deploy** (karena `vercel.json` di root sudah mengarahkan ke `web/`).

## Konfigurasi Link Pemesanan
Semua tautan WhatsApp / Shopee / Tokopedia / TikTok Shop dan download berada di [site-config.js](site-config.js).
