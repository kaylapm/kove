(function () {
  "use strict";

  const cfg = Object.assign(
    {
      brandName: "KOVE",
      releaseDate: "2026",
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
      appName: "Kove Guard AI",
      version: "0.1.0",
      installerName: "KoveGuardAI-Setup-0.1.0.exe",
      installerSize: "46,6 MB",
      osRequirement: "Windows 10 / 11 (64-bit)",
      downloadUrl: "",
      githubRepoUrl: "",
      localInstallerPath: "dist_installer/KoveGuardAI-Setup-0.1.0.exe",
    },
    window.KOVE_CONFIG || {}
  );

  /* --------------------------------------------------------------------------
     1. Populate Configured Metadata
     -------------------------------------------------------------------------- */
  function hydrateMetadata() {
    const versionText = cfg.version.startsWith("v") ? cfg.version : `v${cfg.version}`;
    document.querySelectorAll("[data-kove-version]").forEach((el) => {
      el.textContent = versionText;
    });
    document.querySelectorAll("[data-kove-installer]").forEach((el) => {
      el.textContent = cfg.installerName;
    });
    document.querySelectorAll("[data-kove-size]").forEach((el) => {
      el.textContent = cfg.installerSize;
    });
    document.querySelectorAll("[data-kove-os]").forEach((el) => {
      el.textContent = cfg.osRequirement;
    });
    document.querySelectorAll("[data-kove-year]").forEach((el) => {
      el.textContent = cfg.releaseDate;
    });
    document.querySelectorAll("[data-kove-price]").forEach((el) => {
      el.textContent = cfg.sleevePriceRegular;
    });
    document.querySelectorAll("[data-kove-campus-price]").forEach((el) => {
      el.textContent = cfg.campusPrice;
    });
    document.querySelectorAll("[data-kove-fortress-price]").forEach((el) => {
      el.textContent = cfg.fortressPrice;
    });
    document.querySelectorAll("[data-kove-fit]").forEach((el) => {
      el.textContent = cfg.sleeveSizeFit;
    });

    const ghLink = document.getElementById("footerGithubLink");
    if (ghLink && cfg.githubRepoUrl) {
      ghLink.href = cfg.githubRepoUrl;
      ghLink.style.display = "inline";
    }
  }

  /* --------------------------------------------------------------------------
     2. Hero Kove Sleeve 3-in-1 Interactive Switcher
     -------------------------------------------------------------------------- */
  const SLEEVE_MODES = {
    privacy: {
      img: "images/sleeve-privacy.png",
      alt: "Kove Sleeve dengan 3 panel lipat (kiri, kanan, belakang) dan bagian atas terbuka terpasang di laptop 13–14 inci",
      title: "Foldable 3-Panel Privacy Screen (Kiri, Kanan, Belakang)",
      desc: "3 panel lipat (kiri, kanan, belakang — bagian atas terbuka lega) menutup sudut pandang samping tanpa meredupkan layar.",
      chip: "Tanpa Layar Redup",
    },
    stand: {
      img: "images/sleeve-stand.png",
      alt: "Kove Sleeve dilipat menjadi ergonomic foldable stand 15 sampai 25 derajat",
      title: "Ergonomic Foldable Stand (15°–25°)",
      desc: "Flap belakang dilipat jadi penyangga kokoh untuk postur leher lebih tegak & sirkulasi udara.",
      chip: "Sudut 15°–25°",
    },
    sleeve: {
      img: "images/sleeve-protective.png",
      alt: "Kove Sleeve berbahan PU leather tahan air melindungi laptop 13–14 inci",
      title: "Protective Sleeve + Pengunci Magnet",
      desc: "PU leather tahan air dengan bantalan mikro lembut melindungi laptop 13–14 inci dari goresan & benturan.",
      chip: "PU Leather Tahan Air",
    },
  };

  function initSleeveSwitcher() {
    const modeBtns = document.querySelectorAll("[data-sleeve-mode]");
    const stageImg = document.getElementById("heroSleeveImg");
    const stageTitle = document.getElementById("heroSleeveTitle");
    const stageDesc = document.getElementById("heroSleeveDesc");
    const stageChip = document.getElementById("heroSleeveChip");
    if (!modeBtns.length || !stageImg) return;

    modeBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const mode = SLEEVE_MODES[btn.dataset.sleeveMode];
        if (!mode) return;

        modeBtns.forEach((b) => {
          const active = b === btn;
          b.classList.toggle("is-active", active);
          b.setAttribute("aria-selected", String(active));
        });

        stageImg.src = mode.img;
        stageImg.alt = mode.alt;
        if (stageTitle) stageTitle.textContent = mode.title;
        if (stageDesc) stageDesc.textContent = mode.desc;
        if (stageChip) stageChip.textContent = mode.chip;
      });
    });
  }

  /* --------------------------------------------------------------------------
     3. Interactive Living Notch & Desktop Simulator
     -------------------------------------------------------------------------- */
  const STATE_META = {
    standby: {
      caption: "<strong>Status Aktif:</strong> Mata charcoal mengawasi halus di balik layar tanpa mengganggu fokus kerja.",
      statusBadge: "● Aktif",
      headline: "Aman — hanya wajahmu",
      subtext: "Mode Adaptif · 2 FPS ringan saat sendirian",
      alertText: "Aman",
      pitch: "-2.4°",
      telemetryY: "0.46",
      powered: true,
    },
    "peeker-blur": {
      caption: "<strong>Pengintip dari Belakang:</strong> Panel fisik menjaga sisi samping, lalu <strong>Kove Guard AI</strong> menutup seluruh layar dengan Frosted Blur.",
      statusBadge: "● Waspada",
      headline: "Pengintip di arah kanan",
      subtext: "Perisai Blur Glassmorphism otomatis aktif (> 1 dtk)",
      alertText: "Pengintip kanan",
      pitch: "-1.8°",
      telemetryY: "0.45",
      powered: true,
      shieldSubtitle: "Pengintip terdeteksi dari arah kanan. Layar otomatis kembali saat aman.",
    },
    "peeker-dark": {
      caption: "<strong>Mode Gelap Aktif:</strong> Layar digelapkan pekat (100% privasi) saat ada wajah ke-2 melirik layar.",
      statusBadge: "● Mode Gelap",
      headline: "Layar digelapkan sementara",
      subtext: "Mode Tutup Layar: Gelap · multi-monitor terlindungi",
      alertText: "Layar gelap",
      pitch: "-2.0°",
      telemetryY: "0.46",
      powered: true,
      shieldSubtitle: "Mode Gelap aktif untuk melindungi data sensitif dari pengintip di belakang layar.",
    },
    slouch: {
      caption: "<strong>AI Posture Reminder:</strong> Mengingatkanmu untuk menegakkan kepala atau melipat <strong>Stand 15°–25° Kove Sleeve</strong> saat terlalu nunduk.",
      statusBadge: "● Nunduk",
      headline: "Tegakkan kepala / atur stand",
      subtext: "Kepala terdeteksi menunduk melebihi baseline tegakmu",
      alertText: "Tegakkan kepala",
      pitch: "-14.6°",
      telemetryY: "0.61",
      powered: true,
    },
    peek: {
      caption: "<strong>Fullscreen / Maximized:</strong> Notch otomatis menyusut menjadi <strong>Peek Bar 58×5 px</strong> agar tab browser bebas diklik. Hover garisnya untuk membuka!",
      statusBadge: "● Peek Bar",
      headline: "Mode Fullscreen aktif",
      subtext: "Notch mengecil ke tepi atas agar tidak menutupi tab &amp; search bar",
      alertText: "Peek 58×5",
      pitch: "-2.1°",
      telemetryY: "0.45",
      powered: true,
    },
    paused: {
      caption: "<strong>Proteksi Nonaktif:</strong> Kelopak mata menutup ramah, webcam dilepas total, konsumsi CPU nyaris 0%.",
      statusBadge: "○ Off",
      headline: "Proteksi Nonaktif",
      subtext: "Kamera dilepas sepenuhnya · hemat baterai",
      alertText: "Dijeda",
      pitch: "—",
      telemetryY: "—",
      powered: false,
    },
  };

  function initLivingNotchSimulator() {
    const desktopScreen = document.getElementById("desktopScreen");
    const livingNotch = document.getElementById("livingNotch");
    const notchEyes = document.getElementById("notchEyes");
    const notchAlertText = document.getElementById("notchAlertText");
    const demoCaption = document.getElementById("demoCaption");
    const panelStatusBadge = document.getElementById("panelStatusBadge");
    const panelHeadline = document.getElementById("panelHeadline");
    const panelSubtext = document.getElementById("panelSubtext");
    const telemetryPitch = document.getElementById("telemetryPitch");
    const telemetryY = document.getElementById("telemetryY");
    const mockShieldSubtitle = document.getElementById("mockShieldSubtitle");
    const notchPowerToggle = document.getElementById("notchPowerToggle");
    const panelQuickPause = document.getElementById("panelQuickPause");
    const panelQuickBlur = document.getElementById("panelQuickBlur");
    const notchCollapseBtn = document.getElementById("notchCollapseBtn");
    const presetButtons = document.querySelectorAll("[data-sim-state]");

    if (!desktopScreen || !livingNotch) return;

    let currentState = "standby";
    let isExpanded = false;
    let collapseTimer = null;

    function applyVisualClasses() {
      const meta = STATE_META[currentState] || STATE_META.standby;
      livingNotch.dataset.state = currentState;

      livingNotch.classList.remove("is-compact", "is-alert", "is-peek", "is-expanded");
      if (isExpanded) {
        livingNotch.classList.add("is-expanded");
      } else if (currentState === "peek") {
        livingNotch.classList.add("is-peek");
      } else if (currentState === "peeker-blur" || currentState === "peeker-dark" || currentState === "slouch") {
        livingNotch.classList.add("is-alert");
      } else {
        livingNotch.classList.add("is-compact");
      }

      desktopScreen.classList.remove("is-shield-blur", "is-shield-dark");
      if (currentState === "peeker-blur") {
        desktopScreen.classList.add("is-shield-blur");
      } else if (currentState === "peeker-dark") {
        desktopScreen.classList.add("is-shield-dark");
      }

      if (notchAlertText) notchAlertText.textContent = meta.alertText;
      if (demoCaption) demoCaption.innerHTML = meta.caption;
      if (panelStatusBadge) panelStatusBadge.textContent = meta.statusBadge;
      if (panelHeadline) panelHeadline.textContent = meta.headline;
      if (panelSubtext) panelSubtext.innerHTML = meta.subtext;
      if (telemetryPitch) telemetryPitch.textContent = meta.pitch;
      if (telemetryY) telemetryY.textContent = meta.telemetryY;
      if (mockShieldSubtitle && meta.shieldSubtitle) {
        mockShieldSubtitle.textContent = meta.shieldSubtitle;
      }

      if (notchPowerToggle) {
        notchPowerToggle.classList.toggle("is-on", meta.powered);
      }
      if (panelQuickPause) {
        panelQuickPause.textContent = meta.powered ? "Jeda Proteksi" : "Lanjutkan";
      }

      presetButtons.forEach((btn) => {
        btn.classList.toggle("is-active", btn.dataset.simState === currentState);
      });

      if (currentState !== "standby") {
        livingNotch.querySelectorAll("[data-eye]").forEach((eye) => {
          eye.style.transform = "";
        });
      }
    }

    function setSimState(nextState) {
      currentState = STATE_META[nextState] ? nextState : "standby";
      applyVisualClasses();
    }

    function openNotchPanel() {
      if (collapseTimer) {
        clearTimeout(collapseTimer);
        collapseTimer = null;
      }
      if (!isExpanded) {
        isExpanded = true;
        applyVisualClasses();
      }
    }

    function scheduleCloseNotchPanel() {
      if (collapseTimer) clearTimeout(collapseTimer);
      collapseTimer = setTimeout(() => {
        isExpanded = false;
        applyVisualClasses();
      }, 220);
    }

    livingNotch.addEventListener("mouseenter", openNotchPanel);
    livingNotch.addEventListener("mouseleave", scheduleCloseNotchPanel);
    livingNotch.addEventListener("click", (e) => {
      if (e.target.closest("button")) return;
      openNotchPanel();
    });

    if (notchCollapseBtn) {
      notchCollapseBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        isExpanded = false;
        applyVisualClasses();
      });
    }

    presetButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        isExpanded = false;
        setSimState(btn.dataset.simState);
      });
    });

    const tabBtns = livingNotch.querySelectorAll("[data-notch-tab]");
    const tabPanes = livingNotch.querySelectorAll("[data-notch-pane]");
    tabBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.notchTab;
        tabBtns.forEach((b) => {
          const active = b.dataset.notchTab === target;
          b.classList.toggle("is-active", active);
          b.setAttribute("aria-selected", String(active));
        });
        tabPanes.forEach((p) => {
          p.classList.toggle("is-active", p.dataset.notchPane === target);
        });
      });
    });

    function togglePowerState() {
      setSimState(currentState === "paused" ? "standby" : "paused");
    }
    if (notchPowerToggle) notchPowerToggle.addEventListener("click", togglePowerState);
    if (panelQuickPause) panelQuickPause.addEventListener("click", togglePowerState);
    if (panelQuickBlur) {
      panelQuickBlur.addEventListener("click", () => {
        setSimState(currentState === "peeker-blur" ? "standby" : "peeker-blur");
      });
    }

    livingNotch.querySelectorAll("[data-shield-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        livingNotch.querySelectorAll("[data-shield-mode]").forEach((b) => b.classList.remove("is-active"));
        btn.classList.add("is-active");
        setSimState(btn.dataset.shieldMode === "dark" ? "peeker-dark" : "peeker-blur");
      });
    });

    livingNotch.querySelectorAll("[data-angle-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        livingNotch.querySelectorAll("[data-angle-mode]").forEach((b) => b.classList.remove("is-active"));
        btn.classList.add("is-active");
      });
    });

    desktopScreen.addEventListener("mousemove", (event) => {
      if (currentState !== "standby" || isExpanded) return;
      const rect = desktopScreen.getBoundingClientRect();
      const nx = ((event.clientX - rect.left) / rect.width - 0.5) * 2;
      const ny = ((event.clientY - rect.top) / rect.height - 0.5) * 2;
      const dx = Math.max(-2.6, Math.min(2.6, nx * 2.5)).toFixed(2);
      const dy = Math.max(-1.6, Math.min(1.6, ny * 1.4)).toFixed(2);
      livingNotch.querySelectorAll("[data-eye]").forEach((eye) => {
        eye.style.transform = `translate(${dx}px, ${dy}px)`;
      });
    });

    desktopScreen.addEventListener("mouseleave", () => {
      if (currentState !== "standby") return;
      livingNotch.querySelectorAll("[data-eye]").forEach((eye) => {
        eye.style.transform = "";
      });
    });

    setInterval(() => {
      if (!notchEyes || currentState === "paused" || currentState === "peek" || isExpanded) return;
      notchEyes.classList.add("is-blinking");
      setTimeout(() => notchEyes.classList.remove("is-blinking"), 130);
    }, 4200);

    applyVisualClasses();
  }

  /* --------------------------------------------------------------------------
     4. Interactive Power Mode Explorer
     -------------------------------------------------------------------------- */
  const POWER_MODES = {
    adaptive: {
      title: "Mode Adaptif (Rekomendasi Harian)",
      badge: "2 FPS Eco ↔ 10 FPS Boost",
      desc: "Saat bekerja sendirian, Kove Guard AI berjalan tenang di 2 FPS untuk menghemat CPU dan baterai. Begitu terdeteksi wajah ke-2 atau postur mulai membungkuk, frekuensi pemindaian otomatis naik secara instan.",
      meterLabel: "Beban Kamera Rata-rata (Standby)",
      meterValue: "2 FPS · Hemat Baterai",
      meterWidth: "24%",
      bullets: [
        "2 FPS saat hanya wajah utama yang terdeteksi.",
        "Auto-boost 10 FPS seketika jika ada wajah tambahan, dan 5 FPS saat postur nunduk.",
        "Ideal untuk mahasiswa nugas di kafe tanpa colokan listrik.",
      ],
    },
    performance: {
      title: "Mode Cepat (Respons Maksimal)",
      badge: "10 FPS Konstan",
      desc: "Menjaga kamera pada kecepatan 10 FPS penuh secara terus-menerus untuk kafe atau ruang publik yang sangat ramai dengan pergerakan cepat dari belakang.",
      meterLabel: "Frekuensi Pemindaian Aktif",
      meterValue: "10 FPS · Reaksi Instan",
      meterWidth: "92%",
      bullets: [
        "Latensi deteksi pengintip paling singkat untuk area lalu-lalang padat.",
        "Cocok saat membuka akun keuangan, skripsi, atau data organisasi sensitif.",
        "Tetap menjaga RAM di bawah 100 MB karena model YuNet hanya 227 KB.",
      ],
    },
    interval: {
      title: "Mode Interval (Hemat Ekstrem)",
      badge: "Kamera Tidur Tiap 5–60 Detik",
      desc: "Kamera mati total di sela-sela pemeriksaan berkala sehingga lampu webcam tidak menyala terus-menerus dan baterai bertahan jauh lebih lama.",
      meterLabel: "Siklus Kamera Hardware",
      meterValue: "Tidur Penuh di Sela Scan",
      meterWidth: "10%",
      bullets: [
        "Sensor webcam dibuka singkat untuk scan, lalu dilepas total saat jeda.",
        "Living Notch menampilkan kelopak mata istirahat saat kamera sedang tidur.",
        "Bisa diatur jeda 5 hingga 60 detik langsung dari tab Setelan.",
      ],
    },
  };

  function initPowerExplorer() {
    const tabs = document.querySelectorAll("[data-power-mode]");
    const titleEl = document.getElementById("powerTitle");
    const badgeEl = document.getElementById("powerBadge");
    const descEl = document.getElementById("powerDesc");
    const meterLabelEl = document.getElementById("powerMeterLabel");
    const meterValEl = document.getElementById("powerMeterValue");
    const meterFillEl = document.getElementById("powerMeterFill");
    const bulletsEl = document.getElementById("powerBullets");

    if (!tabs.length) return;

    tabs.forEach((tab) => {
      tab.addEventListener("click", () => {
        const mode = POWER_MODES[tab.dataset.powerMode];
        if (!mode) return;

        tabs.forEach((t) => {
          const active = t === tab;
          t.classList.toggle("is-active", active);
          t.setAttribute("aria-selected", String(active));
        });

        if (titleEl) titleEl.textContent = mode.title;
        if (badgeEl) badgeEl.textContent = mode.badge;
        if (descEl) descEl.textContent = mode.desc;
        if (meterLabelEl) meterLabelEl.textContent = mode.meterLabel;
        if (meterValEl) meterValEl.textContent = mode.meterValue;
        if (meterFillEl) meterFillEl.style.width = mode.meterWidth;
        if (bulletsEl) {
          bulletsEl.innerHTML = mode.bullets.map((item) => `<li>${item}</li>`).join("");
        }
      });
    });
  }

  /* --------------------------------------------------------------------------
     5. Fullscreen Privacy Shield Demo, Download Modal & Pre-Order Modal
     -------------------------------------------------------------------------- */
  function initOverlaysAndModals() {
    const fullShield = document.getElementById("fullShieldOverlay");
    const closeFullShieldBtn = document.getElementById("closeFullShieldBtn");
    const openFullShieldBtns = document.querySelectorAll("[data-open-full-shield]");

    const downloadModal = document.getElementById("downloadModal");
    const closeDownloadModalBtn = document.getElementById("closeDownloadModalBtn");
    const modalCloseFooterBtn = document.getElementById("modalCloseFooterBtn");
    const downloadTriggers = document.querySelectorAll("[data-download-trigger]");
    const modalDynamicStatus = document.getElementById("modalDynamicStatus");
    const modalDirectDownloadBtn = document.getElementById("modalDirectDownloadBtn");

    const preorderModal = document.getElementById("preorderModal");
    const closePreorderBtn = document.getElementById("closePreorderBtn");
    const preorderTriggers = document.querySelectorAll("[data-preorder-trigger]");
    const preorderSummaryText = document.getElementById("preorderSummaryText");
    const copyPreorderBtn = document.getElementById("copyPreorderBtn");
    const waPreorderBtn = document.getElementById("waPreorderBtn");
    const shopeeLinkBtn = document.getElementById("shopeeLinkBtn");
    const tokopediaLinkBtn = document.getElementById("tokopediaLinkBtn");
    const tiktokLinkBtn = document.getElementById("tiktokLinkBtn");

    let selectedProduct = "Kove Fortress";
    let selectedLapSize = "14 inci";
    let selectedPackage = "Early-Bird Mahasiswa";

    function syncProductButtons() {
      document.querySelectorAll("[data-product-variant]").forEach((btn) => {
        btn.classList.toggle("is-active", btn.dataset.productVariant === selectedProduct);
      });
    }

    function updatePreorderSummary() {
      const isCampus = selectedProduct === "Kove Campus";
      const productPrice = isCampus ? `${cfg.campusPrice}*` : cfg.fortressPrice;
      const productDetail = isCampus
        ? "Foldable 3-panel privacy screen + Kove Guard AI"
        : "3-in-1 lengkap (Sleeve PU leather + Stand 15°–25° + 3-panel privacy) + Kove Guard AI";

      const msg =
        `Halo tim KOVE! Saya tertarik pesan paket ${selectedProduct}:\n` +
        `• Paket Produk: ${selectedProduct} (${productPrice})\n` +
        `• Isi Paket: ${productDetail}\n` +
        `• Ukuran Laptop: ${selectedLapSize}\n` +
        `• Program: ${selectedPackage}\n` +
        `• Bonus: Aplikasi Kove Guard AI (${cfg.version}) + ${cfg.sleeveWarranty}`;
      if (preorderSummaryText) {
        preorderSummaryText.textContent = msg;
      }
      if (waPreorderBtn) {
        if (cfg.whatsappNumber && cfg.whatsappNumber.trim()) {
          const cleanPhone = cfg.whatsappNumber.replace(/[^0-9]/g, "");
          waPreorderBtn.href = `https://wa.me/${cleanPhone}?text=${encodeURIComponent(msg)}`;
          waPreorderBtn.style.display = "inline-flex";
        } else {
          waPreorderBtn.style.display = "none";
        }
      }
      if (shopeeLinkBtn) {
        shopeeLinkBtn.style.display = cfg.shopeeUrl ? "inline-flex" : "none";
        if (cfg.shopeeUrl) shopeeLinkBtn.href = cfg.shopeeUrl;
      }
      if (tokopediaLinkBtn) {
        tokopediaLinkBtn.style.display = cfg.tokopediaUrl ? "inline-flex" : "none";
        if (cfg.tokopediaUrl) tokopediaLinkBtn.href = cfg.tokopediaUrl;
      }
      if (tiktokLinkBtn) {
        tiktokLinkBtn.style.display = cfg.tiktokShopUrl ? "inline-flex" : "none";
        if (cfg.tiktokShopUrl) tiktokLinkBtn.href = cfg.tiktokShopUrl;
      }
    }

    function openFullShield() {
      if (!fullShield) return;
      fullShield.classList.add("is-open");
      fullShield.setAttribute("aria-hidden", "false");
    }

    function closeFullShield() {
      if (!fullShield) return;
      fullShield.classList.remove("is-open");
      fullShield.setAttribute("aria-hidden", "true");
    }

    function triggerDirectDownload(url, filename) {
      const a = document.createElement("a");
      a.href = url;
      a.setAttribute("download", filename || cfg.installerName);
      a.style.display = "none";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    }

    function openDownloadModal() {
      if (!downloadModal) return;
      const modalTitleEl = document.getElementById("downloadModalTitle");
      const hasUrl = Boolean(cfg.downloadUrl && cfg.downloadUrl.trim());
      if (hasUrl) {
        triggerDirectDownload(cfg.downloadUrl, cfg.installerName);
        if (modalTitleEl) {
          modalTitleEl.textContent = `Unduhan Dimulai (${cfg.installerName})`;
        }
      } else if (modalTitleEl) {
        modalTitleEl.textContent = `Unduh ${cfg.appName}`;
      }

      if (modalDynamicStatus) {
        if (hasUrl) {
          modalDynamicStatus.innerHTML = `
            <strong>File Installer Sedang Diunduh (${cfg.installerSize}):</strong><br>
            Jika browser belum otomatis mengunduh <code>${cfg.installerName}</code>, gunakan tombol oranye di bawah untuk mengunduh ulang.
          `;
        } else {
          modalDynamicStatus.innerHTML = `
            <strong>Siap Dihubungkan ke Link Rilis Publik:</strong><br>
            Installer lokal sudah terkompilasi di <code>${cfg.localInstallerPath}</code> (${cfg.installerSize}). Isi properti <code>downloadUrl</code> di <code>web/site-config.js</code> untuk mengaktifkan unduhan langsung.
          `;
        }
      }
      if (modalDirectDownloadBtn) {
        if (hasUrl) {
          modalDirectDownloadBtn.href = cfg.downloadUrl;
          modalDirectDownloadBtn.setAttribute("download", cfg.installerName);
          modalDirectDownloadBtn.style.display = "inline-flex";
        } else {
          modalDirectDownloadBtn.style.display = "none";
        }
      }
      downloadModal.classList.add("is-open");
      downloadModal.setAttribute("aria-hidden", "false");
    }

    function closeDownloadModal() {
      if (!downloadModal) return;
      downloadModal.classList.remove("is-open");
      downloadModal.setAttribute("aria-hidden", "true");
    }

    function openPreorderModal(defaultProduct) {
      if (!preorderModal) return;
      if (defaultProduct === "Kove Campus" || defaultProduct === "Kove Fortress") {
        selectedProduct = defaultProduct;
      }
      syncProductButtons();
      updatePreorderSummary();
      preorderModal.classList.add("is-open");
      preorderModal.setAttribute("aria-hidden", "false");
    }

    function closePreorderModal() {
      if (!preorderModal) return;
      preorderModal.classList.remove("is-open");
      preorderModal.setAttribute("aria-hidden", "true");
    }

    openFullShieldBtns.forEach((btn) => btn.addEventListener("click", openFullShield));
    if (closeFullShieldBtn) closeFullShieldBtn.addEventListener("click", closeFullShield);
    if (fullShield) {
      fullShield.addEventListener("click", (e) => {
        if (e.target === fullShield) closeFullShield();
      });
    }

    downloadTriggers.forEach((btn) => btn.addEventListener("click", openDownloadModal));
    if (closeDownloadModalBtn) closeDownloadModalBtn.addEventListener("click", closeDownloadModal);
    if (modalCloseFooterBtn) modalCloseFooterBtn.addEventListener("click", closeDownloadModal);
    if (downloadModal) {
      downloadModal.addEventListener("click", (e) => {
        if (e.target === downloadModal) closeDownloadModal();
      });
    }

    preorderTriggers.forEach((btn) => {
      btn.addEventListener("click", () => openPreorderModal(btn.dataset.defaultProduct));
    });
    if (closePreorderBtn) closePreorderBtn.addEventListener("click", closePreorderModal);
    if (preorderModal) {
      preorderModal.addEventListener("click", (e) => {
        if (e.target === preorderModal) closePreorderModal();
      });
    }

    document.querySelectorAll("[data-product-variant]").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedProduct = btn.dataset.productVariant;
        syncProductButtons();
        updatePreorderSummary();
      });
    });

    document.querySelectorAll("[data-lap-size]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-lap-size]").forEach((b) => b.classList.remove("is-active"));
        btn.classList.add("is-active");
        selectedLapSize = btn.dataset.lapSize;
        updatePreorderSummary();
      });
    });

    document.querySelectorAll("[data-order-tier]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-order-tier]").forEach((b) => b.classList.remove("is-active"));
        btn.classList.add("is-active");
        selectedPackage = btn.dataset.orderTier;
        updatePreorderSummary();
      });
    });

    if (copyPreorderBtn) {
      copyPreorderBtn.addEventListener("click", async () => {
        const text = preorderSummaryText ? preorderSummaryText.textContent : "";
        try {
          await navigator.clipboard.writeText(text);
          const oldText = copyPreorderBtn.textContent;
          copyPreorderBtn.textContent = "Format Pesanan Tersalin!";
          setTimeout(() => {
            copyPreorderBtn.textContent = oldText;
          }, 1800);
        } catch (_err) {
          copyPreorderBtn.textContent = "Salin manual kotak di atas";
        }
      });
    }

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        closeFullShield();
        closeDownloadModal();
        closePreorderModal();
      }
      if (e.ctrlKey && e.altKey && (e.key === "k" || e.key === "K")) {
        e.preventDefault();
        if (fullShield && fullShield.classList.contains("is-open")) {
          closeFullShield();
        } else {
          openFullShield();
        }
      }
    });
  }

  /* --------------------------------------------------------------------------
     6. FAQ Accordion, Mobile Drawer & Scroll Reveal
     -------------------------------------------------------------------------- */
  function initFaqAccordion() {
    const items = document.querySelectorAll(".faq-item");
    items.forEach((item) => {
      const trigger = item.querySelector(".faq-trigger");
      if (!trigger) return;
      trigger.addEventListener("click", () => {
        const willOpen = !item.classList.contains("is-open");
        items.forEach((other) => {
          other.classList.remove("is-open");
          const btn = other.querySelector(".faq-trigger");
          if (btn) btn.setAttribute("aria-expanded", "false");
        });
        if (willOpen) {
          item.classList.add("is-open");
          trigger.setAttribute("aria-expanded", "true");
        }
      });
    });
  }

  function initMobileNav() {
    const toggle = document.getElementById("navToggle");
    const drawer = document.getElementById("mobileDrawer");
    if (!toggle || !drawer) return;

    toggle.addEventListener("click", () => {
      const open = drawer.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", String(open));
      drawer.setAttribute("aria-hidden", String(!open));
    });

    drawer.querySelectorAll("a, button").forEach((el) => {
      el.addEventListener("click", () => {
        drawer.classList.remove("is-open");
        toggle.setAttribute("aria-expanded", "false");
        drawer.setAttribute("aria-hidden", "true");
      });
    });
  }

  function initScrollReveal() {
    const targets = document.querySelectorAll(".reveal");
    if (!targets.length) return;
    if (!("IntersectionObserver" in window)) {
      targets.forEach((el) => el.classList.add("is-visible"));
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -30px 0px" }
    );

    targets.forEach((el) => observer.observe(el));
  }

  document.addEventListener("DOMContentLoaded", () => {
    hydrateMetadata();
    initSleeveSwitcher();
    initLivingNotchSimulator();
    initPowerExplorer();
    initOverlaysAndModals();
    initFaqAccordion();
    initMobileNav();
    initScrollReveal();
  });
})();
