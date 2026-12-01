# Kove Guard AI

Aplikasi desktop privasi layar (*anti-shoulder surfing*) & pengingat postur berbasis AI lokal (*100% on-device*) dengan antarmuka **Living Notch (Putih & Oranye)** yang super ringan (< 100 MB RAM).

Dokumen spesifikasi lengkap dapat dibaca di [REQUIREMENTS.md](REQUIREMENTS.md).

## Fitur Utama

- **Super Ringan (< 100 MB RAM):** Memakai OpenCV YuNet ONNX (227 KB) langsung di memori tanpa runtime AI berat.
- **Living Notch dengan Animasi Mata Pengawas (Putih & Oranye):**
  - Saat **Aktif**, mata melirik lembut memantau sekitar dan berkedip alami.
  - Saat **Waspada / Pengintip Terdeteksi**, mata mengunci arah pengintip (kiri/kanan/tengah).
  - Saat **Terlalu Nunduk**, mata melirik ke atas sambil menampilkan pengingat lembut *"Tegakkan Kepala"*.
  - Saat **Tidur (Hemat Ekstrem)** atau **Dijeda / Off**, mata menutup.
- **Pengingat Postur (Terlalu Nunduk):** Memantau kemiringan kepala pengguna utama secara lokal dan mengingatkan jika menunduk terus-menerus melebihi durasi (default `5 detik`, bisa diatur `3–30 detik` di **Setelan**).
- **Mode Daya & Hemat Baterai:** **Adaptif** (2 FPS eco saat sendirian, auto-boost 10 FPS saat ada wajah ke-2), **Cepat** (10 FPS), atau **Interval** (kamera mati total di sela scan).
- **Auto-Blur Multi-Monitor & Auto-Hide Fullscreen:** Mendukung mode **Blur Layar** maupun **Layar Gelap**, plus otomatis menyembunyikan pil notch saat aplikasi lain fullscreen.

## Cara Menjalankan

1. Buka aplikasi (Living Notch langsung mekar di atas layar):
   ```powershell
   .\.venv\Scripts\python.exe main.py
   ```
2. **Jalankan langsung dengan Live Preview kamera (tab `Kamera`):**
   ```powershell
   .\.venv\Scripts\python.exe main.py --preview
   ```
   *(Jika sudah install lewat `KoveGuardAI-Setup-0.1.0.exe`, bisa juga lewat terminal ke folder instalasi dengan `KoveGuardAI.exe --preview`.)*
3. Mulai sebagai **pil Living Notch ringkas** di atas layar:
   ```powershell
   .\.venv\Scripts\python.exe main.py --minimized
   ```

## Kontrol Cepat & Keluar

- **Tombol `⏻`** di pojok kanan atas Living Notch saat dibuka.
- **System Tray:** Klik kanan ikon perisai oranye **Kove Guard AI** → **Keluar**.
- **Pintasan Global:** **`Ctrl + Alt + K`** untuk mengaktifkan/menjeda proteksi.

## Pengujian & Export Installer Windows

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe main.py --smoke-test
.\build_installer.ps1 -RebuildExe
```

Installer + Uninstaller resmi akan tersimpan di `dist_installer\KoveGuardAI-Setup-0.1.0.exe`. Log crash (jika terjadi) tercatat di `%APPDATA%\KoveGuard\crash.log`.
