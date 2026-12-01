/**
 * Konfigurasi terpusat ekosistem KOVE (Kove Campus, Kove Fortress, dan Kove Guard AI).
 * `downloadUrl` menunjuk langsung ke installer di folder `web/downloads/`
 * sehingga siap diunduh 1-klik baik lokal maupun saat live di Vercel.
 */
window.KOVE_CONFIG = {
  brandName: "KOVE",
  releaseDate: "2026",

  /* Dua Paket Kove Sleeve */
  campusName: "Kove Campus",
  campusPrice: "Rp 249.000",
  fortressName: "Kove Fortress",
  fortressPrice: "Rp 450.000",
  sleevePriceRegular: "Rp 450.000",
  sleeveSizeFit: "Laptop 13–14 inci",
  sleeveWarranty: "Garansi cacat 6 bulan",
  whatsappNumber: "",
  shopeeUrl: "",
  tokopediaUrl: "",
  tiktokShopUrl: "",

  /* Kove Guard AI (Software Edge AI) */
  appName: "Kove Guard AI",
  version: "0.1.0",
  installerName: "KoveGuardAI-Setup-0.1.0.exe",
  installerSize: "46,6 MB",
  osRequirement: "Windows 10 / 11 (64-bit)",
  downloadUrl: "downloads/KoveGuardAI-Setup-0.1.0.exe",
  githubRepoUrl: "",
  localInstallerPath: "dist_installer/KoveGuardAI-Setup-0.1.0.exe",
};
