# REQUIREMENTS — Kove Guard AI

> **Privasi Ganda (Kove Sleeve + Kove Guard AI):** Penghalang fisik dipadukan dengan deteksi pengintip *on-device* di dalam laptop secara *real-time* tanpa koneksi internet.

---

## 1. Ringkasan Produk & Visi

**Kove Guard AI** adalah aplikasi desktop ringan yang berjalan di latar belakang (*System Tray*) untuk melindungi privasi layar laptop dari pengintip (*shoulder surfing*) di ruang publik seperti kafe, kampus, transportasi umum, maupun kantor terbuka.

Prinsip utama Kove Guard AI:
1. **Webcam:** Membaca frame dari kamera bawaan laptop secara langsung di memori.
2. **Deteksi Wajah & Arah Pandang:** Menggunakan model ringan (*MediaPipe FaceMesh*) untuk mendeteksi wajah selain pemilik dan memperkirakan arah tatapan (*head pose* + *iris gaze*).
3. **Keputusan:** Jika wajah kedua menatap layar secara konsisten **lebih dari 1 detik**, sistem mengklasifikasikannya sebagai ancaman (*shoulder surfing*).
4. **Aksi:** Layar otomatis di-blur (atau mode layar gelap) hingga pengintip pergi/membuang muka.
5. **On-Device & Transparan:** Tidak ada gambar/video yang dikirim ke internet atau disimpan ke disk, terdapat indikator kamera aktif yang jelas, dan proteksi bisa dimatikan kapan saja.

---

## 2. Ruang Lingkup & Target Platform

- **Nama Aplikasi:** Kove Guard AI
- **Fase 1 (MVP — Aktif Saat Ini):**
  - Windows 10 & Windows 11 (64-bit).
  - Deteksi multi-wajah, estimasi arah pandang, state machine `> 1 detik`, auto-blur multi-monitor, System Tray, indikator kamera aktif, *pause/snooze*, *hotkey* global `Ctrl+Alt+K`, Live Preview & Kalibrasi, serta Settings.
- **Fase 2 (Pengembangan Lanjutan):**
  - Dukungan macOS (Apple Silicon & Intel).
  - *Whitelist* / Mode Kolaborasi ("Izinkan orang di sebelah saya").
  - Aktivasi lisensi untuk bundling pembelian fisik Kove Sleeve.
  - Optimasi packaging `.exe` installer tunggal (PyInstaller/Nuitka + Inno Setup) atau migrasi runtime native (Tauri/C# + ONNX Runtime).

---

## 3. Functional Requirements (Kebutuhan Fungsional)

| ID | Fitur | Deskripsi & Kriteria Penerimaan | Prioritas |
| :--- | :--- | :--- | :--- |
| **FR-01** | **Pembacaan Webcam Lokal** | Aplikasi mengakses webcam bawaan laptop saat proteksi aktif dan membaca frame *real-time* ke RAM tanpa menulis file ke disk. | Wajib (MVP) |
| **FR-02** | **Deteksi Multi-Wajah** | Sistem mendeteksi minimal 2–5 wajah sekaligus dalam satu frame dan menentukan **pengguna utama** (wajah dengan skor ukuran & posisi paling sentral/dekat) serta **wajah tambahan** (potensi pengintip). | Wajib (MVP) |
| **FR-03** | **Estimasi Arah Pandang** | Menggunakan MediaPipe FaceMesh (`refine_landmarks=True`) untuk menghitung orientasi kepala (*yaw* dan *pitch* via `solvePnP`) serta offset iris mata untuk menentukan apakah wajah kedua mengarah ke layar. | Wajib (MVP) |
| **FR-04** | **Logika Keputusan Ancaman** | Jika wajah kedua menatap layar secara konsisten **> 1.0 detik** (dapat dikonfigurasi), status berubah menjadi `THREAT` dan memicu blur. Orang yang sekadar lewat (`< 1.0 detik` atau tidak menatap layar) tidak boleh memicu blur. | Wajib (MVP) |
| **FR-05** | **Aksi Auto-Blur Multi-Monitor** | Saat `THREAT` aktif, seluruh monitor ditutup oleh *privacy overlay* (*always-on-top*, tidak mencuri fokus keyboard) dengan efek blur atau layar gelap. Blur otomatis hilang setelah pengintip pergi melewati masa *cooldown* (default `0.8 detik`). | Wajib (MVP) |
| **FR-06** | **Indikator Kamera Aktif** | Menampilkan status yang jelas pada ikon System Tray dan indikator mengambang opsional di layar (Aktif / Dijeda / Pengintip / Kamera Sibuk) yang dapat disembunyikan atau dimatikan oleh pengguna. | Wajib (MVP) |
| **FR-07** | **Kontrol Cepat & Pause** | Pengguna dapat menyalakan/mematikan proteksi via menu System Tray atau *keyboard shortcut* global (`Ctrl+Alt+K`), serta menunda proteksi sementara (*Jeda 15 Menit / 1 Jam*) saat presentasi atau kerja bersama. | Wajib (MVP) |
| **FR-08** | **Pengaturan Pengguna** | Pengguna dapat mengatur durasi pemicu (`trigger_seconds`), jeda hilang blur (`cooldown_seconds`), toleransi sudut *yaw/pitch*, mode proteksi (`blur` / `dark`), kekuatan blur, target FPS, indeks kamera, indikator layar, dan *Start with Windows*. | Wajib (MVP) |
| **FR-09** | **Penanganan Konflik Kamera** | Jika webcam sedang digunakan aplikasi lain (Zoom, Google Meet, Microsoft Teams) atau dicabut, aplikasi tidak crash — melainkan masuk status *Kamera Sibuk* dan mencoba ulang secara berkala. Saat proteksi dimatikan/dijeda, handle webcam segera dilepas agar lampu kamera mati. | Wajib (MVP) |
| **FR-10** | **Live Preview & Kalibrasi** | Jendela pratinjau opsional yang menampilkan kotak deteksi pemilik (hijau) vs pengintip (oranye/abu-abu), sudut *yaw/pitch*, dan bar progres durasi tatapan `0.0s -> 1.0s` untuk kalibrasi sensitivitas. | Wajib (MVP) |
| **FR-11** | **Mode Kolaborasi (Whitelist)** | Tombol cepat untuk mengizinkan rekan kerja di samping melihat layar sementara tanpa mematikan aplikasi. | Fase 2 |
| **FR-12** | **Aktivasi Lisensi Bundling** | Verifikasi kode lisensi offline/online ringan untuk pembeli paket fisik Kove Sleeve. | Fase 2 |

---

## 4. Non-Functional Requirements (Kebutuhan Non-Fungsional)

### 4.1 Privasi & Keamanan (Wajib)
- **100% On-Device:** Seluruh inferensi AI berjalan lokal di perangkat pengguna tanpa mengirim frame kamera, landmark wajah, maupun data biometrik ke internet.
- **Zero Storage:** Frame kamera hanya hidup di RAM selama satu siklus loop dan langsung dibuang; tidak ada foto atau rekaman video yang disimpan ke disk.
- **Offline-First:** Aplikasi berjalan penuh tanpa koneksi internet.

### 4.2 Performa & Efisiensi Daya
- **CPU Usage:** Target rata-rata `< 10–15%` pada laptop standar dengan membatasi laju pembacaan di `8–12 FPS` (default `10 FPS`) dan resolusi capture `640×480`.
- **RAM Usage:** Target `< 200 MB` saat berjalan di latar belakang.
- **Latensi Aksi:** Dari momen syarat `> 1.0 detik` terpenuhi hingga *privacy overlay* tampil maksimal `200 ms`.

### 4.3 Kualitas Pengalaman Pengguna (UX)
- Berjalan tenang di System Tray tanpa pop-up yang mengganggu alur mengetik.
- Overlay blur menggunakan `WindowDoesNotAcceptFocus` dan `WA_ShowWithoutActivating` agar tidak mencuri fokus aplikasi yang sedang dipakai pengguna.

---

## 5. Arsitektur Sistem & Alur Pipeline

```text
[Webcam 640x480 @ ~10 FPS (RAM only)]
        │
        ▼
[FaceGazeDetector - MediaPipe FaceMesh + solvePnP + Iris Offset]
   ├── Tentukan wajah pemilik (area terbesar & sentral)
   └── Evaluasi wajah ke-2..N (yaw, pitch, iris -> is_looking_at_screen)
        │
        ▼
[ThreatStateMachine]
   ├── secondary_looking >= 1.0s (grace drop 0.25s) ──▶ THREAT (blur_active = True)
   └── pengintip pergi >= 0.8s (cooldown)          ──▶ SAFE   (blur_active = False)
        │
        ▼
[PrivacyOverlayManager & UI]
   ├── ScreenBlurOverlay per monitor (Blur / Dark Shield)
   ├── CameraIndicator (Status pill di sudut layar)
   └── System Tray + Hotkey Ctrl+Alt+K
```

---

## 6. Edge Cases & Mitigasi

| Edge Case | Risiko | Mitigasi |
| :--- | :--- | :--- |
| **Orang lewat di belakang** | Layar berkedip blur (*false positive*). | Kombinasi sudut hadap (`yaw`/`pitch`), iris, dan durasi minimal `> 1.0 detik`. |
| **Kedipan / 1 frame hilang** | Timer `1.0 detik` ter-reset ke 0 sebelum memicu. | Toleransi *grace miss* `0.25 detik` saat pengintip sudah mulai menatap. |
| **Pengintip melirik berulang-ulang** | Layar berkedip cepat (*flickering*). | Hysteresis *cooldown* `0.8 detik` sebelum blur dibuka kembali. |
| **Konflik Zoom / Google Meet** | Crash atau kamera terkunci. | Deteksi kegagalan read/open, lepas handle kamera, tampilkan status `Kamera Sibuk`, dan coba ulang tiap `3 detik`. Saat `Pause`/`Off`, webcam langsung di-`release()`. |
| **Blur Windows kurang pekat** | Teks besar masih terbaca samar. | Downscale frame desktop + GaussianBlur di memori + lapisan *frosted dark veil*, plus opsi mode `Layar Gelap`. |
| **Multi-Monitor** | Monitor kedua tetap terlihat oleh pengintip. | `PrivacyOverlayManager` membuat satu overlay independen untuk setiap layar pada `QGuiApplication.screens()`. |

---

## 7. Tech Stack & Roadmap Pengembangan

- **Tech Stack MVP (Fase 1):**
  - Bahasa: Python 3.11+ (teruji pada Python 3.12)
  - Computer Vision & AI: `mediapipe` (FaceMesh) + `opencv-python` + `numpy`
  - UI Desktop & Overlay: `PySide6` (Qt6) + Windows `user32` hotkey API (`ctypes`)
  - Testing: `pytest`
- **Roadmap:**
  1. **Milestone 1 — Core AI Prototype:** Pembacaan webcam, deteksi multi-wajah, estimasi arah pandang, dan state machine `> 1 detik`.
  2. **Milestone 2 — Screen Blur & Overlay:** Overlay blur & mode gelap multi-monitor tanpa mencuri fokus.
  3. **Milestone 3 — Background App & UX:** System Tray, indikator kamera aktif, pause/snooze, hotkey `Ctrl+Alt+K`, Settings, dan Live Preview.
  4. **Milestone 4 — Hardening & Packaging:** Uji coba cahaya redup, konflik aplikasi video call, dan build installer `.exe` untuk distribusi.
