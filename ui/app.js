/* NovaPrism Launcher Frontend Controller */

const state = {
  settings: {},
  accounts: [],
  activeAccountId: null,
  instances: [],
  mcVersions: [],
  runningInstances: [],
  launchingInstances: [],
  logs: [],
  filters: {
    instanceSearch: "",
    instanceLoader: "",
    modSource: "modrinth",
    onlyPresetMods: false,
    modPage: 0,
    modLimit: 20,
  },
  detailInstanceId: null,
  detailMods: [],
  currentModDetail: null,
  presets: [],
  activePresetId: null,
  presetResolved: null,
  presetChosenCombo: null,
  newPresetCover: "violet",
  newPresetIcon: "prism",
  lastModItems: [],
  targetInstalledCatalog: [],
  newInstCover: "emerald",
  newInstIcon: "prism",
  detailEditCover: "emerald",
  detailEditIcon: "prism",
  offlineTheme: "violet",
  packKind: "resourcepack",
  activeScreenshot: null,
  lastLaunchInstanceId: "",
  deferHeavyMedia: Boolean(document.getElementById("splash-intro")),
  appVersion: "1.1.4",
  updateInfo: null,
  updateChecking: false,
  updateDownloading: false,
  updateProgressPct: 0,
  activeTaskBusy: false,
  activeTaskCancellable: false,
  gameSessionStartedAt: 0,
  gameTimerHandle: null,
};

const JVM_PRESETS = {
  aikar: "-XX:+UseG1GC -XX:+ParallelRefProcEnabled -XX:MaxGCPauseMillis=200 -XX:+UnlockExperimentalVMOptions -XX:+DisableExplicitGC -XX:+AlwaysPreTouch -XX:G1NewSizePercent=30 -XX:G1MaxNewSizePercent=40 -XX:G1HeapRegionSize=8M -XX:G1ReservePercent=20",
  zgc: "-XX:+UseZGC -XX:+ZGenerational -XX:+AlwaysPreTouch -XX:+DisableExplicitGC",
  shenandoah: "-XX:+UseShenandoahGC -XX:ShenandoahGCMode=iu -XX:+AlwaysPreTouch",
  g1gc: "-XX:+UseG1GC -XX:+UnlockExperimentalVMOptions -XX:G1NewSizePercent=20 -XX:G1ReservePercent=20 -XX:MaxGCPauseMillis=50",
  lite: "-XX:+UseSerialGC -XX:MinHeapFreeRatio=5 -XX:MaxHeapFreeRatio=15",
};

const UI_ICONS = {
  play: `<svg viewBox="0 0 24 24" fill="currentColor" style="width:13px;height:13px"><polygon points="6 4 20 12 6 20 6 4"/></svg>`,
  stop: `<svg viewBox="0 0 24 24" fill="currentColor" style="width:12px;height:12px"><rect x="5" y="5" width="14" height="14" rx="2"/></svg>`,
  gear: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" style="width:15px;height:15px"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>`,
  image: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" style="width:14px;height:14px"><rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/></svg>`,
  sparkles: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="width:14px;height:14px"><path d="M12 3l1.8 4.8L19 9.5l-5.2 1.7L12 16l-1.8-4.8L5 9.5l5.2-1.7L12 3z"/></svg>`,
  download: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="width:12px;height:12px;vertical-align:-2px"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>`,
  check: `<svg viewBox="0 0 24 24" fill="none" stroke="#34d399" stroke-width="2.4" style="width:14px;height:14px;vertical-align:-2px"><polyline points="20 6 9 17 4 12"/></svg>`,
  cross: `<svg viewBox="0 0 24 24" fill="none" stroke="#f87171" stroke-width="2.4" style="width:14px;height:14px;vertical-align:-2px"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>`,
};

const INSTANCE_ICONS = {
  prism: `<img src="assets/novaprism.svg" alt="" />`,
  cube: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/></svg>`,
  sword: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M14.5 17.5L3 6V3h3l11.5 11.5"/><path d="M13 19l6-6"/><path d="M16 16l4 4"/><path d="M19 21l2-2"/></svg>`,
  pickaxe: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M14.5 5.5L18.5 9.5"/><path d="M3 21l9.5-9.5"/><path d="M12 4c3.5-1.5 7 0 9 3-3 1-5.5 3.5-6.5 6.5L10.5 9.5C11 7 11.5 5.5 12 4z"/></svg>`,
  flame: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 2c1 4-2 6-2 10a4 4 0 0 0 8 0c0-3-2-5-2-8 2 1 4 4 4 8a8 8 0 1 1-16 0c0-4 3-7 8-10z"/></svg>`,
  sparkles: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 3l1.8 4.8L19 9.5l-5.2 1.7L12 16l-1.8-4.8L5 9.5l5.2-1.7L12 3z"/><path d="M19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9L19 15z"/></svg>`,
  compass: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="9"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/></svg>`,
  cpu: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="6" y="6" width="12" height="12" rx="2"/><rect x="10" y="10" width="4" height="4"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/></svg>`,
  shield: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 2l8 4v6c0 5.5-3.8 9.7-8 11-4.2-1.3-8-5.5-8-11V6l8-4z"/></svg>`,
};

function instIconHtml(inst) {
  if (inst.custom_icon_url) {
    return `<img src="${escapeHtml(inst.custom_icon_url)}" alt="" />`;
  }
  const key = inst.icon && INSTANCE_ICONS[inst.icon] ? inst.icon : "prism";
  return INSTANCE_ICONS[key];
}

function instIconClass(inst) {
  if (inst.custom_icon_url) return "";
  const key = inst.icon && INSTANCE_ICONS[inst.icon] ? inst.icon : "prism";
  return key === "prism" ? "has-svg" : "";
}

function renderIconPicker(containerId, activeIcon, onSelect) {
  const box = document.getElementById(containerId);
  if (!box) return;
  box.innerHTML = Object.entries(INSTANCE_ICONS)
    .map(
      ([key, svg]) =>
        `<button type="button" class="icon-opt ${activeIcon === key ? "active" : ""}" data-icon="${key}" title="${key}">${svg}</button>`
    )
    .join("");
  box.querySelectorAll(".icon-opt").forEach((btn) => {
    btn.onclick = () => {
      box.querySelectorAll(".icon-opt").forEach((x) => x.classList.remove("active"));
      btn.classList.add("active");
      onSelect(btn.dataset.icon);
    };
  });
}

const api = () => window.pywebview?.api;

// ---- Helpers ----

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatNum(n) {
  const num = Number(n || 0);
  if (num >= 1_000_000) return `${(num / 1_000_000).toFixed(1)}M`;
  if (num >= 1_000) return `${(num / 1_000).toFixed(1)}K`;
  return String(num);
}

function formatDuration(sec) {
  const s = Number(sec || 0);
  const en = _isEn();
  if (s < 60) return en ? `${s}s` : `${s} сек`;
  const m = Math.floor(s / 60);
  if (m < 60) return en ? `${m}m` : `${m} мин`;
  return en ? `${(m / 60).toFixed(1)}h` : `${(m / 60).toFixed(1)} ч`;
}

function steveFallbackSvg(name) {
  const initials = escapeHtml((name || "S").slice(0, 2).toUpperCase());
  return `<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg">
    <rect width="64" height="64" fill="#1e293b"/>
    <rect x="8" y="8" width="48" height="48" rx="8" fill="#0f766e" opacity="0.35"/>
    <rect x="16" y="24" width="10" height="8" fill="#e2e8f0"/>
    <rect x="38" y="24" width="10" height="8" fill="#e2e8f0"/>
    <rect x="20" y="26" width="5" height="6" fill="#38bdf8"/>
    <rect x="39" y="26" width="5" height="6" fill="#38bdf8"/>
    <rect x="26" y="38" width="12" height="5" fill="#94a3b8"/>
    <text x="32" y="56" text-anchor="middle" font-size="11" font-weight="700" fill="#cbd5e1">${initials}</text>
  </svg>`;
}

function avatarHtml(acc) {
  const uname = encodeURIComponent(acc.username || "Steve");
  const primary = acc.head_url || `https://minotar.net/helm/${uname}/96.png`;
  const fb1 = `https://mc-heads.net/avatar/${uname}/96`;
  return `<img src="${escapeHtml(primary)}" alt="${escapeHtml(acc.username)}" data-step="0" onerror="window.__avatarFallback(this, '${fb1}', '${escapeHtml(acc.username)}')"/>`;
}
window.__steveFallback = steveFallbackSvg;
window.__avatarFallback = (img, nextUrl, name) => {
  const step = Number(img.dataset.step || 0);
  if (step === 0 && img.src !== nextUrl) {
    img.dataset.step = "1";
    img.src = nextUrl;
    return;
  }
  img.outerHTML = steveFallbackSvg(name);
};

function showToast(msg, type = "info") {
  const box = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  box.appendChild(el);
  setTimeout(() => {
    el.classList.add("leaving");
    setTimeout(() => el.remove(), 240);
  }, 4000);
}

function openModal(id) {
  document.getElementById(id).classList.remove("hidden");
}

function closeModal(id) {
  document.getElementById(id).classList.add("hidden");
  if (id === "modal-mod-media") {
    const stage = document.getElementById("md-media-stage");
    if (stage) stage.innerHTML = "";
  } else if (id === "modal-mod-detail") {
    const gal = document.getElementById("md-gallery");
    if (gal) gal.querySelectorAll("video").forEach((v) => v.pause());
  }
}

function _syncSegmentedSlider(segEl, instant = false) {
  if (!segEl) return;
  const active = segEl.querySelector(".seg-btn.active");
  let slider = segEl.querySelector(":scope > .seg-slider");
  if (!slider) {
    slider = document.createElement("span");
    slider.className = "seg-slider";
    slider.setAttribute("aria-hidden", "true");
    segEl.prepend(slider);
    instant = true;
  }
  segEl.classList.add("has-slider");
  if (!active || active.offsetWidth === 0) {
    slider.style.opacity = "0";
    return;
  }
  const applyPos = () => {
    slider.style.opacity = "1";
    slider.style.width = `${active.offsetWidth}px`;
    slider.style.transform = `translate3d(${active.offsetLeft}px, 0, 0)`;
  };
  if (instant || document.body.dataset.anim === "off") {
    slider.classList.add("no-anim");
    applyPos();
    void slider.offsetWidth;
    slider.classList.remove("no-anim");
  } else {
    applyPos();
  }
}

function _syncAllSegmentedSliders(instant = false) {
  document.querySelectorAll(".segmented").forEach((seg) => _syncSegmentedSlider(seg, instant));
}

function _syncRangeFill(el) {
  if (!el) return;
  const min = Number(el.min || 0);
  const max = Number(el.max || 100);
  const val = Number(el.value || 0);
  const pct = max > min ? Math.max(0, Math.min(100, ((val - min) / (max - min)) * 100)) : 0;
  el.style.setProperty("--range-pct", `${pct.toFixed(1)}%`);
}

function _syncAllRangeFills(root = document) {
  root.querySelectorAll('input[type="range"]').forEach(_syncRangeFill);
}

document.addEventListener("input", (ev) => {
  if (ev.target?.matches?.('input[type="range"]')) {
    _syncRangeFill(ev.target);
  }
});

window.addEventListener("resize", () => _syncAllSegmentedSliders(true));
if (document.fonts && document.fonts.ready) {
  document.fonts.ready.then(() => _syncAllSegmentedSliders(true));
}

function switchView(viewName) {
  document.querySelectorAll(".nav-item").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === viewName);
  });
  document.querySelectorAll(".view").forEach((v) => {
    v.classList.toggle("active", v.id === `view-${viewName}`);
  });
  window.novaCenterSwitch?.();
  window.libraryVisibility?.();
  _syncAllSegmentedSliders(true);
  _syncAllRangeFills();
  requestAnimationFrame(() => _syncAllSegmentedSliders(true));
  if (viewName === "mods" && state.lastModItems.length) {
    refreshTargetInstalledCatalog().then(() => {
      if (state.lastModItems.length) renderModResults(state.lastModItems);
    });
  }
}

// ---- Events pushed from Python ----

function _formatElapsedMmSs(ms) {
  const secs = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(secs / 3600);
  const m = Math.floor((secs % 3600) / 60);
  const s = secs % 60;
  const pad = (v) => String(v).padStart(2, "0");
  return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${pad(m)}:${pad(s)}`;
}

function renderGlobalTopPill() {
  const pill = document.getElementById("global-task-pill");
  const txt = document.getElementById("global-task-text");
  const spinner = document.getElementById("global-task-spinner");
  const bar = document.getElementById("global-task-bar");
  const dot = document.getElementById("global-run-dot");
  const actions = document.getElementById("global-game-actions");
  const cancelBtn = document.getElementById("btn-pill-cancel-task");
  if (!pill || !txt) return;

  if (state.activeTaskBusy) {
    pill.classList.remove("hidden", "running-mode");
    spinner?.classList.remove("hidden");
    bar?.classList.remove("hidden");
    dot?.classList.add("hidden");
    actions?.classList.add("hidden");
    if (cancelBtn) {
      cancelBtn.classList.toggle("hidden", !state.activeTaskCancellable);
      const lbl = document.getElementById("lbl-pill-cancel");
      if (lbl) lbl.textContent = _isEn() ? "Cancel" : "Прервать";
    }
    return;
  }

  cancelBtn?.classList.add("hidden");

  const runningId = state.runningInstances?.[0];
  if (runningId) {
    if (!state.gameSessionStartedAt) state.gameSessionStartedAt = Date.now();
    if (!state.gameTimerHandle) {
      state.gameTimerHandle = setInterval(() => {
        if (state.runningInstances?.length && !state.activeTaskBusy) {
          renderGlobalTopPill();
        }
      }, 1000);
    }
    const inst = state.instances.find((i) => i.id === runningId);
    const name = inst ? inst.name : "Minecraft";
    const en = _isEn();
    const elapsed = _formatElapsedMmSs(Date.now() - state.gameSessionStartedAt);
    txt.textContent = en ? `Running: ${name} · ${elapsed}` : `В игре: ${name} · ${elapsed}`;
    window.libraryStage?.(runningId,txt);
    pill.dataset.runningId = runningId;
    pill.classList.remove("hidden");
    pill.classList.add("running-mode");
    spinner?.classList.add("hidden");
    bar?.classList.add("hidden");
    dot?.classList.remove("hidden");
    actions?.classList.remove("hidden");
    const rLbl = document.getElementById("lbl-pill-restart");
    const kLbl = document.getElementById("lbl-pill-kill");
    if (rLbl) rLbl.textContent = en ? "Restart" : "Рестарт";
    if (kLbl) kLbl.textContent = en ? "Force Kill" : "Закрыть";
    return;
  }

  state.gameSessionStartedAt = 0;
  if (state.gameTimerHandle) {
    clearInterval(state.gameTimerHandle);
    state.gameTimerHandle = null;
  }
  pill.classList.add("hidden");
  pill.classList.remove("running-mode");
}

window.novaOnProgress = function (status, progress, max, cancellable = false) {
  const txt = document.getElementById("global-task-text");
  const fill = document.getElementById("global-task-bar-fill");
  if (!status && progress === 0 && max === 0) {
    state.activeTaskBusy = false;
    state.activeTaskCancellable = false;
    renderGlobalTopPill();
    return;
  }
  state.activeTaskBusy = true;
  state.activeTaskCancellable = !!cancellable;
  if (status && txt) txt.textContent = status;
  const pct = max > 0 ? Math.min(100, Math.round((progress / max) * 100)) : 25;
  if (fill) fill.style.width = `${pct}%`;
  renderGlobalTopPill();
};

const LOG_LIMIT = 1500;
const _logPending = [];
let _logFlushScheduled = false;

window.novaOnLogs = function (lines) {
  if (!lines.length) return;
  const tail = lines.length > LOG_LIMIT ? lines.slice(-LOG_LIMIT) : lines;
  for (const buffer of [state.logs, _logPending]) {
    buffer.push(...tail);
    if (buffer.length > LOG_LIMIT) buffer.splice(0, buffer.length - LOG_LIMIT);
  }
  if (_logFlushScheduled) return;
  _logFlushScheduled = true;
  requestAnimationFrame(() => {
    _logFlushScheduled = false;
    if (_logPending.length) renderConsoleBatch(_logPending.splice(0));
  });
};

window.novaOnLog = (line) => window.novaOnLogs([line]);

window.novaOnInstancesUpdated = function (instances, runningIds, launchingIds = null) {
  state.instances = instances || state.instances;
  state.runningInstances = runningIds || state.runningInstances;
  window.novaCenterMode?.();
  if (Array.isArray(launchingIds)) state.launchingInstances = launchingIds;
  window.libraryChanged?.();
  renderInstances();
  renderTargetInstanceSelect();
  updateRunningBadge();
  if (document.getElementById("view-mods")?.classList.contains("active") && state.lastModItems.length) {
    refreshTargetInstalledCatalog().then(() => renderModResults(state.lastModItems));
  }
};

window.novaOnAccountsUpdated = function (payload) {
  if (!payload) return;
  state.accounts = payload.accounts || [];
  state.activeAccountId = payload.active_id || null;
  renderAccounts();
  renderSidebarAccount();
};

window.novaOnToast = function (msg, type) {
  showToast(msg, type || "info");
};

window.novaOnCrashReport = function (report) {
  renderCrashReport(report);
};

window.novaSwitchView = function (viewName) {
  if (viewName) switchView(viewName);
};

window.novaOnSettingsUpdated = function (settings) {
  if (settings) applySettingsToUI(settings);
};

// ---- Rendering: Accounts ----

function renderSidebarAccount() {
  const active = state.accounts.find((a) => a.id === state.activeAccountId) || state.accounts[0];
  const avatarBox = document.getElementById("sidebar-avatar");
  const nameEl = document.getElementById("sidebar-account-name");
  const typeEl = document.getElementById("sidebar-account-type");

  if (!active) {
    avatarBox.innerHTML = steveFallbackSvg("?");
    nameEl.textContent = "Нет аккаунта";
    typeEl.textContent = "Добавить профиль";
    return;
  }
  avatarBox.innerHTML = avatarHtml(active);
  nameEl.textContent = active.username;
  typeEl.textContent = active.type === "microsoft"
    ? (_isEn() ? "Microsoft (Licensed)" : "Microsoft (Лицензия)")
    : (_isEn() ? "Offline Profile" : "Offline профиль");
}

function renderAccounts() {
  const grid = document.getElementById("account-cards-grid");
  const en = _isEn();
  if (!state.accounts.length) {
    grid.innerHTML = `
      <div class="empty-state" style="grid-column: 1/-1">
        <h3>${en ? "No account cards yet" : "Пока нет карт аккаунтов"}</h3>
        <p>${en ? "Create an Offline profile in 1 click or sign in with an official Microsoft account." : "Добавьте Offline-профиль в 1 клик (без Microsoft) или войдите через официальный Microsoft аккаунт."}</p>
      </div>`;
    return;
  }

  grid.innerHTML = state.accounts
    .map((acc, idx) => {
      const isActive = acc.id === state.activeAccountId;
      const isMsa = acc.type === "microsoft";
      const theme = acc.card_theme || (isMsa ? "emerald" : "violet");
      return `
      <div class="account-card theme-${escapeHtml(theme)} ${isActive ? "active" : ""}" style="--i:${Math.min(idx, 12)}">
        <div class="account-card-visual">
          <div class="skin3d-stage" title="${en ? "Drag to rotate 3D skin" : "Перетащите мышкой для вращения 3D-скина"}">
            <canvas class="skin3d-canvas" width="184" height="224" data-acc-idx="${idx}"></canvas>
            <span class="skin3d-hint">3D</span>
          </div>
          <div class="acc-info">
            <div class="acc-name">${escapeHtml(acc.username)}</div>
            <div class="acc-badges">
              <span class="acc-type-pill ${isMsa ? "msa" : "offline"}">${isMsa ? "Microsoft" : "Offline"}</span>
              ${isActive ? `<span class="acc-active-pill">${en ? "Active" : "Активен"}</span>` : ""}
            </div>
            <div class="acc-uuid" style="margin-top:6px">UUID: ${escapeHtml(acc.uuid)}</div>
          </div>
        </div>
        <div class="acc-actions">
          ${
            !isActive
              ? `<button class="btn btn-primary btn-sm" onclick="window.activateAccount('${escapeHtml(acc.id)}')">${en ? "Select" : "Выбрать"}</button>`
              : ""
          }
          ${
            isMsa
              ? `<button class="btn btn-glass btn-sm" onclick="window.refreshMsAccount('${escapeHtml(acc.id)}')">${en ? "Refresh Token" : "Обновить токен"}</button>
                 <button class="btn btn-glass btn-sm" onclick="window.uploadMojangSkin('${escapeHtml(acc.id)}', 'classic')">${en ? "To Mojang" : "В Mojang"}</button>
                 <button class="btn btn-glass btn-sm" onclick="window.uploadMojangSkin('${escapeHtml(acc.id)}', 'slim')" title="${en ? "Slim arms (Alex)" : "Тонкие руки (Alex)"}">${en ? "To Mojang Slim" : "В Mojang Slim"}</button>`
              : ""
          }
          <button class="btn btn-glass btn-sm" onclick="window.uploadAccountSkin('${escapeHtml(acc.id)}')">${en ? "Skin (PNG)" : "Скин (PNG)"}</button>
          <button class="btn btn-danger btn-sm" onclick="window.deleteAccount('${escapeHtml(acc.id)}')">${en ? "Delete" : "Удалить"}</button>
        </div>
      </div>`;
    })
    .join("");

  if (!state.deferHeavyMedia && typeof window.mountSkin3D === "function") {
    grid.querySelectorAll("canvas.skin3d-canvas").forEach((canvas) => {
      const acc = state.accounts[Number(canvas.dataset.accIdx)];
      if (acc) window.mountSkin3D(canvas, acc.skin_data_url || "");
    });
  }
}

window.activateAccount = async (id) => {
  try {
    const res = await api().set_active_account(id);
    window.novaOnAccountsUpdated(res);
    showToast(_isEn() ? "Active account switched" : "Активный аккаунт переключён", "success");
  } catch (e) {
    showToast(String(e), "error");
  }
};

window.refreshMsAccount = async (id) => {
  try {
    window.novaOnProgress(_isEn() ? "Refreshing Microsoft token..." : "Обновление Microsoft токена...", 40, 100);
    const res = await api().refresh_account(id);
    window.novaOnAccountsUpdated(res);
    showToast(_isEn() ? "Microsoft token refreshed" : "Токен Microsoft обновлён", "success");
  } catch (e) {
    showToast(String(e), "error");
  } finally {
    window.novaOnProgress("", 0, 0);
  }
};

window.deleteAccount = async (id) => {
  try {
    const res = await api().remove_account(id);
    window.novaOnAccountsUpdated(res);
    showToast(_isEn() ? "Account card removed" : "Карта аккаунта удалена", "info");
  } catch (e) {
    showToast(String(e), "error");
  }
};

window.uploadAccountSkin = async (id) => {
  try {
    const res = await api().pick_account_skin(id);
    if (res) {
      window.novaOnAccountsUpdated(res);
      showToast(_isEn() ? "Local profile skin updated" : "Локальный скин профиля обновлён", "success");
    }
  } catch (e) {
    showToast(String(e), "error");
  }
};

window.uploadMojangSkin = async (id, variant = "classic") => {
  try {
    window.novaOnProgress(_isEn() ? "Uploading skin to Mojang..." : "Загрузка скина в Mojang...", 50, 100);
    const res = await api().upload_mojang_skin(id, variant);
    if (res) {
      window.novaOnAccountsUpdated(res);
      showToast(
        _isEn()
          ? `Skin uploaded to Mojang profile (${variant})!`
          : `Скин успешно загружен в профиль Mojang (${variant})!`,
        "success"
      );
    }
  } catch (e) {
    showToast(String(e), "error");
  } finally {
    window.novaOnProgress("", 0, 0);
  }
};

// ---- Rendering: Instances ----

function instBannerHtml(inst) {
  if (!inst.custom_banner_url) return "";
  if (inst.custom_banner_type === "video") {
    if (state.deferHeavyMedia) return "";
    return `<video class="inst-banner-media" src="${escapeHtml(inst.custom_banner_url)}" muted loop playsinline preload="metadata"></video><div class="inst-banner-scrim"></div>`;
  }
  return `<img class="inst-banner-media" src="${escapeHtml(inst.custom_banner_url)}" alt="" /><div class="inst-banner-scrim"></div>`;
}

function instAmbientHtml(inst) {
  if (inst.custom_banner_type === "video" && inst.custom_banner_url && !state.deferHeavyMedia) {
    return `<div class="inst-ambient-wrap"><canvas class="inst-ambient-layer" width="24" height="14"></canvas></div>`;
  }
  if (inst.custom_banner_type === "image" && inst.custom_banner_url) {
    return `<div class="inst-ambient-wrap"><img class="inst-ambient-layer" src="${escapeHtml(inst.custom_banner_url)}" alt="" /></div>`;
  }
  return `<div class="inst-ambient-wrap"><div class="inst-ambient-layer cover-${escapeHtml(inst.cover || "emerald")}"></div></div>`;
}

function bindBannerHoverVideos() {
  document.querySelectorAll(".instance-card, .hero-card").forEach((card) => {
    const vid = card.querySelector("video.inst-banner-media");
    const canvas = card.querySelector("canvas.inst-ambient-layer");
    if (!vid) return;

    const drawAmbientFrame = () => {
      if (!canvas || vid.readyState < 2) return;
      const ctx = canvas.getContext("2d");
      if (ctx) {
        try {
          ctx.drawImage(vid, 0, 0, canvas.width, canvas.height);
        } catch (_) {}
      }
    };

    vid.addEventListener("loadeddata", drawAmbientFrame);
    vid.addEventListener("seeked", drawAmbientFrame);

    let rafId = 0;
    let lastDraw = 0;
    const tick = (now) => {
      if (now - lastDraw >= 66) {
        lastDraw = now;
        drawAmbientFrame();
      }
      if (!vid.paused && !vid.ended) {
        rafId = requestAnimationFrame(tick);
      }
    };

    card.onmouseenter = () => {
      vid.play().then(() => {
        cancelAnimationFrame(rafId);
        rafId = requestAnimationFrame(tick);
      }).catch(() => {});
    };
    card.onmouseleave = () => {
      vid.pause();
      cancelAnimationFrame(rafId);
    };
  });
}

function renderDetailBannerPreview(inst) {
  const box = document.getElementById("detail-banner-preview");
  if (!box || !inst) return;
  box.className = `detail-banner-preview cover-${escapeHtml(inst.cover || "emerald")}`;
  if (!inst.custom_banner_url) {
    box.innerHTML = "";
    return;
  }
  if (inst.custom_banner_type === "video") {
    box.innerHTML = `<video class="inst-banner-media" src="${escapeHtml(inst.custom_banner_url)}" muted loop autoplay playsinline></video>`;
  } else {
    box.innerHTML = `<img class="inst-banner-media" src="${escapeHtml(inst.custom_banner_url)}" alt="" />`;
  }
}

function renderInstances() {
  const heroBox = document.getElementById("hero-instance-container");
  const grid = document.getElementById("instances-grid");

  const filtered = state.instances.filter((inst) => {
    const matchesSearch = inst.name.toLowerCase().includes(state.filters.instanceSearch.toLowerCase());
    const matchesLoader = !state.filters.instanceLoader || inst.loader === state.filters.instanceLoader;
    return matchesSearch && matchesLoader;
  });

  if (state.instances.length > 0) {
    const hero = state.instances[0];
    const isRunning = state.runningInstances.includes(hero.id);
    const isLaunching = state.launchingInstances.includes(hero.id);
    const en = _isEn();
    heroBox.innerHTML = `
      <div class="hero-card">
        ${instAmbientHtml(hero)}
        ${instBannerHtml(hero)}
        <div class="hero-left">
          <div class="hero-icon cover-${escapeHtml(hero.cover || "emerald")} ${instIconClass(hero)}">
            ${instIconHtml(hero)}
          </div>
          <div>
            <div class="hero-kicker">${isLaunching ? (en ? "Preparing launch..." : "Подготовка / установка...") : (hero.last_played ? (en ? "Recent Instance" : "Недавняя сборка") : (en ? "Ready to Play" : "Готово к запуску"))}</div>
            <div class="hero-title">${escapeHtml(hero.name)}</div>
            <div class="hero-meta">
              <span class="loader-badge">${escapeHtml(hero.loader.toUpperCase())}</span>
              <span>Minecraft ${escapeHtml(hero.mc_version)}</span>
              <span>• ${hero.mods_enabled || 0} ${en ? "mods" : "модов"}</span>
              ${hero.play_seconds ? `<span>• ${en ? "Playtime:" : "В игре:"} ${formatDuration(hero.play_seconds)}</span>` : ""}
            </div>
          </div>
        </div>
        <div class="hero-actions">
          <button class="btn btn-glass" onclick="window.openInstanceDetail('${escapeHtml(hero.id)}')">${en ? "Mods & Settings" : "Моды и настройки"}</button>
          ${
            isRunning
              ? `<button class="btn btn-danger btn-play-hero" onclick="window.stopGame('${escapeHtml(hero.id)}')">${UI_ICONS.stop} ${en ? "Stop" : "Остановить"}</button>`
              : isLaunching
                ? `<button class="btn btn-danger-soft btn-play-hero" onclick="window.cancelInstanceLaunch('${escapeHtml(hero.id)}')">✕ ${en ? "Cancel" : "Прервать"}</button>`
                : `<button class="btn btn-primary btn-play-hero" onclick="window.playInstance('${escapeHtml(hero.id)}')">${UI_ICONS.play} ${en ? "Play" : "Играть"}</button>`
          }
        </div>
      </div>`;
  } else {
    heroBox.innerHTML = "";
  }

  const en = _isEn();
  if (!filtered.length) {
    grid.innerHTML = `
      <div class="empty-state" style="grid-column: 1/-1">
        <img src="assets/novaprism.svg" alt="" style="width:48px;height:48px;margin-bottom:10px;opacity:0.9;" />
        <h3>${state.instances.length ? (en ? "Nothing found" : "Ничего не найдено") : (en ? "Create your first instance" : "Создайте свою первую сборку")}</h3>
        <p>${en ? "Click «Create Instance», import a .mrpack, or import from Prism Launcher." : "Нажмите «Создать сборку», импортируйте .mrpack или перенесите сборки из Prism Launcher."}</p>
      </div>`;
    bindBannerHoverVideos();
    return;
  }

  grid.innerHTML = filtered
    .map((inst, idx) => {
      const isRunning = state.runningInstances.includes(inst.id);
      const isLaunching = state.launchingInstances.includes(inst.id);
      return `
      <div class="instance-card" style="--i:${Math.min(idx, 12)}">
        ${instAmbientHtml(inst)}
        <div class="inst-banner cover-${escapeHtml(inst.cover || "emerald")}">
          ${instBannerHtml(inst)}
          <div class="inst-cube ${instIconClass(inst)}" title="${en ? "Change icon" : "Изменить иконку"}" onclick="window.openInstanceDetail('${escapeHtml(inst.id)}', 'settings')" style="cursor:pointer">${instIconHtml(inst)}</div>
          <span class="loader-badge">${escapeHtml(inst.loader)}</span>
          <button type="button" class="banner-edit-btn" title="${en ? "Change Banner (Photo / GIF / Video)" : "Сменить баннер (Фото / GIF / Видео)"}" onclick="event.stopPropagation(); window.quickPickBanner('${escapeHtml(inst.id)}')">${UI_ICONS.image}</button>
        </div>
        <div class="inst-body">
          <div class="inst-title" title="${escapeHtml(inst.name)}">${escapeHtml(inst.name)}</div>
          <div class="inst-sub">
            <span>MC ${escapeHtml(inst.mc_version)}</span>
            <span>• ${inst.mods_enabled || 0} ${en ? "mods" : "модов"}</span>
            ${inst.play_seconds ? `<span>• ${formatDuration(inst.play_seconds)}</span>` : ""}
          </div>
          <div class="inst-actions">
            ${
              isRunning
                ? `<button class="btn btn-danger btn-sm btn-play" onclick="window.stopGame('${escapeHtml(inst.id)}')">${UI_ICONS.stop} ${en ? "Stop" : "Стоп"}</button>`
                : isLaunching
                  ? `<button class="btn btn-danger-soft btn-sm btn-play" onclick="window.cancelInstanceLaunch('${escapeHtml(inst.id)}')">✕ ${en ? "Cancel" : "Прервать"}</button>`
                  : `<button class="btn btn-primary btn-sm btn-play" onclick="window.playInstance('${escapeHtml(inst.id)}')">${UI_ICONS.play} ${en ? "Play" : "Играть"}</button>`
            }
            <button class="btn btn-glass btn-sm" onclick="window.openInstanceDetail('${escapeHtml(inst.id)}', 'mods')">${en ? "Mods" : "Моды"}</button>
            <button class="btn btn-glass btn-sm" title="${en ? "Instance Settings" : "Настройки сборки"}" onclick="window.openInstanceDetail('${escapeHtml(inst.id)}', 'settings')">${UI_ICONS.gear}</button>
          </div>
        </div>
      </div>`;
    })
    .join("");
  bindBannerHoverVideos();
}

window.quickPickBanner = async (instId) => {
  try {
    const updated = await api().pick_instance_banner(instId);
    if (updated) {
      state.instances = await api().list_instances();
      renderInstances();
      if (state.detailInstanceId === instId) renderDetailBannerPreview(updated);
      showToast(_isEn() ? "Instance banner updated!" : "Баннер сборки обновлён!", "success");
    }
  } catch (e) {
    showToast(String(e), "error");
  }
};

function _renderRichSelect(selectEl, btnId, menuId, items, getTitle, getSub, emptyLabel) {
  const btn = document.getElementById(btnId);
  const menu = document.getElementById(menuId);
  if (!btn || !menu) return;

  const chevron = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" style="width:13px;height:13px;opacity:0.7;flex-shrink:0"><polyline points="6 9 12 15 18 9"/></svg>`;

  if (!items.length) {
    btn.innerHTML = `<span class="pill-icon-badge cover-emerald">${INSTANCE_ICONS.prism}</span><span>${escapeHtml(emptyLabel)}</span>${chevron}`;
    menu.innerHTML = `<div class="muted" style="padding:10px">${escapeHtml(emptyLabel)}</div>`;
    return;
  }

  const active = items.find((x) => x.id === selectEl.value) || items[0];
  selectEl.value = active.id;

  btn.innerHTML = `
    <span class="pill-icon-badge cover-${escapeHtml(active.cover || "emerald")} ${instIconClass(active)}">${instIconHtml(active)}</span>
    <span>${escapeHtml(getTitle(active))}</span>
    ${chevron}`;

  menu.innerHTML = items
    .map(
      (item) => `
    <button type="button" class="rich-select-opt ${item.id === active.id ? "active" : ""}" data-val="${escapeHtml(item.id)}">
      <span class="pill-icon-badge cover-${escapeHtml(item.cover || "emerald")} ${instIconClass(item)}" style="width:28px;height:28px;border-radius:8px">${instIconHtml(item)}</span>
      <span class="rich-select-opt-meta">
        <span class="rich-select-opt-title">${escapeHtml(item.name)}</span>
        <span class="rich-select-opt-sub">${escapeHtml(getSub(item))}</span>
      </span>
    </button>`
    )
    .join("");

  btn.onclick = (e) => {
    e.stopPropagation();
    const wasHidden = menu.classList.contains("hidden");
    document.querySelectorAll(".rich-select-menu").forEach((m) => m.classList.add("hidden"));
    if (wasHidden) menu.classList.remove("hidden");
  };

  menu.querySelectorAll(".rich-select-opt").forEach((opt) => {
    opt.onclick = (e) => {
      e.stopPropagation();
      selectEl.value = opt.dataset.val;
      menu.classList.add("hidden");
      _renderRichSelect(selectEl, btnId, menuId, items, getTitle, getSub, emptyLabel);
      selectEl.dispatchEvent(new Event("change"));
    };
  });
}

function renderTargetInstanceSelect() {
  const sel = document.getElementById("mod-target-instance");
  const prev = sel.value;
  const emptyInstLbl = _isEn() ? "No instances" : "Нет сборок";
  if (!state.instances.length) {
    sel.innerHTML = `<option value="">${emptyInstLbl}</option>`;
    _renderRichSelect(sel, "btn-target-instance", "menu-target-instance", [], () => "", () => "", emptyInstLbl);
    return;
  }
  sel.innerHTML = state.instances
    .map((i) => `<option value="${escapeHtml(i.id)}">${escapeHtml(i.name)} (${escapeHtml(i.mc_version)} · ${escapeHtml(i.loader)})</option>`)
    .join("");
  if (prev && state.instances.some((i) => i.id === prev)) {
    sel.value = prev;
  }
  _renderRichSelect(
    sel,
    "btn-target-instance",
    "menu-target-instance",
    state.instances,
    (i) => `${i.name} (${i.mc_version} · ${i.loader})`,
    (i) => `Minecraft ${i.mc_version} · ${i.loader}`,
    emptyInstLbl
  );
  syncModFiltersWithTarget();
  const impSel = document.getElementById("preset-import-inst-select");
  if (impSel) {
    const prevImp = impSel.value;
    impSel.innerHTML = state.instances
      .map((i) => `<option value="${escapeHtml(i.id)}">${escapeHtml(i.name)} (${escapeHtml(i.mc_version)})</option>`)
      .join("");
    if (prevImp && state.instances.some((i) => i.id === prevImp)) impSel.value = prevImp;
  }
}

function syncModFiltersWithTarget() {
  const targetId = document.getElementById("mod-target-instance").value;
  const inst = state.instances.find((i) => i.id === targetId);
  if (!inst) return;
  const mcSel = document.getElementById("mod-mc-version");
  const loaderSel = document.getElementById("mod-loader-select");
  if ([...mcSel.options].some((o) => o.value === inst.mc_version)) {
    mcSel.value = inst.mc_version;
  }
  if (inst.loader !== "vanilla" && [...loaderSel.options].some((o) => o.value === inst.loader)) {
    loaderSel.value = inst.loader;
  }
}

function updateRunningBadge() {
  const badge = document.getElementById("running-badge");
  const stopBtn = document.getElementById("btn-stop-game");
  const running = state.runningInstances.length > 0;
  badge.classList.toggle("hidden", !running);
  stopBtn.classList.toggle("hidden", !running);
  if (!running) {
    state.gameSessionStartedAt = 0;
  }
  renderGlobalTopPill();
}

window.playInstance = async (id, quickWorld = "", quickServer = "") => {
  try {
    state.lastLaunchInstanceId = id;
    const ok = await api().launch_instance(id, quickWorld, quickServer);
    if (!ok) return;
    const en = _isEn();
    if (quickWorld) showToast(en ? `Quick joining world «${quickWorld}»` : `Быстрый вход в мир «${quickWorld}»`, "info");
    else if (quickServer) showToast(en ? `Connecting to ${quickServer}` : `Подключение к ${quickServer}`, "info");
    else showToast(en ? "Launching Minecraft..." : "Запуск Minecraft начат", "info");
  } catch (e) {
    showToast(String(e), "error");
  }
};

window.cancelInstanceLaunch = async (id) => {
  if (!id) return;
  try {
    await api().cancel_instance_launch(id);
  } catch (e) {
    showToast(String(e), "error");
  }
};

window.stopGame = async (id, force = false) => {
  try {
    await api().stop_instance(id, !!force);
    showToast(force ? (_isEn() ? "Game force-closed" : "Игра экстренно закрыта") : (_isEn() ? "Game stopped" : "Игра остановлена"), "info");
  } catch (e) {
    showToast(String(e), "error");
  }
};

window.restartGame = async (id) => {
  if (!id) return;
  try {
    await api().restart_instance(id);
    showToast(_isEn() ? "Restarting instance..." : "Перезапуск сборки...", "info");
  } catch (e) {
    showToast(String(e), "error");
  }
};

// ---- Instance Detail & Installed Mods / Auto-Updater ----

let _detailLoaderVerReq = 0;
async function refreshDetailLoaderVersions(preferredVer = "") {
  const loaderSel = document.getElementById("detail-edit-loader");
  const mcSel = document.getElementById("detail-edit-mc");
  const field = document.getElementById("detail-edit-loader-ver-field");
  const verSel = document.getElementById("detail-edit-loader-ver");
  if (!loaderSel || !mcSel || !field || !verSel) return;

  const loader = (loaderSel.value || "vanilla").toLowerCase();
  const mc = mcSel.value || "";
  const en = _isEn();
  if (loader === "vanilla") {
    field.classList.add("hidden");
    verSel.innerHTML = `<option value="">${en ? "None" : "Нет"}</option>`;
    return;
  }

  field.classList.remove("hidden");
  verSel.innerHTML = `<option value="">${en ? "Loading versions..." : "Загрузка версий..."}</option>`;
  const reqId = ++_detailLoaderVerReq;
  try {
    const vers = (await api().get_loader_versions(loader, mc)) || [];
    if (reqId !== _detailLoaderVerReq) return;
    if (!vers.length) {
      verSel.innerHTML = preferredVer
        ? `<option value="${escapeHtml(preferredVer)}">${escapeHtml(preferredVer)} (${en ? "Current" : "Текущая"})</option>`
        : `<option value="">${en ? "No versions available" : "Нет доступных версий"}</option>`;
      return;
    }
    const list = [...vers];
    if (preferredVer && !list.includes(preferredVer)) list.unshift(preferredVer);
    verSel.innerHTML = list
      .map((v, i) => {
        const tag = v === preferredVer ? (en ? " (Current)" : " (Текущая)") : (i === 0 ? (en ? " (Recommended)" : " (Рекомендуемая)") : "");
        return `<option value="${escapeHtml(v)}">${escapeHtml(v)}${tag}</option>`;
      })
      .join("");
    if (preferredVer) verSel.value = preferredVer;
  } catch (e) {
    if (reqId !== _detailLoaderVerReq) return;
    verSel.innerHTML = preferredVer
      ? `<option value="${escapeHtml(preferredVer)}">${escapeHtml(preferredVer)}</option>`
      : `<option value="">${en ? "Latest Stable" : "Последняя стабильная"}</option>`;
  }
}

window.openInstanceDetail = async (id, initialTab = "mods") => {
  document.getElementById("detail-mod-filter").value="";
  state.detailInstanceId = id;
  const inst = state.instances.find((i) => i.id === id);
  if (!inst) return;

  document.getElementById("detail-inst-name").textContent = inst.name;
  document.getElementById("detail-inst-badge").textContent = inst.loader.toUpperCase();
  document.getElementById("detail-inst-meta").textContent = `Minecraft ${inst.mc_version}${inst.loader_version ? ` · ${inst.loader_version}` : ""}`;

  document.getElementById("detail-edit-name").value = inst.name;
  const ram = inst.ram_mb || state.settings.default_ram_mb || 4096;
  document.getElementById("detail-edit-ram").value = ram;
  document.getElementById("detail-ram-val").textContent = `${ram} MB`;
  _syncRangeFill(document.getElementById("detail-edit-ram"));
  renderDetailRamHint(ram, inst.mods_count || 0);
  document.getElementById("detail-edit-jvm").value = inst.jvm_args || "";
  document.getElementById("detail-edit-w").value = inst.window_width || state.settings.window_width || 1280;
  document.getElementById("detail-edit-h").value = inst.window_height || state.settings.window_height || 720;
  document.getElementById("detail-edit-autoupdate").checked = inst.auto_update_mods !== false;

  const mcSel = document.getElementById("detail-edit-mc");
  const loaderSel = document.getElementById("detail-edit-loader");
  if (mcSel) {
    const verIds = (state.mcVersions || []).map((v) => v.id);
    if (inst.mc_version && !verIds.includes(inst.mc_version)) verIds.unshift(inst.mc_version);
    mcSel.innerHTML = verIds.map((v) => `<option value="${escapeHtml(v)}">${escapeHtml(v)}</option>`).join("");
    mcSel.value = inst.mc_version || "";
    mcSel.onchange = () => refreshDetailLoaderVersions("");
  }
  if (loaderSel) {
    loaderSel.value = (inst.loader || "vanilla").toLowerCase();
    loaderSel.onchange = () => refreshDetailLoaderVersions("");
  }
  refreshDetailLoaderVersions(inst.loader_version || "");

  state.detailEditCover = inst.cover || "emerald";
  state.detailEditIcon = inst.custom_icon_url ? "custom" : (inst.icon || "prism");
  renderDetailBannerPreview(inst);
  document.querySelectorAll("#detail-edit-covers .swatch").forEach((sw) => {
    sw.classList.toggle("active", sw.dataset.cover === state.detailEditCover);
    sw.onclick = () => {
      document.querySelectorAll("#detail-edit-covers .swatch").forEach((x) => x.classList.remove("active"));
      sw.classList.add("active");
      state.detailEditCover = sw.dataset.cover;
    };
  });
  renderIconPicker("detail-edit-icons", state.detailEditIcon, async (iconKey) => {
    state.detailEditIcon = iconKey;
    await api().set_instance_preset_icon(state.detailInstanceId, iconKey);
    state.instances = await api().list_instances();
    renderInstances();
    renderTargetInstanceSelect();
    showToast(_isEn() ? "Instance icon updated" : "Иконка сборки обновлена", "success");
  });

  document.querySelectorAll("#modal-instance-detail .tab-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === initialTab);
  });
  document.querySelectorAll("#modal-instance-detail .tab-pane").forEach((p) => {
    p.classList.toggle("active", p.id === `detail-tab-${initialTab}`);
  });

  openModal("modal-instance-detail");
  await refreshDetailMods();
  if (initialTab === "worlds") await refreshDetailWorlds();
  else if (initialTab === "servers") await refreshDetailServers();
  else if (initialTab === "packs") await refreshDetailPacks();
  else if (initialTab === "screenshots") await refreshDetailScreenshots();
};

function formatBytes(bytes) {
  const n = Number(bytes || 0);
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}

async function refreshDetailWorlds() {
  if (!state.detailInstanceId) return;
  const en = _isEn();
  const wBox = document.getElementById("detail-worlds-list");
  const bBox = document.getElementById("detail-backups-list");
  wBox.innerHTML = `<div class="muted">${en ? "Loading worlds..." : "Загрузка миров..."}</div>`;
  try {
    const [worlds, backups] = await Promise.all([
      api().list_worlds(state.detailInstanceId),
      api().list_world_backups(state.detailInstanceId, ""),
    ]);
    if (!worlds.length) {
      wBox.innerHTML = `<div class="empty-state"><h3>${en ? "No worlds yet" : "Миров пока нет"}</h3><p>${en ? "Launch the instance and create your first world to manage it and make backups here." : "Запустите сборку и создайте первый мир, чтобы управлять им и делать бэкапы отсюда."}</p></div>`;
    } else {
      wBox.innerHTML = worlds
        .map(
          (w) => `
        <div class="entity-row-card">
          <div class="entity-row-main">
            ${w.icon_url ? `<img class="entity-thumb" src="${escapeHtml(w.icon_url)}" alt="" />` : `<div class="entity-thumb">${INSTANCE_ICONS.compass}</div>`}
            <div class="entity-meta">
              <div class="entity-title">${escapeHtml(w.name)}</div>
              <div class="entity-sub">${escapeHtml(w.gamemode)} · ${en ? "Folder:" : "Папка:"} ${escapeHtml(w.folder)} · ${en ? "Backups:" : "Бэкапов:"} ${w.backup_count || 0}</div>
            </div>
          </div>
          <div class="header-actions" style="gap:6px">
            <button class="btn btn-glass btn-sm" onclick="window.backupWorld('${escapeHtml(w.folder)}')">${en ? "+ Backup" : "+ Бэкап"}</button>
            <button class="btn btn-primary btn-sm" onclick="closeModal('modal-instance-detail'); window.playInstance('${escapeHtml(state.detailInstanceId)}', '${escapeHtml(w.folder)}', '')">${UI_ICONS.play} ${en ? "Play" : "Играть"}</button>
          </div>
        </div>`
        )
        .join("");
    }
    if (!backups.length) {
      bBox.innerHTML = `<div class="muted" style="padding:6px 0">${en ? "No backups yet. Click «+ Backup» next to a world." : "Бэкапов пока нет. Нажмите «+ Бэкап» рядом с миром."}</div>`;
    } else {
      bBox.innerHTML = backups
        .map(
          (b) => `
        <div class="entity-row-card">
          <div class="entity-row-main">
            <div class="entity-thumb">${INSTANCE_ICONS.cube}</div>
            <div class="entity-meta">
              <div class="entity-title">${escapeHtml(b.filename)}</div>
              <div class="entity-sub">${formatBytes(b.size_bytes)} · ${new Date(b.created_at * 1000).toLocaleString()}</div>
            </div>
          </div>
          <div class="header-actions" style="gap:6px">
            <button class="btn btn-glass btn-sm" onclick="window.restoreWorldBackup('${escapeHtml(b.filename)}')">${en ? "Restore" : "Восстановить"}</button>
            <button class="btn btn-danger btn-sm" onclick="window.deleteWorldBackup('${escapeHtml(b.filename)}')">✕</button>
          </div>
        </div>`
        )
        .join("");
    }
  } catch (e) {
    wBox.innerHTML = `<div class="muted">${escapeHtml(e)}</div>`;
  }
}

window.backupWorld = async (folder) => {
  const en = _isEn();
  try {
    window.novaOnProgress(en ? `Archiving world «${folder}»...` : `Архивация мира «${folder}»...`, 40, 100);
    const res = await api().create_world_backup(state.detailInstanceId, folder);
    showToast(en ? `Backup created: ${res.filename}` : `Бэкап создан: ${res.filename}`, "success");
    await refreshDetailWorlds();
  } catch (e) {
    showToast(String(e), "error");
  } finally {
    window.novaOnProgress("", 0, 0);
  }
};

window.restoreWorldBackup = async (filename) => {
  try {
    const folder = await api().restore_world_backup(state.detailInstanceId, filename);
    showToast(_isEn() ? `World «${folder}» restored from backup` : `Мир «${folder}» восстановлен из бэкапа`, "success");
    await refreshDetailWorlds();
  } catch (e) {
    showToast(String(e), "error");
  }
};

window.deleteWorldBackup = async (filename) => {
  await api().delete_world_backup(state.detailInstanceId, filename);
  showToast(_isEn() ? "Backup deleted" : "Бэкап удалён", "info");
  await refreshDetailWorlds();
};

async function refreshDetailServers() {
  if (!state.detailInstanceId) return;
  const en = _isEn();
  const box = document.getElementById("detail-servers-list");
  box.innerHTML = `<div class="muted">${en ? "Pinging servers from servers.dat..." : "Пингуем серверы из servers.dat..."}</div>`;
  try {
    const owner=state.detailInstanceId;
    const servers = await api().list_servers_with_ping(owner);
    if(owner!==state.detailInstanceId) return;
    window.libraryServers?.(box,owner,servers);
    if (!servers.length) {
      box.innerHTML = `<div class="empty-state"><h3>${en ? "No servers found" : "Серверы не найдены"}</h3><p>${en ? "Add servers in Minecraft multiplayer — they will appear here with online status and quick join." : "Добавьте серверы в мультиплеере Minecraft — они автоматически появятся здесь с онлайном и быстрым входом."}</p></div>`;
      return;
    }
    box.innerHTML = servers
      .map((s) => {
        const p = s.ping || {};
        const online = !!p.online;
        const motdClean = (p.motd || s.ip).replace(/§./g, "");
        return `
        <div class="entity-row-card">
          <div class="entity-row-main">
            ${s.icon_data_url ? `<img class="entity-thumb" src="${escapeHtml(s.icon_data_url)}" alt="" />` : `<div class="entity-thumb">${INSTANCE_ICONS.sparkles}</div>`}
            <div class="entity-meta">
              <div class="entity-title">${escapeHtml(s.name)} <span class="muted" style="font-weight:400">(${escapeHtml(s.ip)})</span></div>
              <div class="entity-sub">${escapeHtml(motdClean)}</div>
            </div>
          </div>
          <div class="header-actions" style="gap:8px">
            <span class="ping-pill ${online ? "" : "offline"}">${online ? `${p.players_online}/${p.players_max} · ${p.latency_ms} ms` : (en ? "Offline" : "Офлайн")}</span>
            <button class="btn btn-primary btn-sm" onclick="closeModal('modal-instance-detail'); window.playInstance('${escapeHtml(state.detailInstanceId)}', '', '${escapeHtml(s.ip)}')">${UI_ICONS.play} ${en ? "Join" : "Подключиться"}</button>
          </div>
        </div>`;
      })
      .join("");
  } catch (e) {
    box.innerHTML = `<div class="muted">${escapeHtml(e)}</div>`;
  }
}

async function refreshDetailPacks() {
  if (!state.detailInstanceId) return;
  const en = _isEn();
  const box = document.getElementById("detail-packs-list");
  box.innerHTML = `<div class="muted">${en ? "Loading..." : "Загрузка..."}</div>`;
  try {
    const items = await api().list_packs(state.detailInstanceId, state.packKind);
    if (!items.length) {
      const label = state.packKind === "resourcepack" ? (en ? "resource packs" : "ресурспаков") : (en ? "shaders" : "шейдеров");
      box.innerHTML = `<div class="empty-state"><h3>${en ? `No ${label}` : `Нет ${label}`}</h3><p>${en ? "Click «+ Download from Browser» or drop a ZIP file into the folder." : "Нажмите «+ Скачать из каталога» или перетащите ZIP-файл в папку."}</p></div>`;
      return;
    }
    const enabledCount = items.filter((x) => x.enabled).length;
    box.innerHTML = items
      .map((p, idx) => {
        const isRp = state.packKind === "resourcepack";
        const prioControls =
          isRp && p.enabled
            ? `<span class="pack-prio-badge" title="${en ? "Load priority in options.txt" : "Приоритет загрузки в options.txt"}">#${idx + 1}</span>
               <button type="button" class="btn btn-glass btn-sm" onclick="window.movePackPriority('${escapeHtml(p.filename)}', -1)" ${idx === 0 ? "disabled" : ""} title="${en ? "Move up" : "Повысить приоритет"}">↑</button>
               <button type="button" class="btn btn-glass btn-sm" onclick="window.movePackPriority('${escapeHtml(p.filename)}', 1)" ${idx >= enabledCount - 1 ? "disabled" : ""} title="${en ? "Move down" : "Понизить приоритет"}">↓</button>`
            : "";
        return `
      <div class="entity-row-card ${p.enabled ? "" : "disabled"}" style="opacity:${p.enabled ? 1 : 0.55}">
        <div class="entity-row-main">
          ${p.icon_url ? `<img class="entity-thumb" src="${escapeHtml(p.icon_url)}" alt="" />` : `<div class="entity-thumb">${INSTANCE_ICONS.image || INSTANCE_ICONS.sparkles}</div>`}
          <div class="entity-meta">
            <div class="entity-title">${escapeHtml(p.name)}</div>
            <div class="entity-sub">${p.is_dir ? (en ? "Folder" : "Папка") : formatBytes(p.size_bytes)}</div>
          </div>
        </div>
        <div class="header-actions" style="gap:8px">
          ${prioControls}
          ${p.project_url ? `<button type="button" class="btn btn-glass btn-sm" onclick="window.openModWebsite('${escapeHtml(p.project_url)}')" title="${en ? "Open project website" : "Открыть страницу на сайте"}">↗ ${en ? "Site" : "Сайт"}</button>` : ""}
          <label class="switch" title="${en ? "Enable / Disable" : "Вкл / Выкл"}">
            <input type="checkbox" ${p.enabled ? "checked" : ""} onchange="window.toggleDetailPack('${escapeHtml(p.filename)}')" />
            <span class="slider"></span>
          </label>
          <button class="btn btn-danger btn-sm" onclick="window.deleteDetailPack('${escapeHtml(p.filename)}')">✕</button>
        </div>
      </div>`;
      })
      .join("");
  } catch (e) {
    box.innerHTML = `<div class="muted">${escapeHtml(e)}</div>`;
  }
}

window.movePackPriority = async (filename, direction) => {
  await api().move_resourcepack_priority(state.detailInstanceId, filename, direction);
  await refreshDetailPacks();
};

window.toggleDetailPack = async (filename) => {
  await api().toggle_pack(state.detailInstanceId, state.packKind, filename);
  await refreshDetailPacks();
};

window.deleteDetailPack = async (filename) => {
  await api().delete_pack(state.detailInstanceId, state.packKind, filename);
  showToast(_isEn() ? "Deleted" : "Удалено", "info");
  await refreshDetailPacks();
};

async function refreshDetailScreenshots() {
  if (!state.detailInstanceId) return;
  const grid = document.getElementById("detail-screenshots-grid");
  const en = _isEn();
  try {
    const items = await api().list_screenshots(state.detailInstanceId);
    state._detailScreenshots = items;
    if (!items.length) {
      grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1"><h3>${en ? "No screenshots yet" : "Скриншотов пока нет"}</h3><p>${en ? "Press F2 in game to capture a screenshot — it will show up here automatically." : "Нажмите F2 в игре, чтобы сделать скриншот — он сразу появится здесь."}</p></div>`;
      return;
    }
    grid.innerHTML = items
      .map(
        (s, idx) => `
      <div class="screenshot-card" onclick="window.openScreenshotLightbox(${idx})">
        <img src="${escapeHtml(s.url)}" alt="${escapeHtml(s.filename)}" loading="lazy" />
        <div class="screenshot-cap">${escapeHtml(s.filename)}</div>
      </div>`
      )
      .join("");
  } catch (e) {
    grid.innerHTML = `<div class="muted">${escapeHtml(e)}</div>`;
  }
}

window.openScreenshotLightbox = (idx) => {
  const s = (state._detailScreenshots || [])[idx];
  if (!s) return;
  state.activeScreenshot = s;
  window.libraryShot?.(state.detailInstanceId,s);
  document.getElementById("ss-view-title").textContent = s.filename;
  document.getElementById("ss-view-meta").textContent = `${formatBytes(s.size_bytes)} · ${new Date(s.created_at * 1000).toLocaleString()}`;
  document.getElementById("ss-view-img").src = s.url;
  openModal("modal-screenshot-view");
};

window.openModWebsite = (url) => {
  const target = String(url || "").trim();
  if (!target) return;
  api()?.open_external_url(target);
};

async function refreshDetailMods() {
  const instId = state.detailInstanceId;
  if (!instId) return;
  const list = await api().list_installed_mods(instId);
  state.detailMods = list || [];
  renderDetailMods();

  const needsEnrich = (state.detailMods || []).some(
    (m) => m.source === "local" || !m.icon_url || !m.project_url
  );
  if (needsEnrich && !state._enrichedInstances?.has(instId) && api()?.enrich_instance_mods) {
    if (!state._enrichedInstances) state._enrichedInstances = new Set();
    state._enrichedInstances.add(instId);
    api()
      .enrich_instance_mods(instId, false)
      .then((enriched) => {
        if (state.detailInstanceId === instId && Array.isArray(enriched)) {
          state.detailMods = enriched;
          renderDetailMods();
        }
      })
      .catch(() => {});
  }
}

function renderDetailMods() {
  const filter = document.getElementById("detail-mod-filter").value.toLowerCase();
  const container = document.getElementById("detail-mods-list");
  const en = _isEn();
  const updatesCount = state.detailMods.filter((m) => m.update_available).length;
  const applyBtn = document.getElementById("btn-apply-updates");
  applyBtn.classList.toggle("hidden", updatesCount === 0);
  applyBtn.textContent = en ? `Update All (${updatesCount})` : `Обновить все (${updatesCount})`;

  const rawItems = state.detailMods.filter(
    (m) => m.project_name.toLowerCase().includes(filter) || m.filename.toLowerCase().includes(filter)
  );

  // Merge duplicate entries of the same mod across Modrinth / CurseForge into one card
  const items = [];
  const groupMap = new Map();
  for (const m of rawItems) {
    const key = _normCatalogKey(m.project_name) || m.slug || m.base_filename;
    if (key && groupMap.has(key)) {
      const grp = groupMap.get(key);
      grp.files.push(m);
      if (m.source && !grp.sources.includes(m.source)) grp.sources.push(m.source);
      if (!grp.primary.icon_url && m.icon_url) grp.primary.icon_url = m.icon_url;
      if (!grp.primary.project_url && m.project_url) grp.primary.project_url = m.project_url;
      if (m.enabled) grp.anyEnabled = true;
    } else {
      const grp = { primary: { ...m }, files: [m], sources: m.source ? [m.source] : ["local"], anyEnabled: !!m.enabled };
      if (key) groupMap.set(key, grp);
      items.push(grp);
    }
  }

  if (!items.length) {
    container.innerHTML = `<div class="empty-state"><h3>${en ? "No mods yet" : "Модов пока нет"}</h3><p>${en ? "Click «+ Browse Mods» to install mods from Modrinth or CurseForge." : "Нажмите «+ Скачать моды», чтобы установить с Modrinth или CurseForge."}</p></div>`;
    return;
  }

  container.innerHTML = items
    .map((grp) => {
      const m = grp.primary;
      const upd = m.update_available;
      const canOpenDetail = !!m.project_id && (m.source === "modrinth" || m.source === "curseforge");
      const allFiles = grp.files.map((f) => f.filename);
      const srcBadges = grp.sources.map((s) => `<span class="source-pill ${escapeHtml(s)}">${escapeHtml(s)}</span>`).join("");
      return `
      <div class="installed-mod-card ${grp.anyEnabled ? "" : "disabled"}" data-filename="${escapeHtml(m.filename)}" data-files="${escapeHtml(JSON.stringify(allFiles))}" data-src="${escapeHtml(m.source)}" data-pid="${escapeHtml(m.project_id || "")}" data-url="${escapeHtml(m.project_url || "")}">
        <div class="installed-mod-row ${grp.anyEnabled ? "" : "disabled"}">
          <div class="im-left">
            <img class="im-icon" src="${escapeHtml(m.icon_url || "assets/novaprism.svg")}" alt="" onerror="this.src='assets/novaprism.svg'"/>
            <div style="min-width:0">
              <div class="im-name ${canOpenDetail ? "is-clickable" : ""}" ${canOpenDetail ? `title="${en ? "Open mod page in launcher" : "Открыть страницу мода в лаунчере"}"` : ""}>${escapeHtml(m.project_name)}</div>
              <div class="im-sub">
                ${srcBadges}
                <span>${escapeHtml(m.version_number || m.filename)}</span>
                ${allFiles.length > 1 ? `<span class="update-badge">${allFiles.length} ${en ? "files" : "файла"}</span>` : ""}
                ${upd ? `<span class="update-badge">→ ${escapeHtml(upd.version_number)}</span>` : ""}
              </div>
            </div>
          </div>
          <div class="header-actions">
            <button type="button" class="btn btn-glass btn-sm mod-cfg-btn" title="${en ? "Configure mod settings" : "Настроить параметры мода"}">${en ? "⚙ Configure" : "⚙ Настроить"}</button>
            ${m.project_url ? `<button type="button" class="btn btn-glass btn-sm mod-site-btn" title="${en ? "Open mod website" : "Открыть страницу мода на сайте"}">↗ ${en ? "Site" : "Сайт"}</button>` : ""}
            <button type="button" class="btn btn-glass btn-sm mod-ver-btn" title="${en ? "Switch mod version" : "Сменить версию мода"}">${en ? "⇄ Version" : "⇄ Версия"}</button>
            <label class="switch" title="${en ? "Enable / Disable mod" : "Вкл / Выкл мод"}">
              <input type="checkbox" class="mod-toggle-chk" ${grp.anyEnabled ? "checked" : ""} />
              <span class="slider"></span>
            </label>
            <button type="button" class="btn btn-danger btn-sm mod-del-btn">✕</button>
          </div>
        </div>
        <div class="mod-ver-drawer hidden"></div>
      </div>`;
    })
    .join("");

  container.querySelectorAll(".installed-mod-card").forEach((card, cardIdx) => {
    const filename = card.dataset.filename || "";
    let allFiles = [filename];
    try { allFiles = JSON.parse(card.dataset.files || "[]"); } catch (_) {}
    if (!allFiles.length) allFiles = [filename];
    const cfgBtn = card.querySelector(".mod-cfg-btn");
    const siteBtn = card.querySelector(".mod-site-btn");
    const nameEl = card.querySelector(".im-name.is-clickable");
    const verBtn = card.querySelector(".mod-ver-btn");
    const chk = card.querySelector(".mod-toggle-chk");
    const delBtn = card.querySelector(".mod-del-btn");
    const drawer = card.querySelector(".mod-ver-drawer");

    if (cfgBtn) {
      const grp = items[cardIdx];
      cfgBtn.onclick = () => window.openModConfigEditor(grp?.primary || { filename });
    }
    if (siteBtn) siteBtn.onclick = () => window.openModWebsite(card.dataset.url || "");
    if (nameEl) {
      nameEl.onclick = () => {
        const src = card.dataset.src;
        const pid = card.dataset.pid;
        if (src && pid) window.openModDetail(src, pid, "mod", null, state.detailInstanceId);
      };
    }
    if (chk) chk.onchange = () => window.toggleInstalledModGroup(allFiles);
    if (delBtn) delBtn.onclick = () => window.deleteInstalledModGroup(allFiles);
    if (verBtn && drawer) {
      const loadVersions = async (includeAllMc = false) => {
        const enV = _isEn();
        drawer.classList.remove("hidden");
        verBtn.classList.add("is-open");
        drawer.innerHTML = `<span class="muted">${enV ? "Loading versions..." : "Загрузка версий..."}</span>`;
        try {
          const data = await api().get_installed_mod_versions(state.detailInstanceId, filename, includeAllMc);
          const vers = data.versions || [];
          if (!vers.length) {
            drawer.innerHTML = `
              <span class="muted" style="flex:1">${enV ? `No versions for ${escapeHtml(data.mc_version)} (${escapeHtml(data.loader)})` : `Нет версий для ${escapeHtml(data.mc_version)} (${escapeHtml(data.loader)})`}</span>
              <label class="preset-subtoggle mod-ver-allmc"><input type="checkbox" ${includeAllMc ? "checked" : ""} /><span>${enV ? "All MC" : "Все MC"}</span></label>`;
            const allChk = drawer.querySelector(".mod-ver-allmc input");
            if (allChk) allChk.onchange = (ev) => loadVersions(ev.target.checked);
            return;
          }
          const curId = String(data.current_version_id || "");
          drawer.innerHTML = `
            <select class="mod-ver-select">${vers
              .map((v) => {
                const isCur = curId && String(v.id) === curId;
                return `<option value="${escapeHtml(v.id)}" ${isCur ? "selected" : ""}>${escapeHtml(_formatModVersionLabel(v, isCur, enV))}</option>`;
              })
              .join("")}</select>
            <label class="preset-subtoggle mod-ver-allmc" title="${enV ? "Show versions for all Minecraft releases" : "Показать версии для всех версий Minecraft"}">
              <input type="checkbox" ${data.all_mc_fallback ? "checked" : ""} />
              <span>${enV ? "All MC" : "Все MC"}</span>
            </label>
            <button type="button" class="btn btn-primary btn-sm mod-ver-apply">${enV ? "Install" : "Установить"}</button>`;
          const allChk = drawer.querySelector(".mod-ver-allmc input");
          if (allChk) allChk.onchange = (ev) => loadVersions(ev.target.checked);
          const applyBtn = drawer.querySelector(".mod-ver-apply");
          const sel = drawer.querySelector(".mod-ver-select");
          if (applyBtn && sel) {
            applyBtn.onclick = async () => {
              const targetVerId = sel.value;
              if (!targetVerId) return;
              applyBtn.disabled = true;
              applyBtn.textContent = _isEn() ? "Installing..." : "Установка...";
              try {
                const res = await api().switch_installed_mod_version(
                  state.detailInstanceId,
                  filename,
                  data.source,
                  data.project_id,
                  targetVerId
                );
                if (res?.cancelled) {
                  showToast(_isEn() ? "Version switch cancelled" : "Смена версии прервана", "info");
                  return;
                }
                state.detailMods = res.mods || (await api().list_installed_mods(state.detailInstanceId));
                renderDetailMods();
                state.instances = await api().list_instances();
                renderInstances();
                showToast(
                  _isEn()
                    ? `Switched to version ${res.installed || ""}`
                    : `Установлена новая версия ${res.installed || ""}`,
                  "success"
                );
              } catch (err) {
                showToast(String(err), "error");
              } finally {
                if (document.body.contains(applyBtn)) {
                  applyBtn.disabled = false;
                  applyBtn.textContent = _isEn() ? "Install" : "Установить";
                }
              }
            };
          }
        } catch (err) {
          drawer.innerHTML = `<span class="muted">${escapeHtml(String(err))}</span>`;
        }
      };

      verBtn.onclick = () => {
        const opening = drawer.classList.contains("hidden");
        container.querySelectorAll(".mod-ver-drawer").forEach((d) => {
          if (d !== drawer) d.classList.add("hidden");
        });
        container.querySelectorAll(".mod-ver-btn").forEach((b) => {
          if (b !== verBtn) b.classList.remove("is-open");
        });
        if (!opening) {
          drawer.classList.add("hidden");
          verBtn.classList.remove("is-open");
          return;
        }
        loadVersions(false);
      };
    }
  });
}

window.toggleInstalledMod = async (filename) => {
  state.detailMods = await api().toggle_mod(state.detailInstanceId, filename);
  renderDetailMods();
  state.instances = await api().list_instances();
  renderInstances();
  refreshTargetInstalledCatalog().then(() => {
    if (state.lastModItems.length) renderModResults(state.lastModItems);
  });
};

window.toggleInstalledModGroup = async (files) => {
  for (const fn of (files || [])) {
    state.detailMods = await api().toggle_mod(state.detailInstanceId, fn);
  }
  renderDetailMods();
  state.instances = await api().list_instances();
  renderInstances();
  refreshTargetInstalledCatalog().then(() => {
    if (state.lastModItems.length) renderModResults(state.lastModItems);
  });
};

window.deleteInstalledMod = async (filename) => {
  state.detailMods = await api().delete_mod(state.detailInstanceId, filename);
  renderDetailMods();
  state.instances = await api().list_instances();
  renderInstances();
  refreshTargetInstalledCatalog().then(() => {
    if (state.lastModItems.length) renderModResults(state.lastModItems);
  });
  showToast(_isEn() ? "Mod removed" : "Мод удалён", "info");
};

window.deleteInstalledModGroup = async (files) => {
  for (const fn of (files || [])) {
    state.detailMods = await api().delete_mod(state.detailInstanceId, fn);
  }
  renderDetailMods();
  state.instances = await api().list_instances();
  renderInstances();
  refreshTargetInstalledCatalog().then(() => {
    if (state.lastModItems.length) renderModResults(state.lastModItems);
  });
  showToast(_isEn() ? "Mod removed" : "Мод удалён", "info");
};

// ---- Mods Browser (Modrinth + CurseForge) ----

let _modSearchTimer = null;
function scheduleModSearch(resetPage = true) {
  clearTimeout(_modSearchTimer);
  _modSearchTimer = setTimeout(() => searchMods(resetPage), 200);
}

function _normCatalogKey(str) {
  return String(str || "")
    .replace(/\s*[\(\[].*?[\)\]]\s*/g, " ")
    .replace(/(?:\bfor\s+)?(?:(?:fabric|neoforge|forge|quilt)(?:\s*[/,|&+\-]\s*(?:fabric|neoforge|forge|quilt))*)\b/gi, " ")
    .toLowerCase()
    .replace(/[^a-z0-9а-яё]/g, "");
}

function _normCatalogSlug(str) {
  return String(str || "")
    .toLowerCase()
    .replace(/-(?:fabric|neoforge|forge|quilt|mc\d[\d.]*)$/g, "")
    .replace(/[^a-z0-9]/g, "");
}

function _normCatalogStem(filename) {
  return String(filename || "")
    .replace(/\.(?:jar|zip|disabled)+$/gi, "")
    .replace(/[-_+](?:v?\d[\d.+a-z-]*|mc[\d.]+|fabric|forge|neoforge|quilt).*$/i, "")
    .toLowerCase()
    .replace(/[^a-z0-9а-яё]/g, "");
}

const _CATALOG_STOP_KEYS = new Set(["api", "mod", "core", "lib", "mc", "fabric", "forge", "neoforge", "quilt"]);

function _catalogIdentityKeys(entry) {
  const keys = new Set();
  const pushKey = (k) => {
    if (k && k.length >= 2 && !_CATALOG_STOP_KEYS.has(k)) keys.add(k);
  };
  const titleStr = String(entry?.title || entry?.project_name || "");
  pushKey(_normCatalogKey(titleStr));
  for (const match of titleStr.matchAll(/[\(\[]([A-Za-z0-9_-]{2,14})[\)\]]/g)) {
    pushKey(match[1].toLowerCase().replace(/[^a-z0-9]/g, ""));
  }
  const slugList = [];
  if (entry?.slug) slugList.push(entry.slug);
  if (entry?.sources) {
    for (const info of Object.values(entry.sources)) {
      if (info?.slug) slugList.push(info.slug);
    }
  }
  for (const sl of slugList) {
    pushKey(String(sl).toLowerCase().replace(/[^a-z0-9]/g, ""));
    pushKey(_normCatalogSlug(sl));
  }
  if (entry?.base_filename) {
    const st = _normCatalogStem(entry.base_filename);
    if (st.length >= 3) pushKey(st);
  }
  return keys;
}

const catalogPending = new Map();
let catalogSequence = 0;
async function refreshTargetInstalledCatalog(instanceIdOverride = null) {
  const seq = ++catalogSequence;
  const instId = instanceIdOverride || document.getElementById("mod-target-instance")?.value || state.instances[0]?.id || "";
  if (!instId || !api()?.get_installed_catalog) {
    state.targetInstalledCatalog = [];
    return state.targetInstalledCatalog;
  }
  try {
    if (!catalogPending.has(instId)) {
      const pending=api().get_installed_catalog(instId).finally(()=>catalogPending.delete(instId));
      catalogPending.set(instId,pending);
    }
    const result=await catalogPending.get(instId);
    if (seq===catalogSequence) state.targetInstalledCatalog=result||[];
  } catch (_) {
    if (seq===catalogSequence) state.targetInstalledCatalog = [];
  }
  return state.targetInstalledCatalog;
}

function getActiveTargetPreset() {
  const presetId = document.getElementById("mod-target-preset")?.value || "";
  return state.presets.find((p) => p.id === presetId) || null;
}

function findModInPreset(preset, m) {
  if (!preset || !m || (m.project_type && m.project_type !== "mod")) return null;
  const pMods = preset.mods || [];
  if (!pMods.length) return null;

  const candIds = new Set();
  if (m.id != null) candIds.add(`${String(m.source || "")}:${String(m.id)}`);
  if (m.sources) {
    for (const [src, info] of Object.entries(m.sources)) {
      if (info?.id != null) candIds.add(`${String(src)}:${String(info.id)}`);
    }
  }
  for (const pm of pMods) {
    if (pm.project_id && candIds.has(`${String(pm.source || "")}:${String(pm.project_id)}`)) {
      return pm;
    }
  }
  const candKeys = _catalogIdentityKeys(m);
  for (const pm of pMods) {
    const pmKeys = _catalogIdentityKeys(pm);
    for (const k of candKeys) {
      if (pmKeys.has(k)) return pm;
    }
  }
  return null;
}

function findInstalledCatalogMatch(m) {
  if (!m || m.project_type === "modpack") return null;
  const ptype = m.project_type || "mod";
  const items = state.targetInstalledCatalog || [];
  if (!items.length) return null;

  const candPairs = [];
  if (m.sources) {
    for (const [src, info] of Object.entries(m.sources)) {
      if (info && info.id != null) candPairs.push([String(src), String(info.id), String(info.slug || "")]);
    }
  }
  if (m.id != null) {
    candPairs.push([String(m.source || ""), String(m.id), String(m.slug || "")]);
  }

  for (const item of items) {
    if (item.project_type !== ptype) continue;
    for (const [src, pid] of candPairs) {
      if (item.project_id && String(item.project_id) === pid && (!src || !item.source || item.source === src)) {
        return item;
      }
    }
  }

  // Fallback matching by normalized identity keys across Modrinth, CurseForge, and local JARs
  const candKeys = _catalogIdentityKeys(m);
  const slugCandidates = candPairs.map((c) => c[2].toLowerCase()).filter(Boolean);
  for (const item of items) {
    if (item.project_type !== ptype) continue;
    const itemKeys = _catalogIdentityKeys(item);
    for (const k of candKeys) {
      if (itemKeys.has(k)) return item;
    }
    const stem = String(item.base_filename || "").replace(/\.(jar|zip)$/i, "").toLowerCase();
    for (const sl of slugCandidates) {
      if (!sl) continue;
      if (stem === sl || (sl.length >= 4 && (stem.startsWith(`${sl}-`) || stem.startsWith(`${sl}_`)))) {
        return item;
      }
    }
  }
  return null;
}

let modSearchSequence=0;
async function searchMods(resetPage = true) {
  const sequence=++modSearchSequence;
  if (resetPage) state.filters.modPage = 0;
  const grid = document.getElementById("mods-results-grid");
  const noticeEl = document.getElementById("mods-source-notice");
  noticeEl.classList.add("hidden");

  if (state.filters.onlyPresetMods) {
    const en = _isEn();
    const preset = getActiveTargetPreset();
    const q = document.getElementById("mod-search-input").value.trim().toLowerCase();
    await refreshTargetInstalledCatalog();
    if(sequence!==modSearchSequence)return;
    if (!preset) {
      renderModResults([]);
      grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1"><h3>${en ? "No preset selected" : "Пресет не выбран"}</h3><p>${en ? "Create or choose a preset to view mods added to it." : "Создайте или выберите пресет, чтобы посмотреть добавленные в него моды."}</p></div>`;
      document.getElementById("mods-page-label").textContent = `${en ? "Preset" : "Пресет"} · 0`;
      document.getElementById("btn-mods-prev").disabled = true;
      document.getElementById("btn-mods-next").disabled = true;
      return;
    }
    const mapped = (preset.mods || [])
      .map((pm) => {
        const src = pm.source || "modrinth";
        const url =
          pm.project_url ||
          (src === "modrinth"
            ? `https://modrinth.com/mod/${pm.slug || pm.project_id}`
            : src === "curseforge" && pm.project_id
            ? `https://www.curseforge.com/projects/${pm.project_id}`
            : "");
        return {
          id: pm.project_id,
          source: src,
          slug: pm.slug || "",
          title: pm.title || pm.slug || pm.project_id,
          description: "",
          author: pm.author || "",
          icon_url: pm.icon_url || "",
          url,
          downloads: 0,
          project_type: "mod",
          available_sources: src ? [src] : [],
          sources: src ? { [src]: { id: pm.project_id, slug: pm.slug || "", url, downloads: 0 } } : {},
        };
      })
      .filter((item) => {
        if (!q) return true;
        return (
          item.title.toLowerCase().includes(q) ||
          item.author.toLowerCase().includes(q) ||
          item.slug.toLowerCase().includes(q) ||
          String(item.id || "").toLowerCase().includes(q)
        );
      });
    renderModResults(mapped);
    if (!mapped.length && !(preset.mods || []).length) {
      grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1"><h3>${en ? `No mods in «${escapeHtml(preset.name)}» yet` : `В пресете «${escapeHtml(preset.name)}» пока нет модов`}</h3><p>${en ? "Click «+ Preset» on any mod card to add it here." : "Нажмите «+ Пресет» на карточке любого мода, чтобы добавить его сюда."}</p></div>`;
    }
    document.getElementById("mods-page-label").textContent = `${escapeHtml(preset.name)} · ${mapped.length}`;
    document.getElementById("btn-mods-prev").disabled = true;
    document.getElementById("btn-mods-next").disabled = true;
    return;
  }

  const en = _isEn();
  const srcLabel = state.filters.modSource === "curseforge" ? "CurseForge" : "Modrinth";
  grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1"><h3>${en ? "Searching mods..." : "Поиск модов..."}</h3><p>${en ? `Querying ${srcLabel}` : `Запрашиваем ${srcLabel}`}</p></div>`;

  try {
    const [res] = await Promise.all([
      api().search_mods(
        document.getElementById("mod-search-input").value.trim(),
        state.filters.modSource,
        document.getElementById("mod-type-select").value,
        document.getElementById("mod-mc-version").value,
        document.getElementById("mod-loader-select").value,
        document.getElementById("mod-category-select").value,
        document.getElementById("mod-sort-select").value,
        state.filters.modPage * state.filters.modLimit,
        state.filters.modLimit,
        document.getElementById("mod-env-select")?.value || ""
      ),
      refreshTargetInstalledCatalog(),
    ]);
    if(sequence!==modSearchSequence)return;
    if (res.errors?.length) {
      if ((res.items || []).length > 0) {
        noticeEl.textContent = res.errors.join(" · ");
        noticeEl.classList.remove("hidden");
      } else {
        res.errors.forEach((err) => showToast(err, "error"));
      }
    }
    renderModResults(res.items || []);
    document.getElementById("mods-page-label").textContent = `${en ? "Page" : "Страница"} ${state.filters.modPage + 1}`;
    document.getElementById("btn-mods-prev").disabled = state.filters.modPage === 0;
    document.getElementById("btn-mods-next").disabled = !res.has_more;
    if (!resetPage) {
      document.querySelector(".main-content")?.scrollTo({ top: 0, behavior: "smooth" });
    }
  } catch (e) {
    if(sequence!==modSearchSequence)return;
    grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1"><h3>${en ? "Search Error" : "Ошибка поиска"}</h3><p>${escapeHtml(e)}</p></div>`;
  }
}

function renderModResults(items) {
  state.lastModItems = items || [];
  const grid = document.getElementById("mods-results-grid");
  const en = _isEn();
  if (!items.length) {
    grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1"><h3>${en ? "Nothing found" : "Ничего не найдено"}</h3><p>${en ? "Try changing your search query or loosening version/loader filters." : "Попробуйте изменить запрос или ослабить фильтры версии/лоадера."}</p></div>`;
    return;
  }
  const activePreset = getActiveTargetPreset();
  grid.innerHTML = items
    .map((m, idx) => {
      const srcs = m.available_sources || [m.source];
      const badges = srcs
        .map((s) => `<span class="source-pill ${escapeHtml(s)}">${escapeHtml(s)}</span>`)
        .join("");
      const installed = findInstalledCatalogMatch(m);
      const installedTag = installed
        ? `<span class="installed-badge" title="${escapeHtml(installed.filename)}">✓ ${en ? "Installed" : "Установлено"}</span>`
        : "";
      const inPreset = m.project_type === "mod" ? findModInPreset(activePreset, m) : null;
      const presetTag = inPreset
        ? `<span class="preset-badge" title="${escapeHtml(activePreset?.name || "")}">★ ${en ? "In preset" : "В пресете"}</span>`
        : "";
      let envTag = "";
      if (m.client_side || m.server_side) {
        const hasC = m.client_side === "required" || m.client_side === "optional";
        const hasS = m.server_side === "required" || m.server_side === "optional";
        if (hasC && !hasS) envTag = `<span class="env-pill env-client">Client</span>`;
        else if (hasS && !hasC) envTag = `<span class="env-pill env-server">Server</span>`;
        else if (hasC && hasS) envTag = `<span class="env-pill">Client · Server</span>`;
      }
      const actionBtns = installed
        ? `<button class="btn btn-glass btn-sm" onclick="event.stopPropagation(); window.openModCard(${idx})" title="${en ? "Choose version" : "Выбрать версию"}">${en ? "Version" : "Версия"}</button>
           <button class="btn btn-danger-soft btn-sm" onclick="event.stopPropagation(); window.uninstallModCard(${idx})" title="${en ? "Remove from instance" : "Удалить из сборки"}">${en ? "Delete" : "Удалить"}</button>`
        : `<button class="btn btn-primary btn-sm" onclick="event.stopPropagation(); window.installModCard(${idx})">${en ? "Install" : "Установить"}</button>`;
      const metaFoot = Number(m.downloads) > 0
        ? `by ${escapeHtml(m.author || "Unknown")} · ${UI_ICONS.download} ${formatNum(m.downloads)}`
        : `by ${escapeHtml(m.author || "Unknown")}`;

      return `
    <div class="mod-card ${installed ? "is-installed" : ""}" style="--i:${Math.min(idx, 14)}" onclick="window.openModCard(${idx})">
      <img loading="lazy" decoding="async" class="mod-icon" src="${escapeHtml(m.icon_url || "assets/novaprism.svg")}" alt="" onerror="this.src='assets/novaprism.svg'" />
      <div class="mod-card-body">
        <div class="mod-card-top">
          <div class="mod-title">${escapeHtml(m.title)}</div>
          <div class="source-pills-row">${installedTag}${presetTag}${envTag}${badges}</div>
        </div>
        ${m.description ? `<div class="mod-desc">${escapeHtml(m.description)}</div>` : ""}
        <div class="mod-card-foot">
          <span>${metaFoot}</span>
          <div class="header-actions" style="gap:6px">
            <button class="btn btn-glass btn-sm" onclick="event.stopPropagation(); window.openModCardSite(${idx})" title="${en ? "Open project website" : "Открыть страницу на сайте"}">↗ ${en ? "Site" : "Сайт"}</button>
            ${m.project_type === "mod" ? `<button class="btn btn-glass btn-sm ${inPreset ? "btn-preset-active" : ""}" onclick="event.stopPropagation(); window.toggleModInActivePreset(${idx})" title="${inPreset ? (en ? "Remove from selected preset" : "Убрать из выбранного пресета") : (en ? "Add to selected preset" : "Добавить в выбранный пресет")}">${inPreset ? (en ? "✓ In preset" : "✓ В пресете") : (en ? "+ Preset" : "+ Пресет")}</button>` : ""}
            ${actionBtns}
          </div>
        </div>
      </div>
    </div>`;
    })
    .join("");
}

window.openModCardSite = (idx) => {
  const m = state.lastModItems[idx];
  if (!m) return;
  const prefSrc = state.filters?.modSource;
  const srcObj = (prefSrc && m.sources?.[prefSrc]) || (m.sources && Object.values(m.sources)[0]) || null;
  const url = srcObj?.url || m.url || "";
  if (url) window.openModWebsite(url);
};

window.uninstallModCard = async (idx) => {
  const m = state.lastModItems[idx];
  if (!m) return;
  const installed = findInstalledCatalogMatch(m);
  if (!installed) return;
  const instId = document.getElementById("mod-target-instance").value || state.instances[0]?.id;
  if (!instId) return;
  try {
    state.targetInstalledCatalog = await api().uninstall_catalog_item(instId, installed.project_type, installed.filename);
    renderModResults(state.lastModItems);
    state.instances = await api().list_instances();
    renderInstances();
    showToast(_isEn() ? `Removed ${m.title}` : `Удалено: ${m.title}`, "info");
  } catch (e) {
    showToast(String(e), "error");
  }
};

window.installModCard = (idx) => {
  const m = state.lastModItems[idx];
  if (!m) return;
  const srcs = m.available_sources || [m.source];
  if (srcs.length <= 1) {
    const src = srcs[0];
    const pid = (m.sources && m.sources[src]?.id) || m.id;
    window.quickInstallMod(src, pid, m.project_type);
    return;
  }

  document.getElementById("cs-title").textContent = m.title;
  document.getElementById("cs-sub").textContent = "Выберите площадку для скачивания:";
  const box = document.getElementById("cs-options");
  box.innerHTML = srcs
    .map((src) => {
      const info = m.sources[src];
      const label = src === "modrinth" ? "Modrinth" : "CurseForge";
      return `
      <button type="button" class="source-choice-btn" data-src="${escapeHtml(src)}">
        <div style="display:flex;align-items:center;gap:10px">
          <span class="source-pill ${escapeHtml(src)}">${label}</span>
          <span class="muted">${UI_ICONS.download} ${formatNum(info.downloads)} скачиваний</span>
        </div>
        <span class="btn btn-primary btn-sm">Скачать</span>
      </button>`;
    })
    .join("");
  box.querySelectorAll(".source-choice-btn").forEach((btn) => {
    btn.onclick = () => {
      const src = btn.dataset.src;
      const pid = m.sources[src].id;
      closeModal("modal-choose-source");
      window.quickInstallMod(src, pid, m.project_type);
    };
  });
  openModal("modal-choose-source");
};

window.openModCard = (idx) => {
  const m = state.lastModItems[idx];
  if (!m) return;
  window.openModDetail(m.source, m.id, m.project_type, m.sources || null);
};

window.toggleModInActivePreset = async (itemIdx) => {
  const m = state.lastModItems[itemIdx];
  const presetId = document.getElementById("mod-target-preset").value;
  const en = _isEn();
  if (!presetId) {
    showToast(en ? "Create a preset first in the «Mod Presets» tab" : "Сначала создайте пресет во вкладке «Пресеты сборок»", "error");
    return;
  }
  if (!m) return;
  try {
    const activePreset = state.presets.find((p) => p.id === presetId);
    const existing = findModInPreset(activePreset, m);
    let updated;
    if (existing) {
      updated = await api().remove_mod_from_preset(presetId, existing.source, existing.project_id);
      showToast(en ? `Removed «${m.title}» from preset «${updated.name}»` : `«${m.title}» убран из пресета «${updated.name}»`, "info");
    } else {
      updated = await api().add_mod_to_preset(presetId, {
        source: m.source,
        project_id: m.id,
        slug: m.slug || "",
        project_url: m.url || "",
        title: m.title,
        author: m.author || "",
        icon_url: m.icon_url || "",
      });
      showToast(en ? `Added «${m.title}» to preset «${updated.name}»` : `«${m.title}» добавлен в пресет «${updated.name}»`, "success");
    }
    state.presets = state.presets.map((p) => (p.id === updated.id ? updated : p));
    renderPresets();
    renderTargetPresetSelect();
    if (state.filters.onlyPresetMods) {
      await searchMods(false);
    } else {
      renderModResults(state.lastModItems);
    }
  } catch (e) {
    showToast(String(e), "error");
  }
};

window.addModToActivePreset = window.toggleModInActivePreset;

window.quickInstallMod = async (source, projectId, projectType) => {
  const en = _isEn();
  const instId = document.getElementById("mod-target-instance").value;
  if (!instId && projectType !== "modpack") {
    showToast(en ? "Create an instance first in the «Instances» tab" : "Сначала создайте сборку во вкладке «Сборки»", "error");
    return;
  }
  const targetId = instId || state.instances[0]?.id || "";
  try {
    const res = await api().install_mod(targetId, source, projectId, null, projectType);
    if (res?.cancelled) {
      showToast(en ? "Installation cancelled" : "Установка прервана", "info");
      return;
    }
    const depsNote = res.dependencies?.length
      ? (en ? ` (+ deps: ${res.dependencies.join(", ")})` : ` (+ зависимости: ${res.dependencies.join(", ")})`)
      : "";
    showToast(en ? `Installed: ${res.installed}${depsNote}` : `Установлено: ${res.installed}${depsNote}`, "success");
    state.instances = await api().list_instances();
    renderInstances();
    await refreshTargetInstalledCatalog();
    renderModResults(state.lastModItems);
    if (projectType === "world" && state.detailInstanceId === targetId) await refreshDetailWorlds();
  } catch (e) {
    showToast(String(e), "error");
  }
};

window.openModMediaPreview = async (idx) => {
  const items = state.currentModDetail?.mediaItems || [];
  if (!items.length) return;
  const safeIdx = Math.max(0, Math.min(items.length - 1, Number(idx) || 0));
  const item = items[safeIdx];
  const en = _isEn();

  document.getElementById("md-media-title").textContent = state.currentModDetail?.title || (en ? "Media Preview" : "Предпросмотр");
  const kindLbl =
    item.kind === "youtube" ? "YouTube" : item.kind === "video" ? (en ? "Video" : "Видео") : (en ? "Image" : "Изображение");
  document.getElementById("md-media-meta").textContent = `${kindLbl} · ${safeIdx + 1} / ${items.length}${item.title && item.title !== "YouTube Video" && item.title !== "Video" ? ` · ${item.title}` : ""}`;

  const extBtn = document.getElementById("btn-md-media-ext");
  if (extBtn) {
    const extUrl = item.url || state.currentModDetail?.url || "";
    extBtn.classList.toggle("hidden", !extUrl);
    extBtn.onclick = () => window.openModWebsite(extUrl);
  }

  const prevBtn = document.getElementById("btn-md-media-prev");
  const nextBtn = document.getElementById("btn-md-media-next");
  if (prevBtn) {
    prevBtn.disabled = safeIdx <= 0;
    prevBtn.onclick = () => window.openModMediaPreview(safeIdx - 1);
  }
  if (nextBtn) {
    nextBtn.disabled = safeIdx >= items.length - 1;
    nextBtn.onclick = () => window.openModMediaPreview(safeIdx + 1);
  }

  const stage = document.getElementById("md-media-stage");
  openModal("modal-mod-media");

  if (item.kind === "youtube" && item.video_id) {
    stage.innerHTML = `<div class="muted">${en ? "Loading player..." : "Загрузка плеера..."}</div>`;
    try {
      let embedUrl = item.embed_url || "";
      if (!embedUrl && typeof api()?.get_media_embed_url === "function") {
        embedUrl = await api().get_media_embed_url(item.video_id);
      }
      if (!embedUrl) {
        embedUrl = `https://www.youtube-nocookie.com/embed/${encodeURIComponent(item.video_id)}?autoplay=1&rel=0`;
      }
      if (!document.getElementById("modal-mod-media").classList.contains("hidden")) {
        stage.innerHTML = `<iframe src="${escapeHtml(embedUrl)}" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share; fullscreen" allowfullscreen></iframe>`;
      }
    } catch (e) {
      stage.innerHTML = `<div class="muted">${escapeHtml(String(e))}</div>`;
    }
  } else if (item.kind === "video") {
    stage.innerHTML = `<video src="${escapeHtml(item.url)}" ${item.thumb ? `poster="${escapeHtml(item.thumb)}"` : ""} controls autoplay playsinline preload="auto"></video>`;
  } else {
    stage.innerHTML = `<img src="${escapeHtml(item.url || item.thumb)}" alt="" />`;
  }
};

window.openModDetail = async (source, projectId, projectType, allSources = null, instanceIdOverride = null) => {
  const instId = instanceIdOverride || document.getElementById("mod-target-instance").value || state.instances[0]?.id || "";
  const inst = state.instances.find((i) => i.id === instId);
  try {
    window.novaOnProgress(_isEn() ? "Loading details..." : "Загрузка описания...", 35, 100);
    const [details] = await Promise.all([
      api().get_mod_details(
        source,
        projectId,
        inst ? inst.mc_version : document.getElementById("mod-mc-version").value,
        inst ? inst.loader : document.getElementById("mod-loader-select").value
      ),
      refreshTargetInstalledCatalog(instId),
    ]);
    const matchedInstalled = findInstalledCatalogMatch({
      id: projectId,
      source,
      slug: details.slug || "",
      title: details.title || "",
      project_type: projectType || details.project_type || "mod",
      sources: allSources || { [source]: { id: String(projectId), slug: details.slug || "" } },
    });
    state.currentModDetail = {
      ...details,
      project_type: projectType || details.project_type,
      allSources,
      installedItem: matchedInstalled,
      targetInstanceId: instId,
    };
    document.getElementById("md-icon").src = details.icon_url || "assets/novaprism.svg";
    document.getElementById("md-title").textContent = details.title;
    const openUrlBtn = document.getElementById("btn-md-open-url");
    if (openUrlBtn) {
      openUrlBtn.classList.toggle("hidden", !details.url);
      openUrlBtn.onclick = () => window.openModWebsite(details.url);
    }

    const en = _isEn();
    const instPill = document.getElementById("md-installed-pill");
    const uninstBtn = document.getElementById("btn-md-uninstall");
    const instBtn = document.getElementById("btn-md-install");
    const addPresetBtn = document.getElementById("btn-md-add-preset");
    if (addPresetBtn) addPresetBtn.classList.toggle("hidden", (projectType || details.project_type) !== "mod");
    if (matchedInstalled) {
      instPill.textContent = matchedInstalled.version_number
        ? `✓ ${en ? "Installed" : "Установлено"} (${matchedInstalled.version_number})`
        : `✓ ${en ? "Installed" : "Установлено"}`;
      instPill.classList.remove("hidden");
      uninstBtn?.classList.remove("hidden");
      if (instBtn) instBtn.textContent = en ? "Switch Version" : "Сменить версию";
    } else {
      instPill?.classList.add("hidden");
      uninstBtn?.classList.add("hidden");
      if (instBtn) instBtn.textContent = en ? "Install to Instance" : "Установить в сборку";
    }

    const badge = document.getElementById("md-source-badge");
    const switcher = document.getElementById("md-source-switcher");
    const srcKeys = allSources ? Object.keys(allSources) : [source];
    if (srcKeys.length > 1) {
      badge.classList.add("hidden");
      switcher.classList.remove("hidden");
      switcher.innerHTML = srcKeys
        .map((s) => `<button type="button" class="seg-btn ${s === source ? "active" : ""}" data-src="${escapeHtml(s)}">${s === "modrinth" ? "Modrinth" : "CurseForge"}</button>`)
        .join("");
      switcher.querySelectorAll(".seg-btn").forEach((b) => {
        b.onclick = () => {
          const nextSrc = b.dataset.src;
          if (nextSrc !== source) {
            switcher.querySelectorAll(".seg-btn").forEach((x) => x.classList.toggle("active", x === b));
            _syncSegmentedSlider(switcher, false);
            window.openModDetail(nextSrc, allSources[nextSrc].id, projectType, allSources);
          }
        };
      });
      requestAnimationFrame(() => _syncSegmentedSlider(switcher, true));
    } else {
      switcher.classList.add("hidden");
      badge.classList.remove("hidden");
      badge.textContent = source;
      badge.className = `source-pill ${source}`;
    }
    document.getElementById("md-desc").textContent = details.description;

    const rawMedia = Array.isArray(details.media) && details.media.length
      ? details.media
      : (details.gallery || []).map((u) => ({ kind: "image", url: u, thumb: u, title: "" }));
    state.currentModDetail.mediaItems = rawMedia;

    const gallery = document.getElementById("md-gallery");
    gallery.innerHTML = rawMedia
      .map((item, idx) => {
        if (item.kind === "youtube") {
          const th = item.thumb || `https://i.ytimg.com/vi/${encodeURIComponent(item.video_id || "")}/hqdefault.jpg`;
          return `
            <button type="button" class="md-media-card is-video" onclick="window.openModMediaPreview(${idx})" title="${escapeHtml(item.title || "YouTube Video")}">
              <img src="${escapeHtml(th)}" alt="" loading="lazy" />
              <span class="md-media-play-badge">▶</span>
              <span class="md-media-kind-pill">▶ YouTube</span>
            </button>`;
        }
        if (item.kind === "video") {
          return `
            <button type="button" class="md-media-card is-video" onclick="window.openModMediaPreview(${idx})" title="${escapeHtml(item.title || (en ? "Video" : "Видео"))}">
              <video src="${escapeHtml(item.url)}" ${item.thumb ? `poster="${escapeHtml(item.thumb)}"` : ""} muted loop playsinline preload="metadata" onmouseenter="this.play().catch(()=>{})" onmouseleave="this.pause()"></video>
              <span class="md-media-play-badge">▶</span>
              <span class="md-media-kind-pill">▶ ${en ? "Video" : "Видео"}</span>
            </button>`;
        }
        return `
          <button type="button" class="md-media-card is-image" onclick="window.openModMediaPreview(${idx})" title="${escapeHtml(item.title || (en ? "Screenshot" : "Скриншот"))}">
            <img src="${escapeHtml(item.thumb || item.url)}" alt="" loading="lazy" />
          </button>`;
      })
      .join("");
    gallery.classList.toggle("hidden", !rawMedia.length);

    const verSel = document.getElementById("md-version-select");
    if (details.versions?.length) {
      let selectedVerId = "";
      verSel.innerHTML = details.versions
        .map((v) => {
          const isCur = matchedInstalled && (
            (matchedInstalled.version_id && String(matchedInstalled.version_id) === String(v.id)) ||
            (matchedInstalled.base_filename && matchedInstalled.base_filename === v.filename)
          );
          if (isCur && !selectedVerId) selectedVerId = v.id;
          return `<option value="${escapeHtml(v.id)}">${escapeHtml(_formatModVersionLabel(v, isCur, en))}</option>`;
        })
        .join("");
      if (selectedVerId) verSel.value = selectedVerId;
    } else {
      verSel.innerHTML = `<option value="">${en ? "No compatible versions for selected MC/loader" : "Нет совместимых версий для выбранного MC/лоадера"}</option>`;
    }
    document.getElementById("md-meta-info").textContent = en
      ? `Downloads: ${formatNum(details.downloads)} · Categories: ${(details.categories || []).join(", ")}`
      : `Скачиваний: ${formatNum(details.downloads)} · Категории: ${(details.categories || []).join(", ")}`;
    openModal("modal-mod-detail");
  } catch (e) {
    showToast(String(e), "error");
  } finally {
    window.novaOnProgress("", 0, 0);
  }
};

function _formatModVersionLabel(v, isCur = false, en = false) {
  let raw = String(v?.version_number || v?.name || v?.filename || "").trim();
  raw = raw.replace(/\.(?:jar|zip|mrpack)$/i, "");

  // Extract loader tag if present
  let loader = "";
  const ldrMatch = raw.match(/(?:^|[-_+.\s])(neoforge|fabric|forge|quilt)(?=$|[-_+.\s])/i);
  if (ldrMatch) {
    const map = { neoforge: "NeoForge", fabric: "Fabric", forge: "Forge", quilt: "Quilt" };
    loader = map[ldrMatch[1].toLowerCase()] || ldrMatch[1];
  } else if (Array.isArray(v?.loaders) && v.loaders.length === 1) {
    const map = { neoforge: "NeoForge", fabric: "Fabric", forge: "Forge", quilt: "Quilt" };
    loader = map[String(v.loaders[0]).toLowerCase()] || String(v.loaders[0]);
  }

  // Strip loader word without touching dots inside version numbers
  let clean = raw.replace(/(?:^|[-_+\s])(?:neoforge|fabric|forge|quilt)(?=$|[-_+\s])/gi, " ");

  // Extract Minecraft version (1.7..1.29(.x)) when paired with another mod version token
  let mcVer = "";
  const gameVers = Array.isArray(v?.game_versions) ? v.game_versions : [];
  const mcMatch = clean.match(/(?:^|[^a-z0-9.])(?:mc)?(1\.(?:7|8|9|1\d|2\d)(?:\.\d{1,2})?)(?=$|[^a-z0-9.])/i);
  if (mcMatch) {
    const candMc = mcMatch[1];
    const withoutMc = clean.replace(mcMatch[0], " ").replace(/[-_+\s]+/g, " ").trim();
    if (withoutMc && /\d/.test(withoutMc)) {
      mcVer = candMc;
      clean = withoutMc;
    }
  }
  if (!mcVer && gameVers.length) {
    mcVer = String(gameVers[gameVers.length - 1]);
  }

  // Extract clean version number token
  clean = clean.replace(/^[-_+.\s]+|[-_+.\s]+$/g, "").trim();
  const verMatch = clean.match(/\bv?(\d+(?:\.\d+)+(?:[-+][a-z0-9.]+)?)\b/i);
  const modVer = verMatch ? verMatch[1] : clean || raw;

  const displayVer = /^\d/.test(modVer) ? `v${modVer}` : modVer;
  const parts = [displayVer];
  if (mcVer && mcVer !== modVer) parts.push(`MC ${mcVer}`);
  if (loader) parts.push(loader);
  if (v?.version_type && v.version_type !== "release") {
    parts.push(`[${String(v.version_type).toUpperCase()}]`);
  }
  if (isCur) parts.push(en ? "Installed" : "Установлено");
  return (isCur ? "✓ " : "") + parts.join(" · ");
}

// ---- Console ----

function _makeLogDiv(line, levelFilter) {
  const upper = line.toUpperCase();
  const isErr = upper.includes("ERROR") || upper.includes("EXCEPTION") || upper.includes("FATAL");
  const isWarn = upper.includes("WARN");
  if (levelFilter === "ERROR" && !isErr) return null;
  if (levelFilter === "WARN" && !isErr && !isWarn) return null;
  const div = document.createElement("div");
  div.className = `log-line ${isErr ? "error" : isWarn ? "warn" : line.startsWith("[NovaPrism]") ? "nova" : ""}`;
  div.textContent = line;
  return div;
}

function renderConsoleBatch(lines) {
  const box = document.getElementById("console-output");
  const levelFilter = document.getElementById("console-level-filter").value;
  const frag = document.createDocumentFragment();
  for (const line of lines) {
    const div = _makeLogDiv(line, levelFilter);
    if (div) frag.appendChild(div);
  }
  box.appendChild(frag);
  while (box.childElementCount > LOG_LIMIT) {
    box.removeChild(box.firstElementChild);
  }
  box.scrollTop = box.scrollHeight;
}

function rerenderConsole() {
  _logPending.length = 0;
  const box = document.getElementById("console-output");
  box.innerHTML = "";
  renderConsoleBatch(state.logs);
}

function renderCrashReport(report) {
  const box = document.getElementById("crash-diagnostic-box");
  if (!box) return;
  if (!report || (!report.found && !(report.issues || []).length)) {
    box.classList.add("hidden");
    box.innerHTML = "";
    return;
  }
  const issues = report.issues || [];
  box.classList.remove("hidden");
  box.innerHTML = `
    <div class="crash-diag-head">
      <div>
        <strong>Умный анализатор крашей${report.report_name ? ` · ${escapeHtml(report.report_name)}` : ""}</strong>
        <div class="muted" style="font-size:12px">${escapeHtml(report.summary || "")}</div>
      </div>
      <button type="button" class="btn btn-glass btn-sm" onclick="document.getElementById('crash-diagnostic-box').classList.add('hidden')">Скрыть</button>
    </div>
    ${issues
      .map(
        (iss) => `
      <div class="crash-issue-row">
        <div style="min-width:0">
          <div class="crash-issue-title ${iss.severity === "warn" ? "warn" : ""}">${escapeHtml(iss.title)}</div>
          <div class="crash-issue-detail">${escapeHtml(iss.detail)}</div>
        </div>
        ${
          iss.search_mod
            ? `<button type="button" class="btn btn-primary btn-sm" onclick="window.jumpToModSearch('${escapeHtml(iss.search_mod)}')">${_isEn() ? `Search «${escapeHtml(iss.search_mod)}»` : `Найти «${escapeHtml(iss.search_mod)}»`}</button>`
            : ""
        }
      </div>`
      )
      .join("")}`;
}

window.jumpToModSearch = (query) => {
  switchView("mods");
  document.getElementById("mod-type-select").value = "mod";
  document.getElementById("mod-search-input").value = query;
  searchMods(true);
};

// ---- Settings & Live UI Customization ----

const UI_THEME_PRESETS = {
  default: { accent: "emerald", custom_accent: "#10b981", custom_accent_2: "#38bdf8", base_theme: "obsidian", bg_mode: "orbs", glass_blur: true, glass_strength: 20, card_opacity: 62, border_radius: 16, font_preset: "sans", ui_scale: 100, compact_sidebar: false, animations_enabled: true },
  amoled: { accent: "cyan", custom_accent: "#06b6d4", custom_accent_2: "#6366f1", base_theme: "amoled", bg_mode: "solid", glass_blur: false, glass_strength: 0, card_opacity: 86, border_radius: 14, font_preset: "mono", ui_scale: 100, compact_sidebar: false, animations_enabled: true },
  neon: { accent: "violet", custom_accent: "#8b5cf6", custom_accent_2: "#ec4899", base_theme: "midnight", bg_mode: "orbs", glass_blur: true, glass_strength: 28, card_opacity: 48, border_radius: 22, font_preset: "rounded", ui_scale: 100, compact_sidebar: false, animations_enabled: true },
  minimal: { accent: "emerald", custom_accent: "#22c55e", custom_accent_2: "#14b8a6", base_theme: "graphite", bg_mode: "solid", glass_blur: false, glass_strength: 0, card_opacity: 90, border_radius: 6, font_preset: "sans", ui_scale: 95, compact_sidebar: true, animations_enabled: true },
  sakura: { accent: "rose", custom_accent: "#f43f5e", custom_accent_2: "#f59e0b", base_theme: "slate", bg_mode: "orbs", glass_blur: true, glass_strength: 24, card_opacity: 54, border_radius: 20, font_preset: "rounded", ui_scale: 100, compact_sidebar: false, animations_enabled: true },
};

function hexToRgba(hex, alpha) {
  const clean = (hex || "#10b981").replace("#", "");
  const full = clean.length === 3 ? clean.split("").map((c) => c + c).join("") : clean;
  const r = parseInt(full.slice(0, 2), 16) || 16;
  const g = parseInt(full.slice(2, 4), 16) || 185;
  const b = parseInt(full.slice(4, 6), 16) || 129;
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function rgbToHsl(r, g, b) {
  r /= 255; g /= 255; b /= 255;
  const max = Math.max(r, g, b), min = Math.min(r, g, b);
  let h = 0, s = 0;
  const l = (max + min) / 2;
  if (max !== min) {
    const d = max - min;
    s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
    switch (max) {
      case r: h = ((g - b) / d + (g < b ? 6 : 0)) * 60; break;
      case g: h = ((b - r) / d + 2) * 60; break;
      case b: h = ((r - g) / d + 4) * 60; break;
    }
  }
  return [h, s, l];
}

function hslToRgb(h, s, l) {
  h = ((h % 360) + 360) % 360;
  const c = (1 - Math.abs(2 * l - 1)) * s;
  const x = c * (1 - Math.abs(((h / 60) % 2) - 1));
  const m = l - c / 2;
  let r1 = 0, g1 = 0, b1 = 0;
  if (h < 60) [r1, g1, b1] = [c, x, 0];
  else if (h < 120) [r1, g1, b1] = [x, c, 0];
  else if (h < 180) [r1, g1, b1] = [0, c, x];
  else if (h < 240) [r1, g1, b1] = [0, x, c];
  else if (h < 300) [r1, g1, b1] = [x, 0, c];
  else [r1, g1, b1] = [c, 0, x];
  return [Math.round((r1 + m) * 255), Math.round((g1 + m) * 255), Math.round((b1 + m) * 255)];
}

function rgbToHex(r, g, b) {
  return "#" + [r, g, b].map((v) => Math.max(0, Math.min(255, v)).toString(16).padStart(2, "0")).join("");
}

function luminance(r, g, b) {
  const f = (v) => {
    const x = v / 255;
    return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
}

let _adaptiveCanvas = null;
let _adaptiveVideoTimer = null;
let _lastAdaptiveKey = "";
let _lastAppliedZoom = "";

function extractAdaptivePalette(mediaEl, s) {
  if (!mediaEl) return null;
  try {
    if (!_adaptiveCanvas) {
      _adaptiveCanvas = document.createElement("canvas");
      _adaptiveCanvas.width = 32;
      _adaptiveCanvas.height = 32;
    }
    const ctx = _adaptiveCanvas.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(mediaEl, 0, 0, 32, 32);
    const data = ctx.getImageData(0, 0, 32, 32).data;

    // 12 hue buckets (30 deg each)
    const buckets = Array.from({ length: 12 }, () => ({ weight: 0, hSum: 0, sSum: 0, lSum: 0 }));
    for (let i = 0; i < data.length; i += 4) {
      const [h, sat, lit] = rgbToHsl(data[i], data[i + 1], data[i + 2]);
      if (sat < 0.14 || lit < 0.1 || lit > 0.9) continue;
      const idx = Math.floor(h / 30) % 12;
      const w = (0.35 + sat) * (1.1 - Math.abs(lit - 0.52));
      buckets[idx].weight += w;
      buckets[idx].hSum += h * w;
      buckets[idx].sSum += sat * w;
      buckets[idx].lSum += lit * w;
    }

    const sorted = buckets
      .map((b, idx) => ({ idx, ...b }))
      .filter((b) => b.weight > 0)
      .sort((a, b) => b.weight - a.weight);

    let h1 = 165, s1 = 0.78, l1 = 0.58;
    let h2 = 205, s2 = 0.8, l2 = 0.6;

    if (sorted.length > 0) {
      const b1 = sorted[0];
      h1 = b1.hSum / b1.weight;
      s1 = Math.max(0.66, Math.min(0.88, b1.sSum / b1.weight));
      l1 = Math.max(0.52, Math.min(0.66, b1.lSum / b1.weight));

      const b2 = sorted.find((b) => {
        const diff = Math.abs(b.hSum / b.weight - h1);
        const ang = Math.min(diff, 360 - diff);
        return ang >= 42 && ang <= 165;
      });
      if (b2) {
        h2 = b2.hSum / b2.weight;
        s2 = Math.max(0.66, Math.min(0.88, b2.sSum / b2.weight));
        l2 = Math.max(0.54, Math.min(0.68, b2.lSum / b2.weight));
      } else {
        h2 = (h1 + 44) % 360;
        s2 = s1;
        l2 = Math.min(0.7, l1 + 0.06);
      }
    }

    const rgb1 = hslToRgb(h1, s1, l1);
    const rgb2 = hslToRgb(h2, s2, l2);
    const surfaceRgb = hslToRgb(h1, 0.28, 0.1);
    const avgLum = (luminance(...rgb1) + luminance(...rgb2)) / 2;

    const root = document.documentElement;
    const hex1 = rgbToHex(...rgb1);
    const hex2 = rgbToHex(...rgb2);
    const cardAlpha = Math.max(0.32, Math.min(0.95, Number(s.card_opacity ?? 62) / 100));
    const key = `${hex1}|${hex2}|${cardAlpha.toFixed(2)}`;
    if (_lastAdaptiveKey === key) return { accent: hex1, accent2: hex2 };
    _lastAdaptiveKey = key;

    root.style.setProperty("--accent", hex1);
    root.style.setProperty("--accent-2", hex2);
    root.style.setProperty("--accent-glow", `rgba(${rgb1[0]}, ${rgb1[1]}, ${rgb1[2]}, 0.34)`);
    root.style.setProperty("--on-accent", avgLum > 0.36 ? "#061014" : "#f8fafc");

    const elevAlpha = Math.min(0.96, cardAlpha + 0.12);
    root.style.setProperty("--bg-card", `rgba(${surfaceRgb[0]}, ${surfaceRgb[1]}, ${surfaceRgb[2]}, ${cardAlpha.toFixed(2)})`);
    root.style.setProperty("--bg-elevated", `rgba(${Math.max(6, surfaceRgb[0] - 4)}, ${Math.max(8, surfaceRgb[1] - 4)}, ${Math.max(12, surfaceRgb[2] - 4)}, ${elevAlpha.toFixed(2)})`);
    root.style.setProperty("--border-subtle", `rgba(${rgb1[0]}, ${rgb1[1]}, ${rgb1[2]}, 0.22)`);
    root.style.setProperty("--border-strong", `rgba(${rgb1[0]}, ${rgb1[1]}, ${rgb1[2]}, 0.45)`);
    return { accent: hex1, accent2: hex2 };
  } catch (_) {
    return null;
  }
}

function applyVisualTheme(s) {
  const root = document.documentElement;
  const accent = s.accent || "emerald";
  document.body.dataset.accent = accent;
  document.body.dataset.glass = s.glass_blur === false ? "off" : "on";
  document.body.dataset.base = s.base_theme || "obsidian";
  document.body.dataset.font = s.font_preset || "sans";
  document.body.dataset.bgMode = s.bg_mode || "orbs";
  document.body.dataset.compact = s.compact_sidebar ? "on" : "off";
  document.body.dataset.anim = s.animations_enabled === false ? "off" : "on";

  if (accent === "custom") {
    const c1 = s.custom_accent || "#10b981";
    const c2 = s.custom_accent_2 || "#38bdf8";
    root.style.setProperty("--accent", c1);
    root.style.setProperty("--accent-2", c2);
    root.style.setProperty("--accent-glow", hexToRgba(c1, 0.3));
    const r = parseInt(c1.slice(1, 3), 16) || 16;
    const g = parseInt(c1.slice(3, 5), 16) || 185;
    const b = parseInt(c1.slice(5, 7), 16) || 129;
    root.style.setProperty("--on-accent", luminance(r, g, b) > 0.36 ? "#061014" : "#f8fafc");
  } else {
    root.style.removeProperty("--accent");
    root.style.removeProperty("--accent-2");
    root.style.removeProperty("--accent-glow");
    root.style.removeProperty("--on-accent");
  }

  const blurPx = s.glass_blur === false ? 0 : Number(s.glass_strength ?? 20);
  root.style.setProperty("--blur", `blur(${blurPx}px)`);

  const cardAlpha = Math.max(0.25, Math.min(0.98, Number(s.card_opacity ?? 62) / 100));
  const elevAlpha = Math.min(0.98, cardAlpha + 0.1);
  root.style.setProperty("--bg-card", `rgba(23, 30, 46, ${cardAlpha.toFixed(2)})`);
  root.style.setProperty("--bg-elevated", `rgba(18, 24, 36, ${elevAlpha.toFixed(2)})`);
  root.style.removeProperty("--border-subtle");
  root.style.removeProperty("--border-strong");

  const rad = Number(s.border_radius ?? 16);
  root.style.setProperty("--radius-md", `${rad}px`);
  root.style.setProperty("--radius-sm", `${Math.max(4, Math.round(rad * 0.62))}px`);
  root.style.setProperty("--radius-lg", `${Math.min(30, rad + 6)}px`);

  _lastAdaptiveKey = "";
  root.style.setProperty("--bg-blur", `${Number(s.bg_blur ?? 0)}px`);
  document.body.dataset.bgBlur = Number(s.bg_blur ?? 0) > 0 ? "on" : "off";
  root.style.setProperty("--bg-dim", (Number(s.bg_dim ?? 55) / 100).toFixed(2));
  const nextZoom = `${Number(s.ui_scale ?? 100)}%`;
  if (_lastAppliedZoom !== nextZoom) {
    _lastAppliedZoom = nextZoom;
    root.style.zoom = nextZoom;
  }

  // Wallpaper layer + Adaptive Palette extraction
  clearInterval(_adaptiveVideoTimer);
  _adaptiveVideoTimer = null;
  const wpLayer = document.getElementById("app-wallpaper-layer");
  const mediaUrl = s.bg_media_url || "";
  const useAdaptive = s.adaptive_palette !== false && (s.bg_mode === "video" || s.bg_mode === "image") && Boolean(mediaUrl);

  if (wpLayer) {
    if (!state.deferHeavyMedia && (s.bg_mode === "video" || s.bg_mode === "image") && mediaUrl) {
      const currentSrc = wpLayer.dataset.src || "";
      if (currentSrc !== `${s.bg_mode}:${mediaUrl}`) {
        wpLayer.dataset.src = `${s.bg_mode}:${mediaUrl}`;
        wpLayer.innerHTML =
          s.bg_mode === "video"
            ? `<video src="${escapeHtml(mediaUrl)}" autoplay muted loop playsinline></video>`
            : `<img src="${escapeHtml(mediaUrl)}" alt="" />`;
      }
      const mediaEl = wpLayer.querySelector("img, video");
      if (mediaEl && useAdaptive) {
        if (mediaEl.tagName === "IMG") {
          if (mediaEl.complete && mediaEl.naturalWidth > 0) extractAdaptivePalette(mediaEl, s);
          mediaEl.onload = () => extractAdaptivePalette(mediaEl, state.settings);
        } else {
          if (mediaEl.readyState >= 2) extractAdaptivePalette(mediaEl, s);
          mediaEl.onloadeddata = () => extractAdaptivePalette(mediaEl, state.settings);
          _adaptiveVideoTimer = setInterval(() => {
            if (mediaEl.readyState >= 2 && !mediaEl.paused) extractAdaptivePalette(mediaEl, state.settings);
          }, 3500);
        }
      }
    } else {
      wpLayer.dataset.src = "";
      wpLayer.innerHTML = "";
    }
  }
}

function applySettingsToUI(s) {
  state.settings = s;
  applyVisualTheme(s);

  document.querySelectorAll("#settings-accent-swatches .swatch").forEach((sw) => {
    sw.classList.toggle("active", sw.dataset.accent === (s.accent || "emerald"));
  });
  document.getElementById("set-custom-accent-1").value = s.custom_accent || "#10b981";
  document.getElementById("set-custom-accent-2").value = s.custom_accent_2 || "#38bdf8";
  document.getElementById("set-base-theme").value = s.base_theme || "obsidian";
  document.getElementById("set-bg-mode").value = s.bg_mode || "orbs";
  document.getElementById("set-bg-blur").value = s.bg_blur ?? 0;
  document.getElementById("bg-blur-label").textContent = `${s.bg_blur ?? 0} px`;
  document.getElementById("set-bg-dim").value = s.bg_dim ?? 55;
  document.getElementById("bg-dim-label").textContent = `${s.bg_dim ?? 55}%`;
  document.getElementById("set-adaptive-palette").checked = s.adaptive_palette !== false;

  document.getElementById("set-glass-blur").checked = s.glass_blur !== false;
  document.getElementById("set-glass-strength").value = s.glass_strength ?? 20;
  document.getElementById("glass-strength-label").textContent = `${s.glass_strength ?? 20} px`;
  document.getElementById("set-card-opacity").value = s.card_opacity ?? 62;
  document.getElementById("card-opacity-label").textContent = `${s.card_opacity ?? 62}%`;
  document.getElementById("set-border-radius").value = s.border_radius ?? 16;
  document.getElementById("radius-label").textContent = `${s.border_radius ?? 16} px`;
  document.getElementById("set-font-preset").value = s.font_preset || "sans";
  document.getElementById("set-ui-scale").value = s.ui_scale ?? 100;
  document.getElementById("ui-scale-label").textContent = `${s.ui_scale ?? 100}%`;
  document.getElementById("set-compact-sidebar").checked = !!s.compact_sidebar;
  document.getElementById("set-animations").checked = s.animations_enabled !== false;

  state.systemLanguage = s.effective_language || state.systemLanguage || (navigator.language?.toLowerCase().startsWith("ru") ? "ru" : "en");
  const langSel = document.getElementById("set-language");
  if (langSel) langSel.value = s.language || "auto";
  const resolvedLang = (s.language === "ru" || s.language === "en") ? s.language : state.systemLanguage;
  window.applyI18n?.(resolvedLang);
  requestAnimationFrame(() => _syncAllSegmentedSliders(true));
  renderTopUpdateButton();

  document.getElementById("set-snapshots").checked = !!s.show_snapshots;
  const ramEl = document.getElementById("set-ram-mb");
  if (ramEl) ramEl.value = s.default_ram_mb || 4096;
  const ramLbl = document.getElementById("ram-value-label");
  if (ramLbl) ramLbl.textContent = `${s.default_ram_mb || 4096} MB`;
  const jmEl = document.getElementById("set-java-mode");
  if (jmEl) jmEl.value = s.java_mode || "auto";
  const cjEl = document.getElementById("set-custom-java");
  if (cjEl) cjEl.value = s.custom_java_path || "";
  document.getElementById("custom-java-row")?.classList.toggle("hidden", (s.java_mode || "auto") !== "custom");
  const jvmEl = document.getElementById("set-jvm-args");
  if (jvmEl) jvmEl.value = s.jvm_args || "";
  const curJvm = (s.jvm_args || "").trim();
  document.querySelectorAll("#jvm-preset-chips .chip-btn").forEach((ch) => {
    ch.classList.toggle("active", JVM_PRESETS[ch.dataset.jvmPreset] === curJvm);
  });
  document.getElementById("set-autoupdate-launch").checked = !!s.auto_update_mods_on_launch;
  document.getElementById("set-autobackup-update").checked = s.auto_backup_on_update !== false;
  const trCfg = document.getElementById("set-translate-mod-cfg");
  if (trCfg) trCfg.checked = s.translate_mod_configs !== false;
  document.getElementById("set-close-on-launch").checked = !!s.close_on_launch;
  document.getElementById("set-minimize-to-tray").checked = s.minimize_to_tray !== false;
  document.getElementById("set-discord-rpc").checked = s.discord_rpc !== false;
  document.getElementById("set-cf-key").value = s.curseforge_api_key || "";
  document.getElementById("set-win-w").value = s.window_width || 1280;
  document.getElementById("set-win-h").value = s.window_height || 720;
  const aboutEl = document.getElementById("about-app-title");
  if (aboutEl) aboutEl.textContent = `NovaPrism Launcher v${state.appVersion || "1.1.4"}`;
  renderNewInstancePresetUI(s.new_instance_preset || {});
}

async function refreshInstalledJavas() {
  const box = document.getElementById("java-runtimes-list");
  if (!box || !api()) return;
  const en = _isEn();
  try {
    const items = await api().list_installed_javas();
    if (!items.length) {
      box.innerHTML = `<div class="muted" style="font-size:12px">${en ? "Managed Java Runtimes will download automatically on first launch." : "Встроенные Java Runtime будут загружены автоматически при первом запуске сборки."}</div>`;
      return;
    }
    box.innerHTML = items
      .map(
        (j) => `
      <div class="java-runtime-row">
        <div style="min-width:0">
          <strong>${escapeHtml(j.name)}</strong>
          <div class="muted" style="font-size:11px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${j.size_mb} MB · ${escapeHtml(j.exe || (en ? "Checking..." : "Проверка..."))}</div>
        </div>
        <button type="button" class="btn btn-danger btn-sm" onclick="window.deleteJavaRuntime('${escapeHtml(j.name)}')">${en ? "Delete" : "Удалить"}</button>
      </div>`
      )
      .join("");
  } catch (_) {}
}

window.deleteJavaRuntime = async (name) => {
  await api().delete_java_runtime(name);
  showToast(_isEn() ? `Java Runtime «${name}» deleted` : `Java Runtime «${name}» удалена`, "info");
  await refreshInstalledJavas();
};

// ---- Initialization & Event Listeners ----

async function initApp() {
  // Native Windows titlebar controls, Aero Snap drag, dblclick maximize, right-click system menu, and edge resize
  let _isWindowMaximized = false;
  window.novaOnWindowState = (zoomed) => {
    _isWindowMaximized = !!zoomed;
    const maxBtn = document.getElementById("btn-maximize");
    if (!maxBtn) return;
    maxBtn.title = zoomed ? "Восстановить" : "Развернуть";
    maxBtn.innerHTML = zoomed
      ? `<svg viewBox="0 0 12 12"><rect x="3.4" y="1.8" width="6.8" height="6.8" rx="1" stroke="currentColor" stroke-width="1.2" fill="none"/><rect x="1.8" y="3.4" width="6.8" height="6.8" rx="1" stroke="currentColor" stroke-width="1.2" fill="#090c12"/></svg>`
      : `<svg viewBox="0 0 12 12"><rect x="2.2" y="2.2" width="7.6" height="7.6" rx="1.2" stroke="currentColor" stroke-width="1.3" fill="none"/></svg>`;
  };

  document.getElementById("btn-minimize").onclick = () => api().win_minimize();
  document.getElementById("btn-maximize").onclick = () => api().win_maximize();
  document.getElementById("btn-close").onclick = () => api().win_close();

  let _resizeSyncTimer = null;
  window.addEventListener("resize", () => {
    clearTimeout(_resizeSyncTimer);
    _resizeSyncTimer = setTimeout(() => {
      api().win_is_maximized().then(window.novaOnWindowState).catch(() => {});
    }, 60);
  });

  const titlebar = document.querySelector(".titlebar");
  if (titlebar) {
    titlebar.addEventListener("mousedown", (e) => {
      if (e.button !== 0) return;
      if (e.target.closest(".no-drag, button, input, select, a")) return;
      e.preventDefault();
      if (e.detail === 2) {
        api().win_maximize();
      } else {
        api().win_start_drag();
      }
    });
    titlebar.addEventListener("contextmenu", (e) => {
      if (e.target.closest(".no-drag, button, input, select")) return;
      e.preventDefault();
      api().win_system_menu();
    });
  }

  // Native 5px edge/corner resize handles
  const detectEdge = (e) => {
    if (_isWindowMaximized) return null;
    const m = 6;
    const w = window.innerWidth;
    const h = window.innerHeight;
    const x = e.clientX;
    const y = e.clientY;
    const left = x <= m;
    const right = x >= w - m;
    const top = y <= m;
    const bottom = y >= h - m;
    if (top && left) return { code: 4, cursor: "nwse-resize" };
    if (top && right) return { code: 5, cursor: "nesw-resize" };
    if (bottom && left) return { code: 7, cursor: "nesw-resize" };
    if (bottom && right) return { code: 8, cursor: "nwse-resize" };
    if (left) return { code: 1, cursor: "ew-resize" };
    if (right) return { code: 2, cursor: "ew-resize" };
    if (top) return { code: 3, cursor: "ns-resize" };
    if (bottom) return { code: 6, cursor: "ns-resize" };
    return null;
  };
  document.addEventListener("mousemove", (e) => {
    const edge = detectEdge(e);
    document.body.style.cursor = edge ? edge.cursor : "";
  });
  document.addEventListener("mousedown", (e) => {
    if (e.button !== 0) return;
    const edge = detectEdge(e);
    if (edge) {
      e.preventDefault();
      api().win_start_resize(edge.code);
    }
  });

  // Sidebar navigation
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.onclick = () => {
      switchView(btn.dataset.view);
      if (btn.dataset.view === "mods" && !document.getElementById("mods-results-grid").children.length) {
        searchMods(true);
      }
    };
  });
  document.getElementById("sidebar-account-card").onclick = () => switchView("accounts");

  // Close rich dropdown menus on outside click
  document.addEventListener("click", () => {
    document.querySelectorAll(".rich-select-menu").forEach((m) => m.classList.add("hidden"));
  });

  // Modal closes
  document.querySelectorAll("[data-close]").forEach((el) => {
    el.onclick = () => closeModal(el.dataset.close);
  });

  // Load initial state from Python while splash runs on 60fps SVG layer only
  const boot = await api().get_initial_state();
  state.appVersion = boot.app_version || "1.2.0";
  state.systemRamMb = boot.system_ram_mb || 16384;
  state.systemLanguage = boot.system_language || boot.effective_language || "ru";
  renderTopUpdateButton();
  bindUpdateUI();
  bindNewInstancePresetUI();
  bindModConfigUI();
  bindLoaderMigrationUI();
  bindInstanceToolsUI();
  if (boot.settings?.animations_enabled === false) {
    window.__skipStartupSplash?.();
  }
  applySettingsToUI(boot.settings);
  window.novaOnAccountsUpdated(boot.accounts);
  state.instances = boot.instances || [];
  state.runningInstances = boot.running_instances || [];
  window.novaCenterMode?.();
  state.launchingInstances = boot.launching_instances || [];
  state.mcVersions = boot.mc_versions || [];
  state.presets = boot.presets || [];
  window.libraryReady?.();

  // Populate MC version dropdowns
  const mcOpts = state.mcVersions.map((v) => `<option value="${escapeHtml(v.id)}">${escapeHtml(v.id)}</option>`).join("");
  document.getElementById("new-inst-mc").innerHTML = mcOpts;
  document.getElementById("mod-mc-version").innerHTML = `<option value="">${_isEn() ? "Any" : "Любая"}</option>` + mcOpts;
  document.getElementById("pe-pref-mc").innerHTML = `<option value="">${_isEn() ? "Auto-Resolve" : "Автоподбор"}</option>` + mcOpts;

  renderPresets();
  renderTargetPresetSelect();

  // Populate categories
  const catSel = document.getElementById("mod-category-select");
  catSel.innerHTML = (boot.categories || []).map((c) => `<option value="${escapeHtml(c.id)}">${escapeHtml(c.label)}</option>`).join("");

  renderInstances();
  renderTargetInstanceSelect();
  updateRunningBadge();

  // Signal the Canvas splash engine that DOM layout is ready (while shell is pre-laid-out behind it!)
  requestAnimationFrame(() => {
    window.__notifyBootDomReady?.();
  });

  if (window.__splashDonePromise) {
    window.__splashDonePromise.then(() => {
      state.deferHeavyMedia = false;
      setTimeout(() => {
        applyVisualTheme(state.settings);
      }, 60);
      setTimeout(() => {
        renderInstances();
        renderAccounts();
      }, 220);
      setTimeout(() => {
        checkAppUpdates(true);
      }, 950);
    });
  } else {
    setTimeout(() => checkAppUpdates(true), 950);
  }

  // Instance search & filters
  document.getElementById("instance-search").oninput = (e) => {
    state.filters.instanceSearch = e.target.value;
    renderInstances();
  };
  document.querySelectorAll("#instance-loader-filter .chip").forEach((c) => {
    c.onclick = () => {
      document.querySelectorAll("#instance-loader-filter .chip").forEach((x) => x.classList.remove("active"));
      c.classList.add("active");
      state.filters.instanceLoader = c.dataset.loader;
      renderInstances();
    };
  });

  // Create Instance modal (pre-fill from New Instance Preset)
  document.getElementById("btn-new-instance").onclick = async () => {
    const p = state.settings?.new_instance_preset || {};
    const usePreset = p.enabled !== false;
    state.newInstCover = usePreset && p.cover ? p.cover : "emerald";
    state.newInstIcon = usePreset && p.icon ? p.icon : "prism";

    const loaderSel = document.getElementById("new-inst-loader");
    if (usePreset && p.loader && [...loaderSel.options].some((o) => o.value === p.loader)) {
      loaderSel.value = p.loader;
    }
    document.querySelectorAll("#new-inst-covers .swatch").forEach((sw) => {
      sw.classList.toggle("active", sw.dataset.cover === state.newInstCover);
    });
    renderIconPicker("new-inst-icons", state.newInstIcon, (k) => {
      state.newInstIcon = k;
    });

    const banner = document.getElementById("new-inst-preset-banner");
    const summaryEl = document.getElementById("new-inst-preset-summary");
    if (banner && summaryEl) {
      banner.classList.toggle("hidden", !usePreset);
      if (usePreset) {
        const go = p.game_options || {};
        const rd = go.enabled !== false ? (go.render_distance || 12) : null;
        const fps = go.enabled !== false ? (Number(go.max_fps || 120) >= 260 ? "∞ FPS" : `${go.max_fps || 120} FPS`) : "";
        const goNote = rd ? (_isEn() ? ` · ${rd} chunks · ${fps} · FOV ${go.fov || 80}°` : ` · ${rd} чанков · ${fps} · FOV ${go.fov || 80}°`) : "";
        summaryEl.textContent = `${p.ram_mb || 4096} MB · ${p.window_width || 1280}×${p.window_height || 720}${goNote}`;
      }
    }

    openModal("modal-create-instance");
    await refreshNewLoaderVersions();
  };
  document.getElementById("btn-new-inst-edit-preset").onclick = () => {
    closeModal("modal-create-instance");
    switchView("settings");
  };
  document.getElementById("new-inst-mc").onchange = refreshNewLoaderVersions;
  document.getElementById("new-inst-loader").onchange = refreshNewLoaderVersions;
  document.querySelectorAll("#new-inst-covers .swatch").forEach((s) => {
    s.onclick = () => {
      document.querySelectorAll("#new-inst-covers .swatch").forEach((x) => x.classList.remove("active"));
      s.classList.add("active");
      state.newInstCover = s.dataset.cover;
    };
  });
  document.getElementById("btn-confirm-create-inst").onclick = async () => {
    try {
      const name = document.getElementById("new-inst-name").value.trim() || `Minecraft ${document.getElementById("new-inst-mc").value}`;
      const mc = document.getElementById("new-inst-mc").value;
      const loader = document.getElementById("new-inst-loader").value;
      const loaderVer = document.getElementById("new-inst-loader-ver").value;
      await api().create_instance(name, mc, loader, loaderVer, state.newInstCover, state.newInstIcon);
      state.instances = await api().list_instances();
      renderInstances();
      renderTargetInstanceSelect();
      closeModal("modal-create-instance");
      document.getElementById("new-inst-name").value = "";
      showToast(_isEn() ? `Instance «${name}» created` : `Сборка «${name}» создана`, "success");
    } catch (e) {
      showToast(String(e), "error");
    }
  };

  // .mrpack & Prism import
  document.getElementById("btn-import-mrpack").onclick = async () => {
    try {
      const res = await api().pick_and_import_mrpack();
      if (res) {
        state.instances = await api().list_instances();
        renderInstances();
        renderTargetInstanceSelect();
        showToast(_isEn() ? `Modpack «${res.name}» imported` : `Модпак «${res.name}» импортирован`, "success");
      }
    } catch (e) {
      showToast(String(e), "error");
    }
  };

  document.getElementById("btn-import-prism").onclick = async () => {
    const en = _isEn();
    const found = await api().detect_prism_instances();
    const listEl = document.getElementById("prism-import-list");
    if (!found.length) {
      listEl.innerHTML = `<div class="empty-state"><h3>${en ? "No Prism Launcher instances found" : "Сборки Prism Launcher не найдены"}</h3><p>${en ? "Folder %APPDATA%\\PrismLauncher\\instances is empty or does not exist." : "Папка %APPDATA%\\PrismLauncher\\instances пуста или не существует."}</p></div>`;
    } else {
      listEl.innerHTML = found
        .map(
          (p) => `
        <div class="prism-row">
          <div>
            <strong>${escapeHtml(p.name)}</strong>
            <div class="muted">MC ${escapeHtml(p.mc_version)} · ${escapeHtml(p.loader)} · ${p.mods_count} ${en ? "mods" : "модов"}</div>
          </div>
          <button class="btn btn-primary btn-sm" onclick="window.doPrismImport('${escapeHtml(p.prism_folder)}')">${en ? "Import" : "Импортировать"}</button>
        </div>`
        )
        .join("");
    }
    openModal("modal-prism-import");
  };

  // Millida pack link / code & local profile importer
  const _runMillidaLookup = async () => {
    const en = _isEn();
    const rawCode = document.getElementById("millida-code-input")?.value.trim() || "";
    const tok = document.getElementById("millida-token-input")?.value.trim() || "";
    if (!rawCode) {
      showToast(en ? "Enter a millida.net/p/CODE link or pack code" : "Введите ссылку millida.net/p/КОД или код сборки", "error");
      return;
    }
    const btn = document.getElementById("btn-millida-lookup");
    const card = document.getElementById("millida-preview-card");
    if (btn) btn.disabled = true;
    card?.classList.add("hidden");
    try {
      const prev = await api().preview_millida_pack(rawCode, tok);
      state._millidaPreview = prev;
      document.getElementById("millida-prev-icon").src = prev.icon_url || "assets/novaprism.svg";
      document.getElementById("millida-prev-title").textContent = prev.name || `Millida ${prev.code}`;
      document.getElementById("millida-prev-sub").textContent = [
        prev.author ? `${en ? "Author" : "Автор"}: ${prev.author}` : "",
        prev.summary || "",
      ].filter(Boolean).join(" · ") || prev.url;
      document.getElementById("millida-prev-loader").textContent = (prev.loader || "vanilla").toUpperCase();

      const pillsEl = document.getElementById("millida-prev-pills");
      pillsEl.innerHTML = [
        `Minecraft ${escapeHtml(prev.mc_version)}`,
        `${prev.mods_count} ${en ? "mods" : "модов"}`,
        prev.other_files_count ? `${prev.other_files_count} ${en ? "packs/files" : "паков/файлов"}` : "",
        prev.overrides_count ? `${prev.overrides_count} ${en ? "configs" : "конфигов"}` : "",
        prev.total_bytes ? formatBytes(prev.total_bytes) : "",
      ]
        .filter(Boolean)
        .map((txt) => `<span class="mig-status-pill">${txt}</span>`)
        .join("");

      const warnEl = document.getElementById("millida-jars-warn");
      const customJars = prev.custom_jars || [];
      if (customJars.length) {
        const names = customJars.slice(0, 6).map((j) => j.name).join(", ");
        const tail = customJars.length > 6 ? ` (+${customJars.length - 6})` : "";
        warnEl.textContent = en
          ? `This pack also lists ${customJars.length} custom author JAR(s) (${names}${tail}). Millida only serves them to authorized friends — catalog mods & configs will still install normally.`
          : `В сборке также есть ${customJars.length} авторских JAR (${names}${tail}). Millida выдаёт их только с токеном автора/друга — остальные ${prev.mods_count} модов и конфиги установятся без проблем.`;
        warnEl.classList.remove("hidden");
      } else {
        warnEl.classList.add("hidden");
      }

      document.getElementById("millida-custom-name").value = prev.name || "";
      card?.classList.remove("hidden");
    } catch (e) {
      showToast(String(e), "error");
    } finally {
      if (btn) btn.disabled = false;
    }
  };

  document.getElementById("btn-import-millida").onclick = async () => {
    const en = _isEn();
    state._millidaPreview = null;
    document.getElementById("millida-preview-card")?.classList.add("hidden");
    openModal("modal-millida-import");
    try {
      const localList = await api().detect_millida_instances();
      const wrap = document.getElementById("millida-local-wrap");
      const listEl = document.getElementById("millida-local-list");
      if (localList && localList.length) {
        wrap.classList.remove("hidden");
        listEl.innerHTML = localList
          .map(
            (p) => `
          <div class="prism-row">
            <div>
              <strong>${escapeHtml(p.name)}</strong>
              <div class="muted">MC ${escapeHtml(p.mc_version)} · ${escapeHtml(p.loader)} · ${p.mods_count} ${en ? "mods" : "модов"}</div>
            </div>
            <button type="button" class="btn btn-glass btn-sm" onclick="window.doMillidaLocalImport('${escapeHtml(p.name)}')">${en ? "Import" : "Импортировать"}</button>
          </div>`
          )
          .join("");
      } else {
        wrap.classList.add("hidden");
      }
    } catch (_) {}
  };

  document.getElementById("btn-millida-lookup").onclick = _runMillidaLookup;
  document.getElementById("millida-code-input").onkeydown = (e) => {
    if (e.key === "Enter") _runMillidaLookup();
  };
  document.getElementById("millida-code-input").onpaste = () => {
    setTimeout(() => {
      const val = document.getElementById("millida-code-input")?.value || "";
      if (/millida\.net\/p\/[a-z0-9]{8}/i.test(val)) _runMillidaLookup();
    }, 30);
  };

  document.getElementById("btn-millida-install").onclick = async () => {
    const en = _isEn();
    const rawCode = state._millidaPreview?.code || document.getElementById("millida-code-input")?.value.trim() || "";
    if (!rawCode) return;
    const customName = document.getElementById("millida-custom-name")?.value.trim() || "";
    const tok = document.getElementById("millida-token-input")?.value.trim() || "";
    const btn = document.getElementById("btn-millida-install");
    if (btn) btn.disabled = true;
    try {
      const res = await api().install_millida_pack(rawCode, customName, tok);
      if (res?.cancelled) return;
      state.instances = await api().list_instances();
      renderInstances();
      renderTargetInstanceSelect();
      closeModal("modal-millida-import");
      const instName = res?.instance?.name || customName || rawCode;
      const skipJars = res?.skipped_jars || [];
      const skipNote = skipJars.length
        ? (en ? ` (skipped ${skipJars.length} private author JARs)` : ` (пропущено ${skipJars.length} приватных JAR автора)`)
        : "";
      showToast(
        en
          ? `Millida modpack «${instName}» installed (${res?.installed_files || 0} files)${skipNote}`
          : `Сборка Millida «${instName}» установлена (${res?.installed_files || 0} файлов)${skipNote}`,
        "success"
      );
    } catch (e) {
      showToast(String(e), "error");
    } finally {
      if (btn) btn.disabled = false;
    }
  };

  window.doMillidaLocalImport = async (profileName) => {
    const en = _isEn();
    try {
      closeModal("modal-millida-import");
      window.novaOnProgress(en ? `Importing ${profileName} from Millida Launcher...` : `Импорт ${profileName} из Millida Launcher...`, 40, 100);
      const inst = await api().import_millida_instance(profileName);
      state.instances = await api().list_instances();
      renderInstances();
      renderTargetInstanceSelect();
      showToast(en ? `Instance «${inst.name}» imported` : `Сборка «${inst.name}» импортирована`, "success");
    } catch (e) {
      showToast(String(e), "error");
    } finally {
      window.novaOnProgress("", 0, 0);
    }
  };

  // Accounts
  document.getElementById("btn-add-offline").onclick = () => openModal("modal-offline-account");
  document.querySelectorAll("#offline-card-themes .swatch").forEach((s) => {
    s.onclick = () => {
      document.querySelectorAll("#offline-card-themes .swatch").forEach((x) => x.classList.remove("active"));
      s.classList.add("active");
      state.offlineTheme = s.dataset.theme;
    };
  });
  document.getElementById("btn-confirm-offline").onclick = async () => {
    try {
      const name = document.getElementById("offline-username-input").value.trim();
      const res = await api().add_offline_account(name, state.offlineTheme);
      window.novaOnAccountsUpdated(res);
      document.getElementById("offline-username-input").value = "";
      closeModal("modal-offline-account");
      showToast(_isEn() ? `Offline account ${name} created` : `Offline-аккаунт ${name} создан`, "success");
    } catch (e) {
      showToast(String(e), "error");
    }
  };
  document.getElementById("btn-add-microsoft").onclick = async () => {
    try {
      await api().start_microsoft_login();
    } catch (e) {
      showToast(String(e), "error");
    }
  };

  // Mods Browser controls
  document.getElementById("mod-target-instance").onchange = () => {
    syncModFiltersWithTarget();
    scheduleModSearch(true);
  };
  document.getElementById("mod-target-preset").onchange = () => {
    if (state.filters.onlyPresetMods) {
      searchMods(true);
    } else if (state.lastModItems.length) {
      renderModResults(state.lastModItems);
    }
  };
  const showPresetChk = document.getElementById("mod-show-preset-chk");
  if (showPresetChk) {
    showPresetChk.onchange = () => {
      state.filters.onlyPresetMods = !!showPresetChk.checked;
      searchMods(true);
    };
  }
  document.querySelectorAll("#mod-source-seg .seg-btn").forEach((b) => {
    b.onclick = () => {
      document.querySelectorAll("#mod-source-seg .seg-btn").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
      _syncSegmentedSlider(document.getElementById("mod-source-seg"), false);
      state.filters.modSource = b.dataset.val;
      if (state.filters.onlyPresetMods && showPresetChk) {
        showPresetChk.checked = false;
        state.filters.onlyPresetMods = false;
      }
      scheduleModSearch(true);
    };
  });
  ["mod-type-select", "mod-mc-version", "mod-loader-select", "mod-category-select", "mod-env-select", "mod-sort-select"].forEach((id) => {
    document.getElementById(id).onchange = () => {
      if (id === "mod-type-select" && document.getElementById(id).value === "world" && state.filters.modSource === "modrinth") {
        state.filters.modSource = "curseforge";
        const cfBtn = document.querySelector('#mod-source-seg .seg-btn[data-val="curseforge"]');
        if (cfBtn) {
          document.querySelectorAll("#mod-source-seg .seg-btn").forEach((x) => x.classList.toggle("active", x === cfBtn));
          _syncSegmentedSlider(document.getElementById("mod-source-seg"), false);
        }
      }
      scheduleModSearch(true);
    };
  });
  document.getElementById("btn-mod-search").onclick = () => searchMods(true);
  document.getElementById("mod-search-input").onkeydown = (e) => {
    if (e.key === "Enter") searchMods(true);
  };
  document.getElementById("btn-mods-prev").onclick = () => {
    if (state.filters.modPage > 0) {
      state.filters.modPage--;
      searchMods(false);
    }
  };
  document.getElementById("btn-mods-next").onclick = () => {
    state.filters.modPage++;
    searchMods(false);
  };

  // Mod detail install + preset buttons
  document.getElementById("btn-md-add-preset").onclick = async () => {
    if (!state.currentModDetail) return;
    const en = _isEn();
    const presetId = document.getElementById("mod-target-preset").value;
    if (!presetId) {
      showToast(en ? "Create a preset first in the «Mod Presets» tab" : "Сначала создайте пресет во вкладке «Пресеты сборок»", "error");
      return;
    }
    const updated = await api().add_mod_to_preset(presetId, {
      source: state.currentModDetail.source,
      project_id: state.currentModDetail.id,
      slug: state.currentModDetail.slug || "",
      project_url: state.currentModDetail.url || "",
      title: state.currentModDetail.title,
      author: state.currentModDetail.author || "",
      icon_url: state.currentModDetail.icon_url || "",
    });
    state.presets = state.presets.map((p) => (p.id === updated.id ? updated : p));
    renderPresets();
    showToast(en ? `Added to preset «${updated.name}»` : `Добавлено в пресет «${updated.name}»`, "success");
  };
  document.getElementById("btn-md-uninstall").onclick = async () => {
    const installed = state.currentModDetail?.installedItem;
    if (!installed) return;
    const instId = state.currentModDetail?.targetInstanceId || document.getElementById("mod-target-instance").value || state.instances[0]?.id;
    if (!instId) return;
    try {
      state.targetInstalledCatalog = await api().uninstall_catalog_item(instId, installed.project_type, installed.filename);
      closeModal("modal-mod-detail");
      renderModResults(state.lastModItems);
      state.instances = await api().list_instances();
      renderInstances();
      if (state.detailInstanceId === instId) await refreshDetailMods();
      showToast(_isEn() ? `Removed ${state.currentModDetail.title}` : `Удалено: ${state.currentModDetail.title}`, "info");
    } catch (e) {
      showToast(String(e), "error");
    }
  };
  document.getElementById("btn-md-install").onclick = async () => {
    if (!state.currentModDetail) return;
    const en = _isEn();
    const verId = document.getElementById("md-version-select").value;
    if (!verId) {
      showToast(en ? "No downloadable file available for selected version" : "Нет доступного файла для выбранной версии", "error");
      return;
    }
    const instId = state.currentModDetail?.targetInstanceId || document.getElementById("mod-target-instance").value || state.instances[0]?.id;
    try {
      const res = await api().install_mod(instId, state.currentModDetail.source, state.currentModDetail.id, verId, state.currentModDetail.project_type);
      closeModal("modal-mod-detail");
      if (res?.cancelled) {
        showToast(en ? "Installation cancelled" : "Установка прервана", "info");
        return;
      }
      const depsNote = res.dependencies?.length
        ? (en ? ` (+ deps: ${res.dependencies.join(", ")})` : ` (+ зависимости: ${res.dependencies.join(", ")})`)
        : "";
      showToast(en ? `Installed: ${res.installed}${depsNote}` : `Установлено: ${res.installed}${depsNote}`, "success");
      state.instances = await api().list_instances();
      renderInstances();
      await refreshTargetInstalledCatalog(instId);
      renderModResults(state.lastModItems);
      if (state.detailInstanceId === instId) {
        await refreshDetailMods();
        if (state.currentModDetail.project_type === "world") await refreshDetailWorlds();
      }
    } catch (e) {
      showToast(String(e), "error");
    }
  };

  // Instance detail tabs & actions
  document.querySelectorAll("#modal-instance-detail .tab-btn").forEach((b) => {
    b.onclick = () => {
      document.querySelectorAll("#modal-instance-detail .tab-btn").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
      document.querySelectorAll("#modal-instance-detail .tab-pane").forEach((p) => {
        p.classList.toggle("active", p.id === `detail-tab-${b.dataset.tab}`);
      });
      if (b.dataset.tab === "mods") refreshDetailMods();
      else if (b.dataset.tab === "worlds") refreshDetailWorlds();
      else if (b.dataset.tab === "servers") refreshDetailServers();
      else if (b.dataset.tab === "packs") refreshDetailPacks();
      else if (b.dataset.tab === "screenshots") refreshDetailScreenshots();
    };
  });
  document.getElementById("btn-refresh-worlds").onclick = refreshDetailWorlds;
  document.getElementById("btn-refresh-servers").onclick = refreshDetailServers;
  document.querySelectorAll("#packs-kind-tabs .chip-btn").forEach((b) => {
    b.onclick = () => {
      document.querySelectorAll("#packs-kind-tabs .chip-btn").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
      state.packKind = b.dataset.packKind;
      refreshDetailPacks();
    };
  });
  document.getElementById("btn-open-packs-dir").onclick = () => {
    api().open_instance_folder(state.detailInstanceId, state.packKind === "resourcepack" ? "resourcepacks" : "shaderpacks");
  };
  document.getElementById("btn-detail-add-packs").onclick = () => {
    document.getElementById("mod-target-instance").value = state.detailInstanceId;
    syncModFiltersWithTarget();
    document.getElementById("mod-type-select").value = state.packKind;
    closeModal("modal-instance-detail");
    switchView("mods");
    searchMods(true);
  };
  document.getElementById("btn-open-screenshots-dir").onclick = () => {
    api().open_instance_folder(state.detailInstanceId, "screenshots");
  };
  document.getElementById("btn-ss-copy").onclick = async () => {
    if (!state.activeScreenshot) return;
    try {
      await api().copy_image_to_clipboard(state.activeScreenshot.path);
      showToast(_isEn() ? "Screenshot copied to clipboard" : "Скриншот скопирован в буфер обмена", "success");
    } catch (e) {
      showToast(String(e), "error");
    }
  };
  document.getElementById("btn-ss-set-banner").onclick = async () => {
    if (!state.activeScreenshot || !state.detailInstanceId) return;
    try {
      const updated = await api().set_screenshot_as_banner(state.detailInstanceId, state.activeScreenshot.path);
      renderDetailBannerPreview(updated);
      closeModal("modal-screenshot-view");
      showToast(_isEn() ? "Screenshot set as instance banner!" : "Скриншот установлен баннером сборки!", "success");
    } catch (e) {
      showToast(String(e), "error");
    }
  };
  document.getElementById("detail-mod-filter").oninput = renderDetailMods;
  document.getElementById("btn-detail-play").onclick = () => {
    closeModal("modal-instance-detail");
    window.playInstance(state.detailInstanceId);
  };
  document.getElementById("btn-detail-add-mods").onclick = () => {
    document.getElementById("mod-target-instance").value = state.detailInstanceId;
    syncModFiltersWithTarget();
    closeModal("modal-instance-detail");
    switchView("mods");
    searchMods(true);
  };
  document.getElementById("btn-check-updates").onclick = async () => {
    const en = _isEn();
    try {
      window.novaOnProgress(en ? "Checking mod updates..." : "Проверка обновлений модов...", 40, 100);
      const res = await api().check_mod_updates(state.detailInstanceId);
      state.detailMods = res.mods || [];
      renderDetailMods();
      showToast(
        res.updates_count
          ? (en ? `Updates found: ${res.updates_count}` : `Найдено обновлений: ${res.updates_count}`)
          : (en ? "All mods are up to date!" : "Все моды актуальны!"),
        "success"
      );
    } catch (e) {
      showToast(String(e), "error");
    } finally {
      window.novaOnProgress("", 0, 0);
    }
  };
  document.getElementById("btn-apply-updates").onclick = async () => {
    try {
      const res = await api().apply_mod_updates(state.detailInstanceId);
      state.detailMods = res.mods || [];
      renderDetailMods();
      refreshTargetInstalledCatalog().then(() => {
        if (state.lastModItems.length) renderModResults(state.lastModItems);
      });
      showToast(_isEn() ? `Mods updated: ${res.updated_count}` : `Обновлено модов: ${res.updated_count}`, "success");
    } catch (e) {
      showToast(String(e), "error");
    }
  };

  document.getElementById("detail-edit-ram").oninput = (e) => {
    const val = Number(e.target.value);
    document.getElementById("detail-ram-val").textContent = `${val} MB`;
    const curInst = state.instances.find((i) => i.id === state.detailInstanceId);
    renderDetailRamHint(val, curInst?.mods_count || (state.detailMods || []).length);
  };
  document.getElementById("btn-open-mc-dir").onclick = () => api().open_instance_folder(state.detailInstanceId, "");
  document.getElementById("btn-open-mods-dir").onclick = () => api().open_instance_folder(state.detailInstanceId, "mods");
  document.getElementById("btn-export-mrpack").onclick = async () => {
    try {
      const dest = await api().pick_and_export_mrpack(state.detailInstanceId);
      if (dest) showToast(_isEn() ? `Modpack exported: ${dest}` : `Модпак экспортирован: ${dest}`, "success");
    } catch (e) {
      showToast(String(e), "error");
    }
  };
  document.getElementById("btn-save-as-preset").onclick = async () => {
    try {
      const preset = await api().save_instance_as_preset(state.detailInstanceId, "", "");
      state.presets = await api().list_presets();
      renderPresets();
      renderTargetPresetSelect();
      showToast(
        _isEn()
          ? `Preset «${preset.name}» saved (${preset.mods.length} mods)`
          : `Пресет «${preset.name}» сохранён (${preset.mods.length} модов)`,
        "success"
      );
    } catch (e) {
      showToast(String(e), "error");
    }
  };
  document.getElementById("btn-clone-inst").onclick = async () => {
    await api().clone_instance(state.detailInstanceId);
    state.instances = await api().list_instances();
    renderInstances();
    renderTargetInstanceSelect();
    closeModal("modal-instance-detail");
    showToast(_isEn() ? "Instance cloned" : "Сборка клонирована", "success");
  };
  document.getElementById("btn-delete-inst").onclick = async () => {
    await api().delete_instance(state.detailInstanceId);
    state.instances = await api().list_instances();
    renderInstances();
    renderTargetInstanceSelect();
    closeModal("modal-instance-detail");
    showToast(_isEn() ? "Instance deleted" : "Сборка удалена", "info");
  };
  document.getElementById("btn-upload-inst-banner").onclick = () => window.quickPickBanner(state.detailInstanceId);
  document.getElementById("btn-clear-inst-banner").onclick = async () => {
    const updated = await api().clear_instance_banner(state.detailInstanceId);
    renderDetailBannerPreview(updated);
    state.instances = await api().list_instances();
    renderInstances();
    showToast(_isEn() ? "Banner reset to gradient cover" : "Баннер сброшен к цветному градиенту", "info");
  };
  document.getElementById("btn-upload-inst-icon").onclick = async () => {
    try {
      const updated = await api().pick_instance_icon(state.detailInstanceId);
      if (updated) {
        state.detailEditIcon = "custom";
        renderIconPicker("detail-edit-icons", "", async (iconKey) => {
          state.detailEditIcon = iconKey;
          await api().set_instance_preset_icon(state.detailInstanceId, iconKey);
          state.instances = await api().list_instances();
          renderInstances();
          renderTargetInstanceSelect();
        });
        state.instances = await api().list_instances();
        renderInstances();
        renderTargetInstanceSelect();
        showToast(_isEn() ? "Custom icon uploaded" : "Своя иконка загружена", "success");
      }
    } catch (e) {
      showToast(String(e), "error");
    }
  };
  document.getElementById("btn-save-inst-settings").onclick = async () => {
    const prevInst = state.instances.find((i) => i.id === state.detailInstanceId);
    const prevLoader = (prevInst?.loader || "vanilla").toLowerCase();
    const prevMc = prevInst?.mc_version || "";
    const nextMc = document.getElementById("detail-edit-mc")?.value || "";
    const nextLoader = (document.getElementById("detail-edit-loader")?.value || "vanilla").toLowerCase();
    const nextLoaderVer = nextLoader === "vanilla" ? "" : (document.getElementById("detail-edit-loader-ver")?.value || "");
    await api().update_instance(state.detailInstanceId, {
      name: document.getElementById("detail-edit-name").value.trim(),
      mc_version: nextMc,
      loader: nextLoader,
      loader_version: nextLoaderVer,
      ram_mb: Number(document.getElementById("detail-edit-ram").value),
      jvm_args: document.getElementById("detail-edit-jvm").value.trim(),
      window_width: Math.max(640, Number(document.getElementById("detail-edit-w").value) || 1280),
      window_height: Math.max(480, Number(document.getElementById("detail-edit-h").value) || 720),
      auto_update_mods: document.getElementById("detail-edit-autoupdate").checked,
      cover: state.detailEditCover,
    });
    state.instances = await api().list_instances();
    renderInstances();
    renderTargetInstanceSelect();
    const modsCount = prevInst?.mods_count || (state.detailMods || []).length;
    closeModal("modal-instance-detail");
    showToast(_isEn() ? "Instance settings saved" : "Параметры сборки сохранены", "success");

    if (prevLoader !== nextLoader && nextLoader !== "vanilla" && modsCount > 0) {
      _openLoaderMigrationPrompt(state.detailInstanceId, prevLoader, nextLoader, nextMc || prevMc);
    }
  };

  // Console controls
  document.getElementById("console-level-filter").onchange = rerenderConsole;
  document.getElementById("btn-analyze-crash").onclick = async () => {
    const rep = await api().analyze_crash(state.lastLaunchInstanceId || state.detailInstanceId || "");
    renderCrashReport(rep);
    if (!rep.found && !(rep.issues || []).length) {
      showToast(rep.summary || (_isEn() ? "No errors or crashes detected" : "Ошибок и крашей не обнаружено"), "info");
    }
  };
  document.getElementById("btn-clear-logs").onclick = () => {
    state.logs = [];
    rerenderConsole();
  };
  document.getElementById("btn-copy-logs").onclick = async () => {
    await navigator.clipboard.writeText(state.logs.join("\n"));
    showToast(_isEn() ? "Logs copied to clipboard" : "Логи скопированы в буфер обмена", "success");
  };
  document.getElementById("btn-stop-game").onclick = () => {
    if (state.runningInstances.length) window.stopGame(state.runningInstances[0]);
  };

  // Settings & Full UI Customization controls
  const collectSettingsPayload = () => {
    const activeSwatch = document.querySelector("#settings-accent-swatches .swatch.active");
    return {
      accent: activeSwatch ? activeSwatch.dataset.accent : (state.settings.accent || "custom"),
      custom_accent: document.getElementById("set-custom-accent-1").value,
      custom_accent_2: document.getElementById("set-custom-accent-2").value,
      base_theme: document.getElementById("set-base-theme").value,
      bg_mode: document.getElementById("set-bg-mode").value,
      bg_media_url: state.settings.bg_media_url || "",
      bg_blur: Number(document.getElementById("set-bg-blur").value),
      bg_dim: Number(document.getElementById("set-bg-dim").value),
      adaptive_palette: document.getElementById("set-adaptive-palette").checked,
      glass_blur: document.getElementById("set-glass-blur").checked,
      glass_strength: Number(document.getElementById("set-glass-strength").value),
      card_opacity: Number(document.getElementById("set-card-opacity").value),
      border_radius: Number(document.getElementById("set-border-radius").value),
      font_preset: document.getElementById("set-font-preset").value,
      ui_scale: Number(document.getElementById("set-ui-scale").value),
      compact_sidebar: document.getElementById("set-compact-sidebar").checked,
      animations_enabled: document.getElementById("set-animations").checked,
      language: document.getElementById("set-language")?.value || "auto",
      show_snapshots: document.getElementById("set-snapshots").checked,
      default_ram_mb: Number(document.getElementById("set-ram-mb")?.value ?? state.settings.default_ram_mb ?? 4096),
      java_mode: document.getElementById("set-java-mode")?.value || state.settings.java_mode || "auto",
      custom_java_path: document.getElementById("set-custom-java")?.value?.trim() ?? state.settings.custom_java_path ?? "",
      jvm_args: document.getElementById("set-jvm-args")?.value?.trim() ?? state.settings.jvm_args ?? "",
      auto_update_mods_on_launch: document.getElementById("set-autoupdate-launch").checked,
      auto_backup_on_update: document.getElementById("set-autobackup-update").checked,
      translate_mod_configs: document.getElementById("set-translate-mod-cfg")?.checked !== false,
      close_on_launch: document.getElementById("set-close-on-launch").checked,
      minimize_to_tray: document.getElementById("set-minimize-to-tray").checked,
      discord_rpc: document.getElementById("set-discord-rpc").checked,
      curseforge_api_key: document.getElementById("set-cf-key").value.trim(),
      window_width: Number(document.getElementById("set-win-w").value),
      window_height: Number(document.getElementById("set-win-h").value),
      new_instance_preset: collectNewInstancePreset(),
    };
  };

  const livePreview = () => {
    const draft = collectSettingsPayload();
    state.settings = { ...state.settings, ...draft };
    applyVisualTheme(state.settings);
  };

  document.querySelectorAll("#ui-theme-presets .chip").forEach((ch) => {
    ch.onclick = () => {
      const preset = UI_THEME_PRESETS[ch.dataset.preset];
      if (!preset) return;
      document.querySelectorAll("#ui-theme-presets .chip").forEach((x) => x.classList.remove("active"));
      ch.classList.add("active");
      applySettingsToUI({ ...state.settings, ...preset });
    };
  });

  document.querySelectorAll("#settings-accent-swatches .swatch").forEach((sw) => {
    sw.onclick = () => {
      document.querySelectorAll("#settings-accent-swatches .swatch").forEach((x) => x.classList.remove("active"));
      sw.classList.add("active");
      state.settings.accent = sw.dataset.accent;
      livePreview();
    };
  });

  ["set-custom-accent-1", "set-custom-accent-2"].forEach((id) => {
    document.getElementById(id).oninput = () => {
      document.querySelectorAll("#settings-accent-swatches .swatch").forEach((x) => x.classList.remove("active"));
      state.settings.accent = "custom";
      livePreview();
    };
  });

  document.getElementById("set-base-theme").onchange = livePreview;
  document.getElementById("set-bg-mode").onchange = livePreview;
  document.getElementById("set-adaptive-palette").onchange = livePreview;
  document.getElementById("set-font-preset").onchange = livePreview;
  document.getElementById("set-glass-blur").onchange = livePreview;
  document.getElementById("set-compact-sidebar").onchange = livePreview;
  document.getElementById("set-animations").onchange = livePreview;
  const langSelEl = document.getElementById("set-language");
  if (langSelEl) {
    langSelEl.onchange = async () => {
      const val = langSelEl.value || "auto";
      const eff = (val === "ru" || val === "en") ? val : (state.systemLanguage || "ru");
      if (!state.settings) state.settings = {};
      state.settings.language = val;
      window.applyI18n?.(eff);
      renderInstances();
      renderAccounts();
      renderPresets();
      renderTargetInstanceSelect();
      renderTargetPresetSelect();
      renderTopUpdateButton();
      if (state.lastModItems?.length) renderModResults(state.lastModItems);
      refreshInstalledJavas();
      requestAnimationFrame(() => _syncAllSegmentedSliders(true));
      try {
        const updated = await api().save_settings({ language: val });
        if (updated) state.settings = updated;
        showToast(eff === "en" ? "Language saved" : "Язык сохранён", "success");
      } catch (_) {}
    };
  }

  document.getElementById("set-bg-blur").oninput = (e) => {
    document.getElementById("bg-blur-label").textContent = `${e.target.value} px`;
    livePreview();
  };
  document.getElementById("set-bg-dim").oninput = (e) => {
    document.getElementById("bg-dim-label").textContent = `${e.target.value}%`;
    livePreview();
  };
  document.getElementById("set-glass-strength").oninput = (e) => {
    document.getElementById("glass-strength-label").textContent = `${e.target.value} px`;
    livePreview();
  };
  document.getElementById("set-card-opacity").oninput = (e) => {
    document.getElementById("card-opacity-label").textContent = `${e.target.value}%`;
    livePreview();
  };
  document.getElementById("set-border-radius").oninput = (e) => {
    document.getElementById("radius-label").textContent = `${e.target.value} px`;
    livePreview();
  };
  document.getElementById("set-ui-scale").oninput = (e) => {
    document.getElementById("ui-scale-label").textContent = `${e.target.value}%`;
    livePreview();
  };

  document.getElementById("btn-upload-wallpaper").onclick = async () => {
    const updated = await api().pick_app_wallpaper();
    if (updated) {
      applySettingsToUI(updated);
      showToast(_isEn() ? "Wallpaper updated!" : "Обои интерфейса обновлены!", "success");
    }
  };
  document.getElementById("btn-clear-wallpaper").onclick = async () => {
    const updated = await api().clear_app_wallpaper();
    applySettingsToUI(updated);
    showToast(_isEn() ? "Wallpaper cleared" : "Обои убраны", "info");
  };
  document.getElementById("btn-reset-ui-theme").onclick = async () => {
    const updated = await api().reset_ui_settings();
    applySettingsToUI(updated);
    showToast(_isEn() ? "Theme reset to defaults" : "Тема сброшена к стандартной", "info");
  };

  const ramMbInp = document.getElementById("set-ram-mb");
  if (ramMbInp) {
    ramMbInp.oninput = (e) => {
      const lbl = document.getElementById("ram-value-label");
      if (lbl) lbl.textContent = `${e.target.value} MB`;
    };
  }
  const javaModeSel = document.getElementById("set-java-mode");
  if (javaModeSel) {
    javaModeSel.onchange = (e) => {
      document.getElementById("custom-java-row")?.classList.toggle("hidden", e.target.value !== "custom");
    };
  }
  const browseJavaBtn = document.getElementById("btn-browse-java");
  if (browseJavaBtn) {
    browseJavaBtn.onclick = async () => {
      const p = await api().pick_java_executable();
      const inp = document.getElementById("set-custom-java");
      if (p && inp) inp.value = p;
    };
  }
  document.querySelectorAll("#jvm-preset-chips .chip-btn").forEach((ch) => {
    ch.onclick = () => {
      const val = JVM_PRESETS[ch.dataset.jvmPreset] || "";
      const inp = document.getElementById("set-jvm-args");
      if (inp) inp.value = val;
      document.querySelectorAll("#jvm-preset-chips .chip-btn").forEach((x) => x.classList.remove("active"));
      ch.classList.add("active");
      showToast(_isEn() ? "JVM preset applied — click «Save» at bottom" : "Пресет JVM подставлен — нажмите «Сохранить» внизу настроек", "info");
    };
  });
  const refJavaBtn = document.getElementById("btn-refresh-javas");
  if (refJavaBtn) refJavaBtn.onclick = refreshInstalledJavas;
  document.getElementById("btn-save-settings").onclick = async () => {
    const updated = await api().save_settings(collectSettingsPayload());
    applySettingsToUI(updated);
    showToast(_isEn() ? "Settings saved" : "Настройки сохранены", "success");
  };
}

async function refreshNewLoaderVersions() {
  const en = _isEn();
  const loader = document.getElementById("new-inst-loader").value;
  const mc = document.getElementById("new-inst-mc").value;
  const field = document.getElementById("new-inst-loader-ver-field");
  const sel = document.getElementById("new-inst-loader-ver");
  if (loader === "vanilla") {
    field.classList.add("hidden");
    sel.innerHTML = `<option value="">${en ? "None" : "Нет"}</option>`;
    return;
  }
  field.classList.remove("hidden");
  sel.innerHTML = `<option value="">${en ? "Loading versions..." : "Загрузка версий..."}</option>`;
  const vers = await api().get_loader_versions(loader, mc);
  if (!vers.length) {
    sel.innerHTML = `<option value="">${en ? `No versions available for ${escapeHtml(mc)}` : `Нет доступных версий для ${escapeHtml(mc)}`}</option>`;
  } else {
    sel.innerHTML = vers.map((v, i) => `<option value="${escapeHtml(v)}">${escapeHtml(v)}${i === 0 ? (en ? " (Recommended)" : " (Рекомендуемая)") : ""}</option>`).join("");
  }
}

window.doPrismImport = async (folder) => {
  const en = _isEn();
  try {
    closeModal("modal-prism-import");
    window.novaOnProgress(en ? `Importing ${folder} from Prism Launcher...` : `Импорт ${folder} из Prism Launcher...`, 40, 100);
    const inst = await api().import_prism_instance(folder);
    state.instances = await api().list_instances();
    renderInstances();
    renderTargetInstanceSelect();
    showToast(en ? `Instance «${inst.name}» imported` : `Сборка «${inst.name}» импортирована`, "success");
  } catch (e) {
    showToast(String(e), "error");
  } finally {
    window.novaOnProgress("", 0, 0);
  }
};

function bootController() {
  initApp()
    .then(initPresetBindings)
    .catch((e) => showToast(_isEn() ? `UI startup error: ${e}` : `Ошибка запуска UI: ${e}`, "error"));
}
if (window.pywebview?.api) {
  bootController();
} else {
  window.addEventListener("pywebviewready", bootController);
}

// ---- Smart Presets & Auto-Compatibility Resolver ----

function renderPresets() {
  const grid = document.getElementById("presets-grid");
  if (!grid) return;
  const en = _isEn();
  if (!state.presets.length) {
    grid.innerHTML = `
      <div class="empty-state" style="grid-column: 1/-1">
        <img src="assets/novaprism.svg" alt="" style="width:48px;height:48px;margin-bottom:10px;" />
        <h3>${en ? "No Presets" : "Нет пресетов"}</h3>
        <p>${en ? "Create a preset and add favorite mods — the launcher will resolve MC version & loader." : "Создайте пресет и добавьте любимые моды — лаунчер сам подберёт версию игры и модлоадер."}</p>
      </div>`;
    return;
  }

  grid.innerHTML = state.presets
    .map((p, idx) => {
      const icons = (p.mods || [])
        .slice(0, 6)
        .map((m) => `<img class="preset-mini-icon" src="${escapeHtml(m.icon_url || "assets/novaprism.svg")}" title="${escapeHtml(m.title)}" alt="" onerror="this.src='assets/novaprism.svg'"/>`)
        .join("");
      return `
      <div class="instance-card" style="--i:${Math.min(idx, 12)}">
        <div class="inst-banner cover-${escapeHtml(p.cover || "violet")}">
          <div class="inst-cube ${instIconClass(p)}">${instIconHtml(p)}</div>
          <span class="loader-badge">${(p.mods || []).length} ${en ? "mods" : "модов"}</span>
        </div>
        <div class="inst-body">
          <div class="inst-title">${escapeHtml(p.name)}</div>
          <div class="inst-sub">${escapeHtml(p.description || (en ? "Auto-resolve MC version & loader" : "Автоподбор версии и модлоадера"))}</div>
          <div class="preset-mods-avatars">${icons}</div>
          <div class="inst-actions">
            <button class="btn btn-primary btn-sm btn-play" onclick="window.openPresetEditor('${escapeHtml(p.id)}', true)">${UI_ICONS.sparkles} ${en ? "Resolve & Build" : "Подобрать и собрать"}</button>
            <button class="btn btn-glass btn-sm" onclick="window.openPresetEditor('${escapeHtml(p.id)}', false)">${en ? "Mods" : "Моды"}</button>
          </div>
        </div>
      </div>`;
    })
    .join("");
}

function renderTargetPresetSelect() {
  const sel = document.getElementById("mod-target-preset");
  if (!sel) return;
  const en = _isEn();
  const prev = sel.value;
  const emptyPresetLbl = en ? "No presets" : "Нет пресетов";
  if (!state.presets.length) {
    sel.innerHTML = `<option value="">${emptyPresetLbl}</option>`;
    _renderRichSelect(sel, "btn-target-preset", "menu-target-preset", [], () => "", () => "", emptyPresetLbl);
    return;
  }
  sel.innerHTML = state.presets.map((p) => `<option value="${escapeHtml(p.id)}">${escapeHtml(p.name)} (${(p.mods || []).length})</option>`).join("");
  if (prev && state.presets.some((p) => p.id === prev)) sel.value = prev;
  _renderRichSelect(
    sel,
    "btn-target-preset",
    "menu-target-preset",
    state.presets,
    (p) => `${p.name} (${(p.mods || []).length})`,
    (p) => en ? `${(p.mods || []).length} mods in preset` : `${(p.mods || []).length} модов в пресете`,
    emptyPresetLbl
  );
}

window.openPresetEditor = async (presetId, autoResolve = false) => {
  state.activePresetId = presetId;
  state.presetResolved = null;
  state.presetChosenCombo = null;
  const preset = state.presets.find((p) => p.id === presetId);
  if (!preset) return;
  const en = _isEn();

  document.getElementById("pe-title").textContent = preset.name;
  document.getElementById("pe-desc").textContent = preset.description || (en ? "Add mods and run auto-resolve" : "Добавьте моды и запустите автоподбор");
  document.getElementById("pe-new-inst-name").value = preset.name;
  document.getElementById("pe-quick-results").classList.add("hidden");
  document.getElementById("pe-resolve-result").classList.add("hidden");

  const targetSel = document.getElementById("pe-deploy-target");
  targetSel.innerHTML = `<option value="">${en ? "+ Create New Instance" : "+ Создать новую сборку"}</option>` +
    state.instances.map((i) => `<option value="${escapeHtml(i.id)}">${en ? "Install into:" : "Установить в:"} ${escapeHtml(i.name)} (${escapeHtml(i.mc_version)} · ${escapeHtml(i.loader)})</option>`).join("");
  document.getElementById("pe-new-inst-name-wrap").classList.remove("hidden");

  renderPresetModsList();
  openModal("modal-preset-editor");
  if (autoResolve && (preset.mods || []).length > 0) {
    await runPresetResolve();
  }
};

function renderPresetModsList() {
  const preset = state.presets.find((p) => p.id === state.activePresetId);
  const listEl = document.getElementById("pe-mods-list");
  if (!preset) return;
  const en = _isEn();
  const mods = preset.mods || [];
  document.getElementById("pe-mods-count").textContent = String(mods.length);

  if (!mods.length) {
    listEl.innerHTML = `<div class="empty-state"><h3>${en ? "No mods in preset" : "В пресете нет модов"}</h3><p>${en ? "Use the search bar above or click «+ Preset» in the Mods browser." : "Воспользуйтесь поиском выше или кнопкой «+ Пресет» в каталоге модов."}</p></div>`;
    return;
  }

  listEl.innerHTML = mods
    .map((m) => {
      const url = m.project_url || (m.source === "modrinth"
        ? `https://modrinth.com/mod/${m.slug || m.project_id}`
        : (m.source === "curseforge" && m.project_id ? `https://www.curseforge.com/projects/${m.project_id}` : ""));
      return `
    <div class="installed-mod-row">
      <div class="im-left">
        <img class="im-icon" src="${escapeHtml(m.icon_url || "assets/novaprism.svg")}" alt="" onerror="this.src='assets/novaprism.svg'"/>
        <div style="min-width:0">
          <div class="im-name">${escapeHtml(m.title)}</div>
          <div class="im-sub">
            <span class="source-pill ${escapeHtml(m.source)}">${escapeHtml(m.source)}</span>
            <span>${escapeHtml(m.author || "")}</span>
          </div>
        </div>
      </div>
      <div class="header-actions" style="gap:6px">
        ${url ? `<button type="button" class="btn btn-glass btn-sm" onclick="window.openModWebsite('${escapeHtml(url)}')" title="${en ? "Open project website" : "Открыть страницу на сайте"}">↗ ${en ? "Site" : "Сайт"}</button>` : ""}
        <button class="btn btn-danger btn-sm" onclick="window.removePresetMod('${escapeHtml(m.source)}', '${escapeHtml(m.project_id)}')">✕</button>
      </div>
    </div>`;
    })
    .join("");
}

window.removePresetMod = async (source, projectId) => {
  const updated = await api().remove_mod_from_preset(state.activePresetId, source, projectId);
  state.presets = state.presets.map((p) => (p.id === updated.id ? updated : p));
  renderPresetModsList();
  renderPresets();
  renderTargetPresetSelect();
};

async function runPresetResolve() {
  const presetId = state.activePresetId;
  if (!presetId) return;
  const en = _isEn();
  try {
    window.novaOnProgress(en ? "Analyzing mod compatibility & resolving loader..." : "Анализ совместимости модов и подбор лоадера...", 45, 100);
    const prefMc = document.getElementById("pe-pref-mc").value;
    const prefLoader = document.getElementById("pe-pref-loader").value;
    const res = await api().resolve_preset(presetId, prefMc, prefLoader);
    state.presetResolved = res;
    renderResolvedCombo(res.best, [res.best, ...(res.alternatives || [])]);
    document.getElementById("pe-resolve-result").classList.remove("hidden");
  } catch (e) {
    showToast(String(e), "error");
  } finally {
    window.novaOnProgress("", 0, 0);
  }
}

function renderResolvedCombo(combo, allCombos) {
  const en = _isEn();
  state.presetChosenCombo = combo;
  document.getElementById("pe-best-summary").textContent =
    `Minecraft ${combo.mc_version} · ${combo.loader.toUpperCase()} ${combo.loader_version ? `(${combo.loader_version})` : ""}`;
  document.getElementById("pe-best-ratio").textContent = `${combo.matched_count} / ${combo.total_count} ${en ? "mods" : "модов"}`;

  const chipsEl = document.getElementById("pe-alt-chips");
  chipsEl.innerHTML = allCombos
    .map(
      (c, idx) =>
        `<button type="button" class="chip ${c === combo ? "active" : ""}" data-combo-idx="${idx}">${escapeHtml(c.mc_version)} · ${escapeHtml(c.loader)} (${c.matched_count}/${c.total_count})</button>`
    )
    .join("");
  chipsEl.querySelectorAll(".chip").forEach((ch) => {
    ch.onclick = () => renderResolvedCombo(allCombos[Number(ch.dataset.comboIdx)], allCombos);
  });

  document.getElementById("pe-compat-list").innerHTML = combo.mods
    .map(
      (m) => `
    <div class="pe-compat-row ${m.compatible ? "" : "bad"}">
      <span style="display:inline-flex;align-items:center;gap:7px">${m.compatible ? UI_ICONS.check : UI_ICONS.cross} <strong>${escapeHtml(m.title)}</strong></span>
      <span>${escapeHtml(m.version_number)}</span>
    </div>`
    )
    .join("");
}

function initPresetBindings() {
  document.getElementById("btn-new-preset").onclick = () => {
    state.newPresetIcon = "prism";
    renderIconPicker("new-preset-icons", state.newPresetIcon, (k) => {
      state.newPresetIcon = k;
    });
    openModal("modal-create-preset");
  };

  document.querySelectorAll("#new-preset-covers .swatch").forEach((s) => {
    s.onclick = () => {
      document.querySelectorAll("#new-preset-covers .swatch").forEach((x) => x.classList.remove("active"));
      s.classList.add("active");
      state.newPresetCover = s.dataset.cover;
    };
  });

  document.getElementById("btn-confirm-create-preset").onclick = async () => {
    try {
      const name = document.getElementById("new-preset-name").value.trim();
      const desc = document.getElementById("new-preset-desc").value.trim();
      const created = await api().create_preset(name, desc, state.newPresetCover, state.newPresetIcon);
      state.presets = await api().list_presets();
      renderPresets();
      renderTargetPresetSelect();
      document.getElementById("new-preset-name").value = "";
      document.getElementById("new-preset-desc").value = "";
      closeModal("modal-create-preset");
      window.openPresetEditor(created.id, false);
    } catch (e) {
      showToast(String(e), "error");
    }
  };

  document.getElementById("btn-pe-delete").onclick = async () => {
    state.presets = await api().delete_preset(state.activePresetId);
    renderPresets();
    renderTargetPresetSelect();
    closeModal("modal-preset-editor");
    showToast(_isEn() ? "Preset deleted" : "Пресет удалён", "info");
  };

  const runQuickSearch = async () => {
    const en = _isEn();
    const q = document.getElementById("pe-quick-search").value.trim();
    if (!q) return;
    const src = document.getElementById("pe-quick-source").value;
    const box = document.getElementById("pe-quick-results");
    box.classList.remove("hidden");
    box.innerHTML = `<div class="muted">${en ? `Searching «${escapeHtml(q)}»...` : `Поиск «${escapeHtml(q)}»...`}</div>`;
    const res = await api().search_mods(q, src, "mod", "", "", "", "downloads", 0, 8);
    const items = res.items || [];
    if (!items.length) {
      box.innerHTML = `<div class="muted">${en ? "Nothing found" : "Ничего не найдено"}</div>`;
      return;
    }
    box.innerHTML = items
      .map(
        (m, idx) => `
      <div class="installed-mod-row">
        <div class="im-left">
          <img class="im-icon" src="${escapeHtml(m.icon_url || "assets/novaprism.svg")}" alt="" onerror="this.src='assets/novaprism.svg'"/>
          <div style="min-width:0">
            <div class="im-name">${escapeHtml(m.title)}</div>
            <div class="im-sub"><span class="source-pill ${escapeHtml(m.source)}">${escapeHtml(m.source)}</span><span>${escapeHtml(m.author || "")}</span></div>
          </div>
        </div>
        <button class="btn btn-primary btn-sm" data-qidx="${idx}">${en ? "+ Add" : "+ Добавить"}</button>
      </div>`
      )
      .join("");
    box.querySelectorAll("[data-qidx]").forEach((btn) => {
      btn.onclick = async () => {
        const m = items[Number(btn.dataset.qidx)];
        const updated = await api().add_mod_to_preset(state.activePresetId, {
          source: m.source,
          project_id: m.id,
          title: m.title,
          author: m.author || "",
          icon_url: m.icon_url || "",
        });
        state.presets = state.presets.map((p) => (p.id === updated.id ? updated : p));
        renderPresetModsList();
        renderPresets();
        renderTargetPresetSelect();
        showToast(_isEn() ? `«${m.title}» added to preset` : `«${m.title}» добавлен в пресет`, "success");
      };
    });
  };
  document.getElementById("btn-pe-quick-search").onclick = runQuickSearch;
  document.getElementById("pe-quick-search").onkeydown = (e) => {
    if (e.key === "Enter") runQuickSearch();
  };

  document.getElementById("btn-pe-resolve").onclick = runPresetResolve;
  document.getElementById("pe-deploy-target").onchange = (e) => {
    document.getElementById("pe-new-inst-name-wrap").classList.toggle("hidden", !!e.target.value);
  };

  document.getElementById("btn-pe-deploy").onclick = async () => {
    if (!state.presetChosenCombo) return;
    const targetInst = document.getElementById("pe-deploy-target").value;
    const newName = document.getElementById("pe-new-inst-name").value.trim();
    const preset = state.presets.find((p) => p.id === state.activePresetId);
    try {
      const res = await api().deploy_preset(
        state.activePresetId,
        newName || (preset ? preset.name : "Preset Pack"),
        targetInst,
        state.presetChosenCombo.mc_version,
        state.presetChosenCombo.loader,
        state.presetChosenCombo.loader_version || "",
        preset ? preset.cover : "violet",
        preset ? preset.icon : "prism"
      );
      state.instances = await api().list_instances();
      renderInstances();
      renderTargetInstanceSelect();
      closeModal("modal-preset-editor");
      switchView("instances");
      if (res?.cancelled) {
        showToast(_isEn() ? "Preset installation cancelled" : "Установка пресета прервана", "info");
        return;
      }
      const alreadyCount = res.already_installed?.length || 0;
      const alreadyNote = alreadyCount
        ? (_isEn() ? `, already had: ${alreadyCount}` : `, уже было: ${alreadyCount}`)
        : "";
      const skipNote = res.skipped?.length
        ? (_isEn() ? ` (skipped: ${res.skipped.join(", ")})` : ` (пропущено: ${res.skipped.join(", ")})`)
        : "";
      showToast(
        _isEn()
          ? `Instance "${res.instance.name}" ready! Installed: ${res.installed.length}${alreadyNote}${skipNote}`
          : `Сборка «${res.instance.name}» готова! Установлено новых: ${res.installed.length}${alreadyNote}${skipNote}`,
        "success"
      );
    } catch (e) {
      showToast(String(e), "error");
    }
  };
}

// ---- GitHub App Auto-Updater ----

function _isEn() {
  const l = window.__novaLang || state.systemLanguage || "ru";
  return String(l).toLowerCase() === "en";
}

function renderTopUpdateButton() {
  const btn = document.getElementById("btn-top-update");
  const lbl = document.getElementById("top-update-label");
  if (!btn || !lbl) return;

  btn.classList.remove("checking", "up-to-date", "available", "downloading");
  const ver = `v${state.appVersion || "1.2.0"}`;
  const en = _isEn();

  if (state.updateDownloading) {
    btn.classList.add("downloading");
    lbl.textContent = en
      ? `Updating ${Math.round(state.updateProgressPct)}%`
      : `Обновление ${Math.round(state.updateProgressPct)}%`;
    return;
  }
  if (state.updateChecking) {
    btn.classList.add("checking");
    lbl.textContent = en ? "Checking..." : "Проверка...";
    return;
  }
  if (state.updateInfo && state.updateInfo.update_available) {
    btn.classList.add("available");
    const nextVer = `v${state.updateInfo.latest_version}`;
    lbl.textContent = en ? `Update ${nextVer}` : `Обновить до ${nextVer}`;
    btn.title = en
      ? `New release ${nextVer} is available on GitHub`
      : `Доступна новая версия ${nextVer} на GitHub`;
    return;
  }
  if (state.updateInfo && state.updateInfo.ok) {
    btn.classList.add("up-to-date");
  }
  lbl.textContent = ver;
  btn.title = en ? "Check for GitHub updates" : "Проверить обновления на GitHub";
}

function renderUpdateModalContent() {
  const en = _isEn();
  const info = state.updateInfo;
  const curVer = `v${state.appVersion || "1.2.0"}`;
  document.getElementById("upd-cur-ver").textContent = curVer;

  const newEl = document.getElementById("upd-new-ver");
  const subEl = document.getElementById("upd-modal-sub");
  const titleEl = document.getElementById("upd-modal-title");
  const notesEl = document.getElementById("upd-notes-wrap");
  const installBtn = document.getElementById("btn-upd-install");
  const forceBtn = document.getElementById("btn-upd-force");
  const recheckBtn = document.getElementById("btn-upd-recheck");

  if (!info) {
    titleEl.textContent = en ? "NovaPrism Update" : "Обновление NovaPrism";
    subEl.textContent = en ? "Checking GitHub Releases..." : "Проверяем релизы на GitHub...";
    newEl.textContent = "...";
    notesEl.textContent = en ? "Fetching release notes..." : "Загрузка информации о релизе...";
    installBtn.classList.add("hidden");
  } else if (!info.ok) {
    titleEl.textContent = en ? "NovaPrism Update" : "Обновление NovaPrism";
    subEl.textContent = en ? "Could not reach GitHub" : "Не удалось проверить обновления";
    newEl.textContent = "—";
    notesEl.textContent = info.error || (en ? "Network error." : "Ошибка сети.");
    installBtn.classList.add("hidden");
  } else if (info.update_available) {
    const nextVer = `v${info.latest_version}`;
    titleEl.textContent = en ? `Update Available (${nextVer})` : `Доступно обновление (${nextVer})`;
    subEl.textContent = info.release_name || (en ? "A new version is ready on GitHub" : "На GitHub вышла новая версия");
    newEl.textContent = nextVer;
    notesEl.textContent = info.notes || (en ? "Bug fixes and improvements." : "Исправления и улучшения лаунчера.");
    installBtn.classList.remove("hidden");
  } else {
    titleEl.textContent = en ? "NovaPrism is Up to Date" : "Установлена актуальная версия";
    subEl.textContent = en ? "You are running the latest release from GitHub" : "У вас последняя доступная версия с GitHub";
    newEl.textContent = `v${info.latest_version || state.appVersion}`;
    notesEl.textContent = info.notes || (en ? "No pending updates found." : "Новых обновлений не найдено.");
    installBtn.classList.add("hidden");
  }

  installBtn.disabled = state.updateDownloading;
  if (forceBtn) forceBtn.disabled = state.updateDownloading || state.updateChecking;
  recheckBtn.disabled = state.updateChecking || state.updateDownloading;
}

function openAppUpdateModal() {
  renderUpdateModalContent();
  openModal("modal-app-update");
}

async function checkAppUpdates(autoPrompt = false) {
  if (!api() || state.updateChecking || state.updateDownloading) return;
  state.updateChecking = true;
  renderTopUpdateButton();
  try {
    const res = await api().check_app_update(!autoPrompt);
    state.updateInfo = res;
    if (res && res.update_available && autoPrompt) {
      openAppUpdateModal();
    } else if (!autoPrompt && res && res.ok && !res.update_available) {
      renderUpdateModalContent();
    }
  } catch (e) {
    state.updateInfo = { ok: false, error: String(e), update_available: false };
  } finally {
    state.updateChecking = false;
    renderTopUpdateButton();
    if (!document.getElementById("modal-app-update")?.classList.contains("hidden")) {
      renderUpdateModalContent();
    }
  }
}

async function startAppUpdate() {
  if (!api() || state.updateDownloading || !state.updateInfo?.update_available) return;
  const en = _isEn();
  state.updateDownloading = true;
  state.updateProgressPct = 2;
  renderTopUpdateButton();
  renderUpdateModalContent();

  const progWrap = document.getElementById("upd-progress-wrap");
  progWrap?.classList.remove("hidden");
  document.getElementById("upd-prog-stage").textContent = en ? "Downloading update..." : "Скачивание обновления...";
  document.getElementById("upd-prog-pct").textContent = "2%";
  document.getElementById("upd-prog-fill").style.width = "2%";
  document.getElementById("upd-prog-detail").textContent = "";

  try {
    await api().install_app_update(state.updateInfo);
  } catch (e) {
    window.novaOnUpdateError(String(e));
  }
}

async function startForceAppUpdate() {
  if (!api() || state.updateDownloading) return;
  const en = _isEn();
  state.updateDownloading = true;
  state.updateProgressPct = 5;
  renderTopUpdateButton();
  renderUpdateModalContent();

  const progWrap = document.getElementById("upd-progress-wrap");
  progWrap?.classList.remove("hidden");
  document.getElementById("upd-prog-stage").textContent = en ? "Downloading latest files from GitHub..." : "Скачивание изменений с GitHub...";
  document.getElementById("upd-prog-pct").textContent = "5%";
  document.getElementById("upd-prog-fill").style.width = "5%";
  document.getElementById("upd-prog-detail").textContent = "main";

  try {
    await api().force_app_update();
  } catch (e) {
    window.novaOnUpdateError(String(e));
  }
}

function bindUpdateUI() {
  document.getElementById("global-task-info")?.addEventListener("click", () => {
    const pill = document.getElementById("global-task-pill");
    if (pill?.classList.contains("running-mode")) {
      switchView("console");
    }
  });
  document.getElementById("btn-pill-cancel-task")?.addEventListener("click", async (e) => {
    e.stopPropagation();
    try {
      await api().cancel_active_task();
    } catch (_) {}
  });
  document.getElementById("btn-pill-restart")?.addEventListener("click", async (e) => {
    e.stopPropagation();
    const id = state.runningInstances?.[0] || document.getElementById("global-task-pill")?.dataset.runningId;
    if (id) await window.restartGame(id);
  });
  document.getElementById("btn-pill-kill")?.addEventListener("click", async (e) => {
    e.stopPropagation();
    const id = state.runningInstances?.[0] || document.getElementById("global-task-pill")?.dataset.runningId;
    if (id) await window.stopGame(id, true);
  });

  document.getElementById("btn-top-update")?.addEventListener("click", async () => {
    openAppUpdateModal();
    if (!state.updateDownloading && !state.updateChecking) {
      await checkAppUpdates(false);
    }
  });
  document.getElementById("btn-upd-later")?.addEventListener("click", () => {
    closeModal("modal-app-update");
  });
  document.getElementById("btn-upd-recheck")?.addEventListener("click", async () => {
    await checkAppUpdates(false);
  });
  document.getElementById("btn-upd-open-release")?.addEventListener("click", () => {
    const url = state.updateInfo?.html_url || "https://github.com/Leshanchiks/NovaPrism-Launcher/releases";
    api()?.open_external_url(url);
  });
  document.getElementById("btn-upd-install")?.addEventListener("click", startAppUpdate);
  document.getElementById("btn-upd-force")?.addEventListener("click", startForceAppUpdate);
}

window.novaOnUpdateProgress = (pct, stage, detail) => {
  const en = _isEn();
  const p = Math.max(0, Math.min(100, Number(pct || 0)));
  state.updateProgressPct = p;
  renderTopUpdateButton();

  const wrap = document.getElementById("upd-progress-wrap");
  if (wrap) wrap.classList.remove("hidden");
  const stagesRu = {
    connecting: "Подключение к GitHub Releases...",
    downloading: "Скачивание обновления...",
    applying: "Запуск обновления...",
    restarting: "Перезапуск лаунчера...",
    launched_setup: "Установщик запущен...",
  };
  const stagesEn = {
    connecting: "Connecting to GitHub Releases...",
    downloading: "Downloading update...",
    applying: "Applying update...",
    restarting: "Restarting launcher...",
    launched_setup: "Setup launched...",
  };
  const label = (en ? stagesEn : stagesRu)[stage] || (en ? "Updating..." : "Обновление...");
  const stEl = document.getElementById("upd-prog-stage");
  const pctEl = document.getElementById("upd-prog-pct");
  const fillEl = document.getElementById("upd-prog-fill");
  const detEl = document.getElementById("upd-prog-detail");
  if (stEl) stEl.textContent = label;
  if (pctEl) pctEl.textContent = `${Math.round(p)}%`;
  if (fillEl) fillEl.style.width = `${p}%`;
  if (detEl && detail) detEl.textContent = detail;
};

window.novaOnUpdateStarted = (res) => {
  const en = _isEn();
  if (res && !res.will_exit) {
    state.updateDownloading = false;
    renderTopUpdateButton();
    renderUpdateModalContent();
    showToast(en ? "Setup downloaded and launched." : "Установщик скачан и запущен.", "success");
  }
};

window.novaOnUpdateError = (msg) => {
  const en = _isEn();
  state.updateDownloading = false;
  renderTopUpdateButton();
  renderUpdateModalContent();
  showToast((en ? "Update error: " : "Ошибка обновления: ") + msg, "error");
};

// ---- Default Instance Settings Preset ----

let _presetSaveTimer = null;
let _listeningKeybindCleanup = null;

const _MC_DEFAULT_KEYBINDS = {
  "key_key.forward": "key.keyboard.w",
  "key_key.back": "key.keyboard.s",
  "key_key.left": "key.keyboard.a",
  "key_key.right": "key.keyboard.d",
  "key_key.jump": "key.keyboard.space",
  "key_key.sprint": "key.keyboard.left.control",
  "key_key.sneak": "key.keyboard.left.shift",
  "key_key.inventory": "key.keyboard.e",
  "key_key.swapOffhand": "key.keyboard.f",
  "key_key.drop": "key.keyboard.q",
  "key_key.togglePerspective": "key.keyboard.f5",
  "key_key.playerlist": "key.keyboard.tab",
  "key_key.chat": "key.keyboard.t",
  "key_key.fullscreen": "key.keyboard.f11",
};

const _MC_KEYBIND_ITEMS = [
  ["key_key.forward", "Вперёд", "Forward"],
  ["key_key.back", "Назад", "Back"],
  ["key_key.left", "Влево", "Strafe Left"],
  ["key_key.right", "Вправо", "Strafe Right"],
  ["key_key.jump", "Прыжок", "Jump"],
  ["key_key.sprint", "Бег", "Sprint"],
  ["key_key.sneak", "Присед", "Sneak"],
  ["key_key.inventory", "Инвентарь", "Inventory"],
  ["key_key.swapOffhand", "Смена руки", "Swap Offhand"],
  ["key_key.drop", "Выбросить", "Drop Item"],
  ["key_key.togglePerspective", "Вид (F5)", "Perspective"],
  ["key_key.playerlist", "Игроки (Tab)", "Player List"],
  ["key_key.chat", "Чат", "Chat"],
  ["key_key.fullscreen", "Полный экран", "Fullscreen"],
];

function _formatMcKeyLabel(raw) {
  const s = String(raw || "");
  if (!s || s === "key.keyboard.unknown") return "NONE";
  if (s.startsWith("key.mouse.")) {
    const m = s.slice("key.mouse.".length);
    return { left: "LMB", right: "RMB", middle: "MMB", "4": "M4", "5": "M5" }[m] || `M${m.toUpperCase()}`;
  }
  if (s.startsWith("key.keyboard.")) {
    const k = s.slice("key.keyboard.".length);
    const shortMap = {
      "left.control": "LCTRL", "right.control": "RCTRL",
      "left.shift": "LSHIFT", "right.shift": "RSHIFT",
      "left.alt": "LALT", "right.alt": "RALT",
      "space": "SPACE", "tab": "TAB", "caps.lock": "CAPS",
      "enter": "ENTER", "backspace": "BKSP",
      "grave.accent": "`", "left.bracket": "[", "right.bracket": "]",
      "backslash": "\\", "semicolon": ";", "apostrophe": "'",
      "comma": ",", "period": ".", "slash": "/", "minus": "-", "equal": "=",
    };
    return shortMap[k] || k.replace("keypad.", "NUM ").toUpperCase();
  }
  return s.toUpperCase();
}

function _jsCodeToMcKey(code) {
  if (!code) return "";
  if (/^Key[A-Z]$/.test(code)) return `key.keyboard.${code.slice(3).toLowerCase()}`;
  if (/^Digit[0-9]$/.test(code)) return `key.keyboard.${code.slice(5)}`;
  if (/^F([1-9]|1[0-2])$/.test(code)) return `key.keyboard.${code.toLowerCase()}`;
  if (/^Numpad[0-9]$/.test(code)) return `key.keyboard.keypad.${code.slice(6)}`;
  const map = {
    Space: "key.keyboard.space",
    ControlLeft: "key.keyboard.left.control", ControlRight: "key.keyboard.right.control",
    ShiftLeft: "key.keyboard.left.shift", ShiftRight: "key.keyboard.right.shift",
    AltLeft: "key.keyboard.left.alt", AltRight: "key.keyboard.right.alt",
    Tab: "key.keyboard.tab", CapsLock: "key.keyboard.caps.lock",
    Enter: "key.keyboard.enter", NumpadEnter: "key.keyboard.keypad.enter",
    Backquote: "key.keyboard.grave.accent", Minus: "key.keyboard.minus", Equal: "key.keyboard.equal",
    BracketLeft: "key.keyboard.left.bracket", BracketRight: "key.keyboard.right.bracket",
    Backslash: "key.keyboard.backslash", Semicolon: "key.keyboard.semicolon",
    Quote: "key.keyboard.apostrophe", Comma: "key.keyboard.comma",
    Period: "key.keyboard.period", Slash: "key.keyboard.slash",
    Insert: "key.keyboard.insert", Home: "key.keyboard.home", End: "key.keyboard.end",
    PageUp: "key.keyboard.page.up", PageDown: "key.keyboard.page.down",
    ArrowUp: "key.keyboard.up", ArrowDown: "key.keyboard.down",
    ArrowLeft: "key.keyboard.left", ArrowRight: "key.keyboard.right",
  };
  return map[code] || "";
}

function _jsMouseToMcKey(btn) {
  return { 0: "key.mouse.left", 1: "key.mouse.middle", 2: "key.mouse.right", 3: "key.mouse.4", 4: "key.mouse.5" }[btn] || "";
}

function _defaultGameOptions() {
  return {
    enabled: true,
    render_distance: 12,
    simulation_distance: 12,
    max_fps: 120,
    enable_vsync: false,
    fov: 80,
    graphics: "fancy",
    ao: true,
    render_clouds: "true",
    particles: 0,
    entity_shadows: true,
    gui_scale: 0,
    gamma: 100,
    fullscreen: false,
    bob_view: true,
    lang: "auto",
    mouse_sensitivity: 100,
    auto_jump: false,
    raw_mouse_input: true,
    toggle_sprint: false,
    toggle_crouch: false,
    sound_master: 100,
    sound_music: 25,
    keybinds: { ..._MC_DEFAULT_KEYBINDS },
    extra_raw: {},
  };
}

function _presetDraft() {
  const base = {
    enabled: true,
    loader: "fabric",
    ram_mb: 4096,
    window_width: 1280,
    window_height: 720,
    jvm_preset: "global",
    jvm_args: "",
    auto_update_mods: true,
    cover: "emerald",
    icon: "prism",
    game_options: _defaultGameOptions(),
  };
  const saved = state.settings?.new_instance_preset || {};
  const go = { ..._defaultGameOptions(), ...(saved.game_options || {}) };
  go.keybinds = { ..._MC_DEFAULT_KEYBINDS, ...((saved.game_options || {}).keybinds || {}) };
  go.extra_raw = { ...((saved.game_options || {}).extra_raw || {}) };
  return { ...base, ...saved, game_options: go };
}

function _setPresetChipText(id, nextText) {
  const el = document.getElementById(id);
  if (!el) return;
  const prev = el.dataset.prevVal;
  el.textContent = nextText;
  el.dataset.prevVal = nextText;
  if (prev !== undefined && prev !== nextText && document.body.dataset.anim !== "off") {
    el.classList.remove("chip-pop");
    void el.offsetWidth;
    el.classList.add("chip-pop");
  }
}

function updatePresetLiveStrip(p) {
  const en = _isEn();
  const go = p.game_options || _defaultGameOptions();
  const disabled = p.enabled === false;
  const body = document.getElementById("preset-cfg-body");
  if (body) body.classList.toggle("is-disabled", disabled);
  const strip = document.getElementById("preset-live-strip");
  if (strip) strip.classList.toggle("is-muted", disabled);
  const badge = document.querySelector(".preset-defaults-card .brand-badge");
  if (badge) badge.classList.toggle("is-off", disabled);

  _setPresetChipText("plive-ram", `${p.ram_mb || 4096} MB RAM`);
  _setPresetChipText("plive-res", `${p.window_width || 1280} × ${p.window_height || 720}`);
  _setPresetChipText("plive-loader", (p.loader || "fabric").replace(/^\w/, (c) => c.toUpperCase()));
  const rd = go.render_distance || 12;
  _setPresetChipText("plive-rd", en ? `Render: ${rd} ch` : `Прорисовка: ${rd} ч.`);
  const fpsNum = Number(go.max_fps || 120);
  _setPresetChipText("plive-fps", fpsNum >= 260 ? (en ? "FPS: Unlimited" : "FPS: Макс") : `${fpsNum} FPS`);
  _setPresetChipText("plive-fov", `FOV ${go.fov || 80}°`);
}

function renderPresetKeybindsGrid(keybinds, justBoundKey = null) {
  const grid = document.getElementById("preset-keybinds-grid");
  if (!grid) return;
  const en = _isEn();
  const kb = { ..._MC_DEFAULT_KEYBINDS, ...(keybinds || {}) };
  grid.classList.toggle("no-stagger", !!justBoundKey);
  grid.innerHTML = _MC_KEYBIND_ITEMS
    .map(([key, ruLbl, enLbl], idx) => `
      <div class="keybind-row" style="--ki:${Math.min(idx, 14)}">
        <span class="keybind-lbl">${escapeHtml(en ? enLbl : ruLbl)}</span>
        <button type="button" class="keybind-cap ${justBoundKey === key ? "just-bound" : ""}" data-kb="${escapeHtml(key)}">${escapeHtml(_formatMcKeyLabel(kb[key]))}</button>
      </div>`)
    .join("");

  grid.querySelectorAll(".keybind-cap").forEach((btn) => {
    btn.onclick = (e) => {
      e.stopPropagation();
      startKeybindCapture(btn.dataset.kb, btn);
    };
  });
}

function startKeybindCapture(kbKey, btn) {
  if (_listeningKeybindCleanup) _listeningKeybindCleanup();
  const en = _isEn();
  btn.classList.add("listening");
  btn.textContent = en ? "Press key..." : "Нажмите...";

  const finish = (mcVal) => {
    cleanup();
    const draft = _presetDraft();
    draft.game_options.keybinds[kbKey] = mcVal;
    if (!state.settings) state.settings = {};
    state.settings.new_instance_preset = draft;
    renderPresetKeybindsGrid(draft.game_options.keybinds, kbKey);
    schedulePresetAutoSave();
  };

  const onKey = (ev) => {
    ev.preventDefault();
    ev.stopPropagation();
    if (ev.code === "Escape") {
      cleanup();
      renderPresetKeybindsGrid(_presetDraft().game_options.keybinds);
      return;
    }
    if (ev.code === "Backspace" || ev.code === "Delete") {
      finish("key.keyboard.unknown");
      return;
    }
    const mapped = _jsCodeToMcKey(ev.code);
    if (mapped) finish(mapped);
  };

  const onMouse = (ev) => {
    if (ev.target === btn) return;
    ev.preventDefault();
    ev.stopPropagation();
    const mapped = _jsMouseToMcKey(ev.button);
    if (mapped) finish(mapped);
  };

  const cleanup = () => {
    window.removeEventListener("keydown", onKey, true);
    window.removeEventListener("mousedown", onMouse, true);
    btn.classList.remove("listening");
    _listeningKeybindCleanup = null;
  };

  _listeningKeybindCleanup = cleanup;
  setTimeout(() => {
    window.addEventListener("keydown", onKey, true);
    window.addEventListener("mousedown", onMouse, true);
  }, 20);
}

function renderNewInstancePresetUI(rawPreset) {
  const merged = _presetDraft();
  const p = rawPreset ? { ...merged, ...rawPreset } : merged;
  const go = { ..._defaultGameOptions(), ...((rawPreset || merged).game_options || {}) };
  go.keybinds = { ..._MC_DEFAULT_KEYBINDS, ...(((rawPreset || merged).game_options || {}).keybinds || {}) };
  go.extra_raw = { ...(((rawPreset || merged).game_options || {}).extra_raw || {}) };
  p.game_options = go;

  if (!state.settings) state.settings = {};
  state.settings.new_instance_preset = p;

  const enEl = document.getElementById("preset-cfg-enabled");
  if (!enEl) return;
  const en = _isEn();
  enEl.checked = p.enabled !== false;

  const ramSlider = document.getElementById("preset-cfg-ram");
  const ramVal = Number(p.ram_mb || 4096);
  ramSlider.value = ramVal;
  document.getElementById("preset-cfg-ram-label").textContent = `${ramVal} MB`;
  document.querySelectorAll("#preset-ram-quick-chips .chip-btn").forEach((ch) => {
    ch.classList.toggle("active", Number(ch.dataset.ram) === ramVal);
  });

  const w = Number(p.window_width || 1280);
  const h = Number(p.window_height || 720);
  document.getElementById("preset-cfg-win-w").value = w;
  document.getElementById("preset-cfg-win-h").value = h;
  document.querySelectorAll("#preset-res-quick-chips .chip-btn").forEach((ch) => {
    ch.classList.toggle("active", Number(ch.dataset.w) === w && Number(ch.dataset.h) === h);
  });

  const jvmMode = p.jvm_preset || "global";
  document.querySelectorAll("#preset-cfg-jvm-chips .chip-btn").forEach((ch) => {
    ch.classList.toggle("active", ch.dataset.jvmMode === jvmMode);
  });
  const customJvmInput = document.getElementById("preset-cfg-jvm-args");
  customJvmInput.value = p.jvm_args || "";
  customJvmInput.classList.toggle("hidden", jvmMode !== "custom");

  const loader = p.loader || "fabric";
  document.querySelectorAll("#preset-cfg-loader-chips .chip-btn").forEach((ch) => {
    ch.classList.toggle("active", ch.dataset.loader === loader);
  });

  const cover = p.cover || "emerald";
  document.querySelectorAll("#preset-cfg-covers .swatch").forEach((sw) => {
    sw.classList.toggle("active", sw.dataset.cover === cover);
  });

  renderIconPicker("preset-cfg-icons", p.icon || "prism", (k) => {
    const draft = _presetDraft();
    draft.icon = k;
    schedulePresetAutoSave();
  });

  document.getElementById("preset-cfg-autoupdate").checked = p.auto_update_mods !== false;

  // Game Options UI (Tab 2 & Tab 3)
  document.getElementById("go-enabled").checked = go.enabled !== false;

  const rd = Number(go.render_distance || 12);
  document.getElementById("go-render-distance").value = rd;
  document.getElementById("go-rd-label").textContent = en ? `${rd} chunks` : `${rd} чанков`;
  document.querySelectorAll("#go-rd-chips .chip-btn").forEach((ch) => ch.classList.toggle("active", Number(ch.dataset.rd) === rd));

  const sd = Number(go.simulation_distance || 12);
  document.getElementById("go-sim-distance").value = sd;
  document.getElementById("go-sd-label").textContent = en ? `${sd} chunks` : `${sd} чанков`;

  const fps = Number(go.max_fps || 120);
  document.getElementById("go-max-fps").value = fps;
  document.getElementById("go-fps-label").textContent = fps >= 260 ? (en ? "Unlimited" : "Без лимита") : `${fps} FPS`;
  document.querySelectorAll("#go-fps-chips .chip-btn").forEach((ch) => ch.classList.toggle("active", Number(ch.dataset.fps) === fps));
  document.getElementById("go-vsync").checked = !!go.enable_vsync;

  const fov = Number(go.fov || 80);
  document.getElementById("go-fov").value = fov;
  document.getElementById("go-fov-label").textContent = `${fov}°`;
  document.querySelectorAll("#go-fov-chips .chip-btn").forEach((ch) => ch.classList.toggle("active", Number(ch.dataset.fov) === fov));

  document.querySelectorAll("#go-gfx-chips .chip-btn").forEach((ch) => ch.classList.toggle("active", ch.dataset.gfx === (go.graphics || "fancy")));
  document.querySelectorAll("#go-clouds-chips .chip-btn").forEach((ch) => ch.classList.toggle("active", ch.dataset.clouds === String(go.render_clouds ?? "true")));
  document.querySelectorAll("#go-particles-chips .chip-btn").forEach((ch) => ch.classList.toggle("active", Number(ch.dataset.part) === Number(go.particles ?? 0)));
  document.querySelectorAll("#go-guiscale-chips .chip-btn").forEach((ch) => ch.classList.toggle("active", Number(ch.dataset.gui) === Number(go.gui_scale ?? 0)));

  const gamma = Number(go.gamma ?? 100);
  document.getElementById("go-gamma").value = gamma;
  document.getElementById("go-gamma-label").textContent = `${gamma}%`;

  document.getElementById("go-ao").checked = go.ao !== false;
  document.getElementById("go-shadows").checked = go.entity_shadows !== false;
  document.getElementById("go-bob").checked = go.bob_view !== false;
  document.getElementById("go-fullscreen").checked = !!go.fullscreen;

  const sens = Number(go.mouse_sensitivity ?? 100);
  document.getElementById("go-mouse-sens").value = sens;
  document.getElementById("go-sens-label").textContent = `${sens}%`;

  const mVol = Number(go.sound_master ?? 100);
  document.getElementById("go-sound-master").value = mVol;
  document.getElementById("go-master-label").textContent = `${mVol}%`;

  const muVol = Number(go.sound_music ?? 25);
  document.getElementById("go-sound-music").value = muVol;
  document.getElementById("go-music-label").textContent = `${muVol}%`;

  document.getElementById("go-lang").value = go.lang || "auto";
  document.getElementById("go-autojump").checked = !!go.auto_jump;
  document.getElementById("go-raw-mouse").checked = go.raw_mouse_input !== false;
  document.getElementById("go-toggle-sprint").checked = !!go.toggle_sprint;
  document.getElementById("go-toggle-crouch").checked = !!go.toggle_crouch;

  renderPresetKeybindsGrid(go.keybinds);

  const extraCount = Object.keys(go.extra_raw || {}).length;
  const exWrap = document.getElementById("go-extra-wrap");
  if (exWrap) {
    exWrap.classList.toggle("hidden", extraCount === 0);
    document.getElementById("go-extra-label").textContent = en
      ? `Imported extra options: ${extraCount} (mod keys & audio)`
      : `Импортировано доп. параметров: ${extraCount} (клавиши модов и др.)`;
  }

  updatePresetLiveStrip(p);
  _syncAllRangeFills(document.getElementById("preset-cfg-body") || document);
  requestAnimationFrame(() => _syncSegmentedSlider(document.getElementById("preset-cfg-tabs"), true));
}

function collectNewInstancePreset() {
  const cur = _presetDraft();
  const activeJvm = document.querySelector("#preset-cfg-jvm-chips .chip-btn.active")?.dataset.jvmMode || cur.jvm_preset || "global";
  const activeLoader = document.querySelector("#preset-cfg-loader-chips .chip-btn.active")?.dataset.loader || cur.loader || "fabric";
  const activeCover = document.querySelector("#preset-cfg-covers .swatch.active")?.dataset.cover || cur.cover || "emerald";
  const activeIcon = document.querySelector("#preset-cfg-icons .icon-opt.active")?.dataset.icon || cur.icon || "prism";

  const activeGfx = document.querySelector("#go-gfx-chips .chip-btn.active")?.dataset.gfx || cur.game_options.graphics || "fancy";
  const activeClouds = document.querySelector("#go-clouds-chips .chip-btn.active")?.dataset.clouds ?? String(cur.game_options.render_clouds ?? "true");
  const activePart = Number(document.querySelector("#go-particles-chips .chip-btn.active")?.dataset.part ?? cur.game_options.particles ?? 0);
  const activeGui = Number(document.querySelector("#go-guiscale-chips .chip-btn.active")?.dataset.gui ?? cur.game_options.gui_scale ?? 0);

  return {
    enabled: !!document.getElementById("preset-cfg-enabled")?.checked,
    loader: activeLoader,
    ram_mb: Number(document.getElementById("preset-cfg-ram")?.value || 4096),
    window_width: Math.max(640, Number(document.getElementById("preset-cfg-win-w")?.value || 1280)),
    window_height: Math.max(480, Number(document.getElementById("preset-cfg-win-h")?.value || 720)),
    jvm_preset: activeJvm,
    jvm_args: document.getElementById("preset-cfg-jvm-args")?.value.trim() || "",
    auto_update_mods: !!document.getElementById("preset-cfg-autoupdate")?.checked,
    cover: activeCover,
    icon: activeIcon,
    game_options: {
      enabled: !!document.getElementById("go-enabled")?.checked,
      render_distance: Number(document.getElementById("go-render-distance")?.value || 12),
      simulation_distance: Number(document.getElementById("go-sim-distance")?.value || 12),
      max_fps: Number(document.getElementById("go-max-fps")?.value || 120),
      enable_vsync: !!document.getElementById("go-vsync")?.checked,
      fov: Number(document.getElementById("go-fov")?.value || 80),
      graphics: activeGfx,
      ao: !!document.getElementById("go-ao")?.checked,
      render_clouds: activeClouds,
      particles: activePart,
      entity_shadows: !!document.getElementById("go-shadows")?.checked,
      gui_scale: activeGui,
      gamma: Number(document.getElementById("go-gamma")?.value ?? 100),
      fullscreen: !!document.getElementById("go-fullscreen")?.checked,
      bob_view: !!document.getElementById("go-bob")?.checked,
      lang: document.getElementById("go-lang")?.value || "auto",
      mouse_sensitivity: Number(document.getElementById("go-mouse-sens")?.value || 100),
      auto_jump: !!document.getElementById("go-autojump")?.checked,
      raw_mouse_input: !!document.getElementById("go-raw-mouse")?.checked,
      toggle_sprint: !!document.getElementById("go-toggle-sprint")?.checked,
      toggle_crouch: !!document.getElementById("go-toggle-crouch")?.checked,
      sound_master: Number(document.getElementById("go-sound-master")?.value ?? 100),
      sound_music: Number(document.getElementById("go-sound-music")?.value ?? 25),
      keybinds: { ...cur.game_options.keybinds },
      extra_raw: { ...(cur.game_options.extra_raw || {}) },
    },
  };
}

function schedulePresetAutoSave() {
  const next = collectNewInstancePreset();
  if (!state.settings) state.settings = {};
  state.settings.new_instance_preset = next;
  updatePresetLiveStrip(next);

  clearTimeout(_presetSaveTimer);
  _presetSaveTimer = setTimeout(async () => {
    try {
      const saved = await api()?.save_settings({ new_instance_preset: next });
      if (saved) state.settings = saved;
    } catch (_) {}
  }, 240);
}

function _bindChipGroup(containerSelector, onPick) {
  document.querySelectorAll(`${containerSelector} .chip-btn`).forEach((ch) => {
    ch.onclick = () => {
      document.querySelectorAll(`${containerSelector} .chip-btn`).forEach((x) => x.classList.toggle("active", x === ch));
      onPick?.(ch);
      schedulePresetAutoSave();
    };
  });
}

function bindNewInstancePresetUI() {
  const enEl = document.getElementById("preset-cfg-enabled");
  if (!enEl) return;

  const tabSeg = document.getElementById("preset-cfg-tabs");
  const tabBtns = [...document.querySelectorAll("#preset-cfg-tabs .seg-btn")];
  let _presetHeightCleanup = null;

  tabBtns.forEach((btn) => {
    btn.onclick = () => {
      const target = btn.dataset.ptab;
      const body = document.getElementById("preset-cfg-body");
      const panes = [...document.querySelectorAll(".preset-tab-pane")];
      const nextPane = document.getElementById(`ptab-${target}`);
      const prevBtn = tabBtns.find((b) => b.classList.contains("active"));
      const prevPane = panes.find((p) => !p.classList.contains("hidden"));

      tabBtns.forEach((b) => b.classList.toggle("active", b === btn));
      _syncSegmentedSlider(tabSeg, false);

      if (!nextPane || nextPane === prevPane) return;

      const prevIdx = prevBtn ? tabBtns.indexOf(prevBtn) : 0;
      const nextIdx = tabBtns.indexOf(btn);
      const dirClass = nextIdx >= prevIdx ? "dir-right" : "dir-left";

      if (_presetHeightCleanup) {
        _presetHeightCleanup();
        _presetHeightCleanup = null;
      }

      const animOn = document.body.dataset.anim !== "off";
      const startH = body && animOn ? body.getBoundingClientRect().height : 0;

      panes.forEach((p) => {
        p.classList.add("hidden");
        p.classList.remove("active", "dir-right", "dir-left");
      });

      if (target === "controls") {
        document.getElementById("preset-keybinds-grid")?.classList.remove("no-stagger");
      }

      nextPane.classList.remove("hidden", "dir-right", "dir-left");
      nextPane.classList.add("active", dirClass);

      if (body && startH > 0) {
        body.style.height = "auto";
        const endH = body.getBoundingClientRect().height;
        if (Math.abs(endH - startH) > 1) {
          body.style.height = `${startH}px`;
          void body.offsetHeight;
          body.style.height = `${endH}px`;
          let timer = null;
          const onEnd = (ev) => {
            if (ev && (ev.target !== body || ev.propertyName !== "height")) return;
            cleanup();
          };
          const cleanup = () => {
            body.removeEventListener("transitionend", onEnd);
            clearTimeout(timer);
            body.style.height = "";
            if (_presetHeightCleanup === cleanup) _presetHeightCleanup = null;
          };
          _presetHeightCleanup = cleanup;
          body.addEventListener("transitionend", onEnd);
          timer = setTimeout(cleanup, 340);
        } else {
          body.style.height = "";
        }
      }
    };
  });
  requestAnimationFrame(() => _syncSegmentedSlider(tabSeg, true));

  enEl.onchange = schedulePresetAutoSave;
  document.getElementById("go-enabled").onchange = schedulePresetAutoSave;
  document.getElementById("preset-cfg-autoupdate").onchange = schedulePresetAutoSave;
  document.getElementById("preset-cfg-jvm-args").oninput = schedulePresetAutoSave;

  // RAM slider + quick chips
  const ramSlider = document.getElementById("preset-cfg-ram");
  ramSlider.oninput = (e) => {
    const val = Number(e.target.value);
    document.getElementById("preset-cfg-ram-label").textContent = `${val} MB`;
    document.querySelectorAll("#preset-ram-quick-chips .chip-btn").forEach((ch) => ch.classList.toggle("active", Number(ch.dataset.ram) === val));
    schedulePresetAutoSave();
  };
  _bindChipGroup("#preset-ram-quick-chips", (ch) => {
    const val = Number(ch.dataset.ram);
    ramSlider.value = val;
    _syncRangeFill(ramSlider);
    document.getElementById("preset-cfg-ram-label").textContent = `${val} MB`;
  });

  // Resolution inputs + chips
  const syncResChips = () => {
    const w = Number(document.getElementById("preset-cfg-win-w").value);
    const h = Number(document.getElementById("preset-cfg-win-h").value);
    document.querySelectorAll("#preset-res-quick-chips .chip-btn").forEach((ch) => ch.classList.toggle("active", Number(ch.dataset.w) === w && Number(ch.dataset.h) === h));
    schedulePresetAutoSave();
  };
  document.getElementById("preset-cfg-win-w").oninput = syncResChips;
  document.getElementById("preset-cfg-win-h").oninput = syncResChips;
  _bindChipGroup("#preset-res-quick-chips", (ch) => {
    document.getElementById("preset-cfg-win-w").value = ch.dataset.w;
    document.getElementById("preset-cfg-win-h").value = ch.dataset.h;
  });

  // JVM + Loader + Cover
  _bindChipGroup("#preset-cfg-jvm-chips", (ch) => {
    const mode = ch.dataset.jvmMode;
    const customInp = document.getElementById("preset-cfg-jvm-args");
    customInp.classList.toggle("hidden", mode !== "custom");
    if (mode === "custom" && !customInp.value.trim()) customInp.value = JVM_PRESETS.aikar;
  });
  _bindChipGroup("#preset-cfg-loader-chips");
  document.querySelectorAll("#preset-cfg-covers .swatch").forEach((sw) => {
    sw.onclick = () => {
      document.querySelectorAll("#preset-cfg-covers .swatch").forEach((x) => x.classList.toggle("active", x === sw));
      schedulePresetAutoSave();
    };
  });

  // Graphics Tab controls
  const rdEl = document.getElementById("go-render-distance");
  rdEl.oninput = (e) => {
    const v = Number(e.target.value);
    document.getElementById("go-rd-label").textContent = _isEn() ? `${v} chunks` : `${v} чанков`;
    document.querySelectorAll("#go-rd-chips .chip-btn").forEach((ch) => ch.classList.toggle("active", Number(ch.dataset.rd) === v));
    schedulePresetAutoSave();
  };
  _bindChipGroup("#go-rd-chips", (ch) => {
    const v = Number(ch.dataset.rd);
    rdEl.value = v;
    _syncRangeFill(rdEl);
    document.getElementById("go-rd-label").textContent = _isEn() ? `${v} chunks` : `${v} чанков`;
  });

  document.getElementById("go-sim-distance").oninput = (e) => {
    const v = Number(e.target.value);
    document.getElementById("go-sd-label").textContent = _isEn() ? `${v} chunks` : `${v} чанков`;
    schedulePresetAutoSave();
  };

  const fpsEl = document.getElementById("go-max-fps");
  fpsEl.oninput = (e) => {
    const v = Number(e.target.value);
    document.getElementById("go-fps-label").textContent = v >= 260 ? (_isEn() ? "Unlimited" : "Без лимита") : `${v} FPS`;
    document.querySelectorAll("#go-fps-chips .chip-btn").forEach((ch) => ch.classList.toggle("active", Number(ch.dataset.fps) === v));
    schedulePresetAutoSave();
  };
  _bindChipGroup("#go-fps-chips", (ch) => {
    const v = Number(ch.dataset.fps);
    fpsEl.value = v;
    _syncRangeFill(fpsEl);
    document.getElementById("go-fps-label").textContent = v >= 260 ? (_isEn() ? "Unlimited" : "Без лимита") : `${v} FPS`;
  });

  const fovEl = document.getElementById("go-fov");
  fovEl.oninput = (e) => {
    const v = Number(e.target.value);
    document.getElementById("go-fov-label").textContent = `${v}°`;
    document.querySelectorAll("#go-fov-chips .chip-btn").forEach((ch) => ch.classList.toggle("active", Number(ch.dataset.fov) === v));
    schedulePresetAutoSave();
  };
  _bindChipGroup("#go-fov-chips", (ch) => {
    const v = Number(ch.dataset.fov);
    fovEl.value = v;
    _syncRangeFill(fovEl);
    document.getElementById("go-fov-label").textContent = `${v}°`;
  });

  document.getElementById("go-gamma").oninput = (e) => {
    document.getElementById("go-gamma-label").textContent = `${e.target.value}%`;
    schedulePresetAutoSave();
  };

  _bindChipGroup("#go-gfx-chips");
  _bindChipGroup("#go-clouds-chips");
  _bindChipGroup("#go-particles-chips");
  _bindChipGroup("#go-guiscale-chips");

  ["go-vsync", "go-ao", "go-shadows", "go-bob", "go-fullscreen", "go-autojump", "go-raw-mouse", "go-toggle-sprint", "go-toggle-crouch", "go-lang"].forEach((id) => {
    document.getElementById(id).onchange = schedulePresetAutoSave;
  });

  // Controls / Sound sliders
  document.getElementById("go-mouse-sens").oninput = (e) => {
    document.getElementById("go-sens-label").textContent = `${e.target.value}%`;
    schedulePresetAutoSave();
  };
  document.getElementById("go-sound-master").oninput = (e) => {
    document.getElementById("go-master-label").textContent = `${e.target.value}%`;
    schedulePresetAutoSave();
  };
  document.getElementById("go-sound-music").oninput = (e) => {
    document.getElementById("go-music-label").textContent = `${e.target.value}%`;
    schedulePresetAutoSave();
  };

  document.getElementById("btn-go-reset-keys").onclick = () => {
    const draft = _presetDraft();
    draft.game_options.keybinds = { ..._MC_DEFAULT_KEYBINDS };
    state.settings.new_instance_preset = draft;
    renderPresetKeybindsGrid(draft.game_options.keybinds);
    schedulePresetAutoSave();
    showToast(_isEn() ? "Keybinds reset to default" : "Клавиши сброшены по умолчанию", "info");
  };

  document.getElementById("btn-go-clear-extra").onclick = () => {
    const draft = _presetDraft();
    draft.game_options.extra_raw = {};
    state.settings.new_instance_preset = draft;
    renderNewInstancePresetUI(draft);
    schedulePresetAutoSave();
    showToast(_isEn() ? "Cleared imported extra options" : "Дополнительные строки очищены", "info");
  };

  document.getElementById("btn-preset-import-inst").onclick = async () => {
    const instId = document.getElementById("preset-import-inst-select").value;
    if (!instId) return;
    try {
      const updated = await api().import_preset_game_options(instId);
      if (updated) applySettingsToUI(updated);
      showToast(_isEn() ? "Imported options.txt into preset!" : "Настройки и клавиши из сборки загружены в пресет!", "success");
    } catch (e) {
      showToast(String(e), "error");
    }
  };

  document.getElementById("btn-apply-preset-all").onclick = async () => {
    try {
      const next = collectNewInstancePreset();
      const saved = await api().save_settings({ new_instance_preset: next });
      if (saved) state.settings = saved;
      const count = await api().apply_preset_to_all_instances();
      state.instances = await api().list_instances();
      renderInstances();
      showToast(
        _isEn()
          ? `Applied preset to ${count} instances`
          : `Пресет (и options.txt) применён к ${count} сборкам`,
        "success"
      );
    } catch (e) {
      showToast(String(e), "error");
    }
  };
}

// ---- Dynamic Visual Mod Configurator ----

function _updateModConfigStatus() {
  const el = document.getElementById("mc-cfg-status");
  if (!el || !state.modConfig) return;
  const en = _isEn();
  if (state.modConfig.mode === "raw") {
    el.textContent = state.modConfig.currentRelPath || "";
    return;
  }
  const n = Object.keys(state.modConfig.dirtyUpdates || {}).length;
  el.textContent = n > 0
    ? (en ? `Unsaved changes: ${n}` : `Изменено параметров: ${n}`)
    : `${state.modConfig.currentRelPath || ""}`;
}

function _setModConfigFieldValue(field, val) {
  if (!state.modConfig) return;
  field.value = val;
  state.modConfig.dirtyUpdates[field.key_path] = val;
  _updateModConfigStatus();
}

function _renderModConfigVisual() {
  const wrap = document.getElementById("mc-cfg-visual-wrap");
  if (!wrap || !state.modConfig) return;
  const parsed = state.modConfig.parsed;
  const en = _isEn();

  if (!parsed || !state.modConfig.currentRelPath) {
    wrap.innerHTML = `<div class="empty-state"><h3>${en ? "No config files found for this mod" : "Конфиги для этого мода не найдены"}</h3><p>${en ? "Minecraft mods usually generate their config file on first game launch. If the mod uses a different filename, select it in the File dropdown above." : "Обычно моды создают файл настроек при первом запуске игры. Если конфиг называется иначе — выберите его в списке «Файл» выше."}</p></div>`;
    return;
  }

  if (parsed.parse_error && !(parsed.sections || []).length) {
    wrap.innerHTML = `<div class="empty-state"><h3>${en ? "Could not parse structure automatically" : "Не удалось разобрать структуру"}</h3><p>${escapeHtml(parsed.parse_error)}<br/>${en ? "Switch to Raw mode above to edit as text." : "Переключитесь в режим «Код» сверху для редактирования текстом."}</p></div>`;
    return;
  }

  const q = (document.getElementById("mc-cfg-search")?.value || "").trim().toLowerCase();
  const suggMap = parsed.suggestions || {};
  const _dlOptions = (kind) => {
    if (!kind) return [];
    if (kind === "biome_only") return suggMap.biome || [];
    if (kind === "biome_tag") return suggMap.biome_tag || [];
    if (kind === "biome") return [...(suggMap.biome || []), ...(suggMap.biome_tag || [])];
    return suggMap[kind] || [];
  };
  const _pickPlaceholder = (kind) => {
    const map = {
      biome: en ? "Pick biome / tag..." : "Выбрать биом / тег...",
      biome_only: en ? "Pick biome..." : "Выбрать биом...",
      biome_tag: en ? "Pick biome tag..." : "Выбрать тег биома...",
      dimension: en ? "Pick dimension..." : "Выбрать измерение...",
      entity: en ? "Pick entity..." : "Выбрать моба...",
      effect: en ? "Pick effect..." : "Выбрать эффект...",
      enchantment: en ? "Pick enchantment..." : "Выбрать чары...",
      block: en ? "Pick block..." : "Выбрать блок...",
      item: en ? "Pick item..." : "Выбрать предмет...",
    };
    return map[kind] || (en ? "Pick from list..." : "Выбрать из списка...");
  };
  const dlHtml = ["biome", "biome_only", "biome_tag", "dimension", "entity", "effect", "enchantment", "block", "item"]
    .map((k) => {
      const opts = _dlOptions(k);
      if (!opts.length) return "";
      return `<datalist id="mc-dl-${k}">${opts.map((v) => `<option value="${escapeHtml(v)}"></option>`).join("")}</datalist>`;
    })
    .join("");

  const sections = (parsed.sections || [])
    .map((sec) => {
      const fields = (sec.fields || []).filter((f) => {
        if (!q) return true;
        return (
          (f.label || "").toLowerCase().includes(q) ||
          (f.orig_label || "").toLowerCase().includes(q) ||
          (f.key_path || "").toLowerCase().includes(q) ||
          (f.comment || "").toLowerCase().includes(q) ||
          (f.orig_comment || "").toLowerCase().includes(q) ||
          (sec.name || "").toLowerCase().includes(q) ||
          (sec.orig_name || "").toLowerCase().includes(q)
        );
      });
      return { name: sec.name, fields };
    })
    .filter((s) => s.fields.length > 0);

  if (!sections.length) {
    wrap.innerHTML = `<div class="empty-state"><h3>${en ? "No matching settings" : "Ничего не найдено"}</h3><p>${q ? (en ? "Try clearing the search box." : "Попробуйте изменить поисковый запрос.") : (en ? "This config file has no parameters." : "В этом файле пока нет параметров.")}</p></div>`;
    return;
  }

  const fieldIndex = [];
  wrap.innerHTML = dlHtml + sections
    .map((sec) => {
      const rows = sec.fields
        .map((f) => {
          const idx = fieldIndex.length;
          fieldIndex.push(f);
          const isList = f.type === "list" || f.type === "biome_rules" || f.type === "object_list";
          const curVal = Object.prototype.hasOwnProperty.call(state.modConfig.dirtyUpdates, f.key_path)
            ? state.modConfig.dirtyUpdates[f.key_path]
            : f.value;

          const rangeBadge =
            (f.type === "int" || f.type === "float") && f.min != null && f.max != null
              ? `<span class="mc-cfg-range-tag">${f.min} .. ${f.max}</span>`
              : "";

          let ctrlHtml = "";
          if (f.type === "bool") {
            ctrlHtml = `
              <label class="switch">
                <input type="checkbox" class="mc-cfg-bool" data-fidx="${idx}" ${curVal ? "checked" : ""} />
                <span class="slider"></span>
              </label>`;
          } else if (f.type === "int" || f.type === "float") {
            const step = f.step || (f.type === "float" ? 0.05 : 1);
            if (f.has_slider && f.min != null && f.max != null) {
              const clamped = Math.max(Number(f.min), Math.min(Number(f.max), Number(curVal) || 0));
              ctrlHtml = `
                <div class="mc-cfg-slider-wrap">
                  <input type="range" class="mc-cfg-slider" data-fidx="${idx}" min="${f.min}" max="${f.max}" step="${step}" value="${clamped}" />
                  <input type="number" class="mc-cfg-num" data-fidx="${idx}" step="${f.type === "float" ? "any" : "1"}" value="${curVal}" />
                </div>`;
            } else {
              ctrlHtml = `
                <input type="number" class="mc-cfg-num" data-fidx="${idx}" step="${f.type === "float" ? "any" : "1"}" value="${curVal}" />`;
            }
          } else if (f.type === "enum" && Array.isArray(f.options)) {
            const totalLen = f.options.join("").length;
            if (f.options.length <= 5 && totalLen <= 62) {
              ctrlHtml = `<div class="filter-chips mc-cfg-enum-pills" data-fidx="${idx}">${f.options
                .map((opt) => `<button type="button" class="chip-btn ${String(curVal) === String(opt) ? "active" : ""}" data-opt="${escapeHtml(opt)}">${escapeHtml(opt)}</button>`)
                .join("")}</div>`;
            } else {
              ctrlHtml = `<select class="mc-cfg-select" data-fidx="${idx}">${f.options
                .map((opt) => `<option value="${escapeHtml(opt)}" ${String(curVal) === String(opt) ? "selected" : ""}>${escapeHtml(opt)}</option>`)
                .join("")}</select>`;
            }
          } else if (f.type === "color") {
            const normHex = String(curVal || "#ffffff").startsWith("0x")
              ? "#" + String(curVal).slice(2, 8)
              : String(curVal || "#ffffff").slice(0, 7);
            ctrlHtml = `
              <div class="mc-cfg-color-wrap">
                <input type="color" class="mc-cfg-color-picker" data-fidx="${idx}" value="${escapeHtml(normHex)}" />
                <input type="text" class="mc-cfg-num" style="width:94px !important" data-fidx="${idx}" value="${escapeHtml(curVal)}" />
              </div>`;
          } else if (f.type === "biome_rules") {
            const groups = Array.isArray(curVal) ? curVal : [];
            const kind = f.suggest_kind || "biome";
            ctrlHtml = `
              <div class="mc-rule-groups" data-fidx="${idx}">
                ${groups
                  .map((grp, gi) => {
                    const rules = Array.isArray(grp) ? grp : [];
                    const rulesHtml = rules
                      .map((r, ri) => {
                        const rtype = String(r.type || "REGISTRY_NAME");
                        const isNeg = !!r.negate;
                        const dlKey = rtype === "BIOME_TAG" ? "biome_tag" : kind === "biome" ? "biome_only" : kind;
                        const pickOpts = _dlOptions(dlKey);
                        return `
                          <div class="mc-rule-row" data-gi="${gi}" data-ri="${ri}">
                            <button type="button" class="mc-rule-neg-btn ${isNeg ? "is-neg" : "is-pos"}" title="${isNeg ? (en ? "Click to include" : "Исключить (кликните чтобы включить)") : (en ? "Click to exclude" : "Включить (кликните чтобы исключить)")}">${isNeg ? (en ? "− Exclude" : "− Исключает") : (en ? "+ Include" : "+ Включает")}</button>
                            <select class="mc-rule-type-sel">
                              <option value="BIOME_TAG" ${rtype === "BIOME_TAG" ? "selected" : ""}>${en ? "Biome Tag" : "Тег биома"}</option>
                              <option value="REGISTRY_NAME" ${rtype === "REGISTRY_NAME" ? "selected" : ""}>${en ? "Biome ID" : "Биом (ID)"}</option>
                              <option value="BIOME_DICT" ${rtype === "BIOME_DICT" ? "selected" : ""}>${en ? "Biome Dict" : "Словарь"}</option>
                            </select>
                            <input type="text" class="mc-rule-val-inp" list="mc-dl-${dlKey}" value="${escapeHtml(r.value || "")}" placeholder="minecraft:plains" />
                            ${
                              pickOpts.length
                                ? `<select class="mc-rule-pick-sel"><option value="">${escapeHtml(_pickPlaceholder(dlKey))}</option>${pickOpts
                                    .map((opt) => `<option value="${escapeHtml(opt)}" ${opt === r.value ? "selected" : ""}>${escapeHtml(opt)}</option>`)
                                    .join("")}</select>`
                                : ""
                            }
                            <button type="button" class="btn btn-glass btn-sm mc-rule-del" title="${en ? "Remove condition" : "Удалить условие"}">✕</button>
                          </div>`;
                      })
                      .join("");
                    return `
                      <div class="mc-rule-group" data-gi="${gi}">
                        <div class="mc-rule-group-head">
                          <span>${en ? `Spawn Rule #${gi + 1}` : `Правило #${gi + 1}`}</span>
                          <button type="button" class="btn btn-glass btn-sm mc-rule-grp-del" data-gi="${gi}" title="${en ? "Delete rule group" : "Удалить группу"}">✕</button>
                        </div>
                        ${rulesHtml}
                        <div class="mc-rule-group-foot">
                          <button type="button" class="btn btn-glass btn-sm mc-rule-add" data-gi="${gi}">+ ${en ? "Add condition" : "Добавить условие"}</button>
                        </div>
                      </div>`;
                  })
                  .join("")}
                <div>
                  <button type="button" class="btn btn-glass btn-sm mc-rule-grp-add">+ ${en ? "Add rule group" : "Добавить правило (ИЛИ)"}</button>
                </div>
              </div>`;
          } else if (f.type === "object_list") {
            const objs = Array.isArray(curVal) ? curVal : [];
            const kind = f.suggest_kind || "";
            ctrlHtml = `
              <div class="mc-rule-groups mc-obj-list" data-fidx="${idx}">
                ${objs
                  .map((obj, oi) => {
                    const cells = Object.entries(obj || {})
                      .map(([ok, ov]) => {
                        if (typeof ov === "boolean") {
                          return `<div class="mc-obj-cell"><label>${escapeHtml(_humanizeCfgKey(ok))}</label><label class="switch"><input type="checkbox" class="mc-obj-inp" data-oi="${oi}" data-ok="${escapeHtml(ok)}" data-otype="bool" ${ov ? "checked" : ""} /><span class="slider"></span></label></div>`;
                        }
                        if (typeof ov === "number") {
                          return `<div class="mc-obj-cell"><label>${escapeHtml(_humanizeCfgKey(ok))}</label><input type="number" step="any" class="mc-obj-inp" data-oi="${oi}" data-ok="${escapeHtml(ok)}" data-otype="number" value="${ov}" /></div>`;
                        }
                        const dlAttr = kind ? `list="mc-dl-${kind}"` : "";
                        return `<div class="mc-obj-cell"><label>${escapeHtml(_humanizeCfgKey(ok))}</label><input type="text" class="mc-obj-inp" data-oi="${oi}" data-ok="${escapeHtml(ok)}" data-otype="text" ${dlAttr} value="${escapeHtml(ov ?? "")}" /></div>`;
                      })
                      .join("");
                    return `
                      <div class="mc-obj-card" data-oi="${oi}">
                        <div class="mc-obj-card-head">
                          <span>#${oi + 1}</span>
                          <button type="button" class="btn btn-glass btn-sm mc-obj-del" data-oi="${oi}">✕</button>
                        </div>
                        <div class="mc-obj-grid">${cells}</div>
                      </div>`;
                  })
                  .join("")}
                <div>
                  <button type="button" class="btn btn-glass btn-sm mc-obj-add">+ ${en ? "Add entry" : "Добавить запись"}</button>
                </div>
              </div>`;
          } else if (f.type === "list") {
            const listItems = Array.isArray(curVal) ? curVal : [];
            const kind = f.suggest_kind || "";
            const pickOpts = _dlOptions(kind);
            const dlAttr = pickOpts.length ? `list="mc-dl-${kind}"` : "";
            ctrlHtml = `
              <div class="mc-cfg-tags" data-fidx="${idx}">
                ${listItems
                  .map(
                    (item, ti) =>
                      `<span class="mc-cfg-tag"><span>${escapeHtml(item)}</span><button type="button" class="mc-cfg-tag-del" data-tidx="${ti}" title="Удалить">✕</button></span>`
                  )
                  .join("")}
              </div>
              <div class="mc-cfg-tag-add" data-fidx="${idx}">
                ${
                  pickOpts.length
                    ? `<select class="mc-cfg-quick-pick"><option value="">${escapeHtml(_pickPlaceholder(kind))}</option>${pickOpts
                        .map((opt) => `<option value="${escapeHtml(opt)}">${escapeHtml(opt)}</option>`)
                        .join("")}</select>`
                    : ""
                }
                <input type="text" class="mc-cfg-tag-inp" ${dlAttr} placeholder="${en ? "Add value..." : "Добавить значение..."}" />
                <button type="button" class="btn btn-glass btn-sm mc-cfg-tag-add-btn">+</button>
              </div>`;
          } else {
            const kind = f.suggest_kind || "";
            const pickOpts = _dlOptions(kind);
            const dlAttr = pickOpts.length ? `list="mc-dl-${kind}"` : "";
            ctrlHtml = `<input type="text" class="mc-cfg-text" ${dlAttr} data-fidx="${idx}" value="${escapeHtml(curVal ?? "")}" />`;
          }

          return `
            <div class="mc-cfg-row ${isList ? "mc-cfg-row-col" : ""}">
              <div class="mc-cfg-info">
                <div class="mc-cfg-label" title="${escapeHtml(f.orig_label || f.raw_key || "")}">
                  <span>${escapeHtml(f.label)}</span>
                  ${rangeBadge}
                </div>
                ${f.comment ? `<div class="mc-cfg-desc">${escapeHtml(f.comment)}</div>` : ""}
              </div>
              ${isList ? ctrlHtml : `<div class="mc-cfg-ctrl">${ctrlHtml}</div>`}
            </div>`;
        })
        .join("");

      return `
        <div class="mc-cfg-section">
          <div class="mc-cfg-sec-head">
            <span>${escapeHtml(sec.name)}</span>
            <span class="muted" style="font-size:11px;font-weight:500">${sec.fields.length}</span>
          </div>
          ${rows}
        </div>`;
    })
    .join("");

  // Bind controls
  wrap.querySelectorAll(".mc-cfg-bool").forEach((inp) => {
    const f = fieldIndex[Number(inp.dataset.fidx)];
    inp.onchange = () => _setModConfigFieldValue(f, !!inp.checked);
  });

  wrap.querySelectorAll(".mc-cfg-slider").forEach((rng) => {
    const fidx = Number(rng.dataset.fidx);
    const f = fieldIndex[fidx];
    const numEl = wrap.querySelector(`.mc-cfg-num[data-fidx="${fidx}"]`);
    rng.oninput = () => {
      const v = f.type === "int" ? Math.round(Number(rng.value)) : Number(rng.value);
      if (numEl) numEl.value = String(v);
      _syncRangeFill(rng);
      _setModConfigFieldValue(f, v);
    };
    _syncRangeFill(rng);
  });

  wrap.querySelectorAll(".mc-cfg-num").forEach((numEl) => {
    const fidx = Number(numEl.dataset.fidx);
    const f = fieldIndex[fidx];
    if (f.type === "color") {
      const pick = wrap.querySelector(`.mc-cfg-color-picker[data-fidx="${fidx}"]`);
      numEl.oninput = () => {
        const val = numEl.value.trim();
        if (pick && /^#[0-9a-fA-F]{6}$/.test(val)) pick.value = val;
        _setModConfigFieldValue(f, val);
      };
      return;
    }
    const rng = wrap.querySelector(`.mc-cfg-slider[data-fidx="${fidx}"]`);
    numEl.oninput = () => {
      const raw = numEl.value.trim();
      if (raw === "" || raw === "-") return;
      const v = f.type === "int" ? parseInt(raw, 10) : parseFloat(raw);
      if (!Number.isFinite(v)) return;
      if (rng) {
        const clamped = Math.max(Number(rng.min), Math.min(Number(rng.max), v));
        rng.value = String(clamped);
        _syncRangeFill(rng);
      }
      _setModConfigFieldValue(f, v);
    };
  });

  wrap.querySelectorAll(".mc-cfg-color-picker").forEach((pick) => {
    const fidx = Number(pick.dataset.fidx);
    const f = fieldIndex[fidx];
    const txtEl = wrap.querySelector(`.mc-cfg-num[data-fidx="${fidx}"]`);
    pick.oninput = () => {
      const hex = pick.value;
      const outVal = String(f.value || "").startsWith("0x") ? "0x" + hex.slice(1) : hex;
      if (txtEl) txtEl.value = outVal;
      _setModConfigFieldValue(f, outVal);
    };
  });

  wrap.querySelectorAll(".mc-cfg-enum-pills").forEach((box) => {
    const f = fieldIndex[Number(box.dataset.fidx)];
    box.querySelectorAll(".chip-btn").forEach((btn) => {
      btn.onclick = () => {
        box.querySelectorAll(".chip-btn").forEach((x) => x.classList.remove("active"));
        btn.classList.add("active");
        _setModConfigFieldValue(f, btn.dataset.opt || "");
      };
    });
  });

  wrap.querySelectorAll(".mc-cfg-select").forEach((sel) => {
    const f = fieldIndex[Number(sel.dataset.fidx)];
    sel.onchange = () => _setModConfigFieldValue(f, sel.value);
  });

  wrap.querySelectorAll(".mc-cfg-text").forEach((inp) => {
    const f = fieldIndex[Number(inp.dataset.fidx)];
    inp.oninput = () => _setModConfigFieldValue(f, inp.value);
  });

  wrap.querySelectorAll(".mc-cfg-tags").forEach((tagsBox) => {
    const f = fieldIndex[Number(tagsBox.dataset.fidx)];
    tagsBox.querySelectorAll(".mc-cfg-tag-del").forEach((del) => {
      del.onclick = () => {
        const cur = Array.isArray(state.modConfig.dirtyUpdates[f.key_path])
          ? [...state.modConfig.dirtyUpdates[f.key_path]]
          : [...(f.value || [])];
        cur.splice(Number(del.dataset.tidx), 1);
        _setModConfigFieldValue(f, cur);
        _renderModConfigVisual();
      };
    });
  });

  wrap.querySelectorAll(".mc-cfg-tag-add").forEach((addBox) => {
    const f = fieldIndex[Number(addBox.dataset.fidx)];
    const inp = addBox.querySelector(".mc-cfg-tag-inp");
    const btn = addBox.querySelector(".mc-cfg-tag-add-btn");
    const pick = addBox.querySelector(".mc-cfg-quick-pick");
    const commitAdd = (explicitVal = null) => {
      const val = String(explicitVal != null ? explicitVal : inp.value).trim();
      if (!val) return;
      const cur = Array.isArray(state.modConfig.dirtyUpdates[f.key_path])
        ? [...state.modConfig.dirtyUpdates[f.key_path]]
        : [...(f.value || [])];
      if (!cur.includes(val)) cur.push(val);
      _setModConfigFieldValue(f, cur);
      _renderModConfigVisual();
    };
    if (pick) {
      pick.onchange = () => {
        if (!pick.value) return;
        commitAdd(pick.value);
      };
    }
    if (btn) btn.onclick = () => commitAdd();
    if (inp) {
      inp.onkeydown = (ev) => {
        if (ev.key === "Enter") {
          ev.preventDefault();
          commitAdd();
        }
      };
    }
  });

  // Bind Biome / Rule-Group builders
  wrap.querySelectorAll(".mc-rule-groups:not(.mc-obj-list)").forEach((box) => {
    const f = fieldIndex[Number(box.dataset.fidx)];
    const cloneGroups = () => {
      const src = Array.isArray(state.modConfig.dirtyUpdates[f.key_path])
        ? state.modConfig.dirtyUpdates[f.key_path]
        : f.value || [];
      return src.map((g) => (Array.isArray(g) ? g.map((r) => ({ ...r })) : []));
    };

    box.querySelectorAll(".mc-rule-row").forEach((row) => {
      const gi = Number(row.dataset.gi);
      const ri = Number(row.dataset.ri);
      const negBtn = row.querySelector(".mc-rule-neg-btn");
      const typeSel = row.querySelector(".mc-rule-type-sel");
      const valInp = row.querySelector(".mc-rule-val-inp");
      const pickSel = row.querySelector(".mc-rule-pick-sel");
      const delBtn = row.querySelector(".mc-rule-del");

      if (negBtn) {
        negBtn.onclick = () => {
          const next = cloneGroups();
          next[gi][ri].negate = !next[gi][ri].negate;
          _setModConfigFieldValue(f, next);
          _renderModConfigVisual();
        };
      }
      if (typeSel) {
        typeSel.onchange = () => {
          const next = cloneGroups();
          next[gi][ri].type = typeSel.value;
          _setModConfigFieldValue(f, next);
          _renderModConfigVisual();
        };
      }
      if (valInp) {
        valInp.oninput = () => {
          const next = cloneGroups();
          next[gi][ri].value = valInp.value.trim();
          _setModConfigFieldValue(f, next);
        };
      }
      if (pickSel) {
        pickSel.onchange = () => {
          if (!pickSel.value) return;
          const next = cloneGroups();
          next[gi][ri].value = pickSel.value;
          if (valInp) valInp.value = pickSel.value;
          _setModConfigFieldValue(f, next);
        };
      }
      if (delBtn) {
        delBtn.onclick = () => {
          const next = cloneGroups();
          next[gi].splice(ri, 1);
          if (!next[gi].length) next.splice(gi, 1);
          _setModConfigFieldValue(f, next);
          _renderModConfigVisual();
        };
      }
    });

    box.querySelectorAll(".mc-rule-add").forEach((btn) => {
      btn.onclick = () => {
        const gi = Number(btn.dataset.gi);
        const next = cloneGroups();
        const defVal = _dlOptions(f.suggest_kind === "biome" ? "biome_only" : f.suggest_kind)[0] || "minecraft:plains";
        next[gi].push({ type: "REGISTRY_NAME", negate: false, value: defVal });
        _setModConfigFieldValue(f, next);
        _renderModConfigVisual();
      };
    });

    box.querySelectorAll(".mc-rule-grp-del").forEach((btn) => {
      btn.onclick = () => {
        const gi = Number(btn.dataset.gi);
        const next = cloneGroups();
        next.splice(gi, 1);
        _setModConfigFieldValue(f, next);
        _renderModConfigVisual();
      };
    });

    const addGrpBtn = box.querySelector(".mc-rule-grp-add");
    if (addGrpBtn) {
      addGrpBtn.onclick = () => {
        const next = cloneGroups();
        const defVal = _dlOptions(f.suggest_kind === "biome" ? "biome_only" : f.suggest_kind)[0] || "minecraft:plains";
        next.push([{ type: "REGISTRY_NAME", negate: false, value: defVal }]);
        _setModConfigFieldValue(f, next);
        _renderModConfigVisual();
      };
    }
  });

  // Bind Generic Structured Object Lists
  wrap.querySelectorAll(".mc-obj-list").forEach((box) => {
    const f = fieldIndex[Number(box.dataset.fidx)];
    const cloneObjs = () => {
      const src = Array.isArray(state.modConfig.dirtyUpdates[f.key_path])
        ? state.modConfig.dirtyUpdates[f.key_path]
        : f.value || [];
      return src.map((o) => ({ ...o }));
    };

    box.querySelectorAll(".mc-obj-inp").forEach((inp) => {
      const oi = Number(inp.dataset.oi);
      const ok = inp.dataset.ok;
      const otype = inp.dataset.otype;
      const handler = () => {
        const next = cloneObjs();
        if (otype === "bool") next[oi][ok] = !!inp.checked;
        else if (otype === "number") {
          const n = parseFloat(inp.value);
          if (Number.isFinite(n)) next[oi][ok] = n;
        } else {
          next[oi][ok] = inp.value;
        }
        _setModConfigFieldValue(f, next);
      };
      if (otype === "bool") inp.onchange = handler;
      else inp.oninput = handler;
    });

    box.querySelectorAll(".mc-obj-del").forEach((btn) => {
      btn.onclick = () => {
        const next = cloneObjs();
        next.splice(Number(btn.dataset.oi), 1);
        _setModConfigFieldValue(f, next);
        _renderModConfigVisual();
      };
    });

    const addObjBtn = box.querySelector(".mc-obj-add");
    if (addObjBtn) {
      addObjBtn.onclick = () => {
        const next = cloneObjs();
        const template = next[0] ? { ...next[0] } : { value: "" };
        for (const k of Object.keys(template)) {
          if (typeof template[k] === "boolean") template[k] = false;
          else if (typeof template[k] === "number") template[k] = 0;
          else template[k] = "";
        }
        next.push(template);
        _setModConfigFieldValue(f, next);
        _renderModConfigVisual();
      };
    }
  });
}

function _humanizeCfgKey(k) {
  return String(k || "")
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/[_-]+/g, " ")
    .replace(/^./, (c) => c.toUpperCase());
}

async function _loadModConfigFile(relPath) {
  if (!state.modConfig) return;
  state.modConfig.currentRelPath = relPath;
  state.modConfig.dirtyUpdates = {};
  const wrap = document.getElementById("mc-cfg-visual-wrap");
  const rawEl = document.getElementById("mc-cfg-raw-editor");
  if (!relPath) {
    state.modConfig.parsed = null;
    if (rawEl) rawEl.value = "";
    _renderModConfigVisual();
    _updateModConfigStatus();
    return;
  }
  const en = _isEn();
  if (wrap) wrap.innerHTML = `<div class="empty-state"><h3>${en ? "Loading settings..." : "Загрузка настроек..."}</h3></div>`;
  try {
    const parsed = await api().read_mod_config(state.modConfig.instanceId, relPath);
    state.modConfig.parsed = parsed;
    if (rawEl) rawEl.value = parsed.raw_text || "";
    _renderModConfigVisual();
    _updateModConfigStatus();
  } catch (e) {
    if (wrap) wrap.innerHTML = `<div class="empty-state"><h3>${en ? "Read Error" : "Ошибка чтения"}</h3><p>${escapeHtml(e)}</p></div>`;
  }
}

function _renderModConfigFileMenu(matched, others, activePath, modIconFallback) {
  const btn = document.getElementById("btn-mc-cfg-file");
  const menu = document.getElementById("menu-mc-cfg-file");
  const sel = document.getElementById("mc-cfg-file-select");
  if (!btn || !menu || !sel) return;
  const en = _isEn();

  const chevron = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" style="width:13px;height:13px;opacity:0.7;flex-shrink:0"><polyline points="6 9 12 15 18 9"/></svg>`;
  const allEntries = [...matched, ...others];
  const cur = allEntries.find((c) => c.rel_path === activePath) || null;
  const fallbackIcon = modIconFallback || "assets/novaprism.svg";

  if (!cur) {
    btn.innerHTML = `<span class="mc-cfg-rich-btn-left"><img class="mc-cfg-opt-icon" style="width:22px;height:22px;border-radius:6px" src="${escapeHtml(fallbackIcon)}" onerror="this.src='assets/novaprism.svg'" /><span>${en ? "No config files found" : "Файлы мода не найдены"}</span></span>${chevron}`;
  } else {
    const icon = cur.icon_url || fallbackIcon;
    btn.innerHTML = `<span class="mc-cfg-rich-btn-left"><img class="mc-cfg-opt-icon" style="width:22px;height:22px;border-radius:6px" src="${escapeHtml(icon)}" onerror="this.src='assets/novaprism.svg'" /><span>${escapeHtml(cur.pretty_title || cur.display_name)}</span></span>${chevron}`;
  }

  const renderOpts = (filterText = "") => {
    const q = filterText.trim().toLowerCase();
    const filterFn = (c) =>
      !q ||
      (c.pretty_title || "").toLowerCase().includes(q) ||
      (c.pretty_sub || "").toLowerCase().includes(q) ||
      (c.display_name || "").toLowerCase().includes(q);

    const mFiltered = matched.filter(filterFn);
    const oFiltered = others.filter(filterFn);
    let html = "";
    const optHtml = (c) => {
      const icon = c.icon_url || fallbackIcon;
      return `
        <button type="button" class="rich-select-opt ${c.rel_path === activePath ? "active" : ""}" data-path="${escapeHtml(c.rel_path)}">
          <img class="mc-cfg-opt-icon" src="${escapeHtml(icon)}" alt="" onerror="this.src='assets/novaprism.svg'" />
          <span class="rich-select-opt-meta">
            <span class="rich-select-opt-title">${escapeHtml(c.pretty_title || c.display_name)}</span>
            <span class="rich-select-opt-sub">${escapeHtml(c.pretty_sub || c.display_name)}</span>
          </span>
        </button>`;
    };
    if (mFiltered.length) {
      html += `<div class="mc-cfg-menu-group">${en ? `This mod's files (${mFiltered.length})` : `Файлы этого мода (${mFiltered.length})`}</div>${mFiltered.map(optHtml).join("")}`;
    }
    if (oFiltered.length) {
      html += `<div class="mc-cfg-menu-group">${en ? `Other instance mods (${oFiltered.length})` : `Другие моды сборки (${oFiltered.length})`}</div>${oFiltered.map(optHtml).join("")}`;
    }
    if (!html) {
      html = `<div class="muted" style="padding:10px;text-align:center">${en ? "Nothing found" : "Ничего не найдено"}</div>`;
    }
    return html;
  };

  const totalCount = matched.length + others.length;
  menu.innerHTML =
    (totalCount > 8
      ? `<div class="mc-cfg-menu-search"><input type="text" id="mc-cfg-file-filter" placeholder="${en ? "Filter files..." : "Поиск файла..."}" /></div>`
      : "") + `<div id="mc-cfg-file-opts">${renderOpts("")}</div>`;

  const bindOptClicks = () => {
    menu.querySelectorAll(".rich-select-opt[data-path]").forEach((opt) => {
      opt.onclick = async (e) => {
        e.stopPropagation();
        const nextPath = opt.dataset.path || "";
        sel.value = nextPath;
        menu.classList.add("hidden");
        _renderModConfigFileMenu(matched, others, nextPath, modIconFallback);
        await _loadModConfigFile(nextPath);
      };
    });
  };
  bindOptClicks();

  const searchBox = document.getElementById("mc-cfg-file-filter");
  if (searchBox) {
    searchBox.onclick = (e) => e.stopPropagation();
    searchBox.oninput = () => {
      const box = document.getElementById("mc-cfg-file-opts");
      if (box) box.innerHTML = renderOpts(searchBox.value);
      bindOptClicks();
    };
  }

  btn.onclick = (e) => {
    e.stopPropagation();
    const wasHidden = menu.classList.contains("hidden");
    document.querySelectorAll(".rich-select-menu").forEach((m) => m.classList.add("hidden"));
    if (wasHidden) {
      menu.classList.remove("hidden");
      if (searchBox) {
        searchBox.value = "";
        const box = document.getElementById("mc-cfg-file-opts");
        if (box) box.innerHTML = renderOpts("");
        bindOptClicks();
        setTimeout(() => searchBox.focus(), 30);
      }
    }
  };
}

window.openModConfigEditor = async (modObj) => {
  const instId = state.detailInstanceId;
  if (!instId || !modObj) return;
  const modName = modObj.project_name || modObj.filename || "Mod";
  document.getElementById("mc-cfg-icon").src = modObj.icon_url || "assets/novaprism.svg";
  document.getElementById("mc-cfg-title").textContent = modName;
  document.getElementById("mc-cfg-subtitle").textContent = modObj.filename || "";
  document.getElementById("mc-cfg-search").value = "";

  state.modConfig = {
    instanceId: instId,
    mod: modObj,
    files: null,
    currentRelPath: "",
    parsed: null,
    dirtyUpdates: {},
    mode: "visual",
  };
  document.querySelectorAll("#mc-cfg-mode-seg .seg-btn").forEach((b) => b.classList.toggle("active", b.dataset.val === "visual"));
  document.getElementById("mc-cfg-visual-wrap").classList.remove("hidden");
  document.getElementById("mc-cfg-raw-wrap").classList.add("hidden");

  openModal("modal-mod-config");
  requestAnimationFrame(() => _syncSegmentedSlider(document.getElementById("mc-cfg-mode-seg"), true));

  try {
    const res = await api().find_mod_configs(instId, modObj.filename || "", modObj.project_name || "", modObj.slug || "");
    state.modConfig.files = res;
    const matched = res.matched || [];
    const allCfgs = res.all_configs || [];
    const matchedSet = new Set(matched.map((x) => x.rel_path));
    const others = allCfgs.filter((x) => !matchedSet.has(x.rel_path));

    const sel = document.getElementById("mc-cfg-file-select");
    sel.innerHTML = [...matched, ...others]
      .map((c) => `<option value="${escapeHtml(c.rel_path)}">${escapeHtml(c.pretty_title || c.display_name)}</option>`)
      .join("");
    const initialPath = matched[0]?.rel_path || "";
    sel.value = initialPath;
    _renderModConfigFileMenu(matched, others, initialPath, modObj.icon_url || "");
    await _loadModConfigFile(initialPath);
  } catch (e) {
    document.getElementById("mc-cfg-visual-wrap").innerHTML = `<div class="empty-state"><h3>${_isEn() ? "Config Scan Error" : "Ошибка поиска конфигов"}</h3><p>${escapeHtml(e)}</p></div>`;
  }
};

function bindModConfigUI() {
  const fileSel = document.getElementById("mc-cfg-file-select");
  if (fileSel) {
    fileSel.onchange = () => _loadModConfigFile(fileSel.value);
  }
  const searchInp = document.getElementById("mc-cfg-search");
  if (searchInp) {
    searchInp.oninput = () => _renderModConfigVisual();
  }
  document.querySelectorAll("#mc-cfg-mode-seg .seg-btn").forEach((b) => {
    b.onclick = () => {
      document.querySelectorAll("#mc-cfg-mode-seg .seg-btn").forEach((x) => x.classList.remove("active"));
      b.classList.add("active");
      _syncSegmentedSlider(document.getElementById("mc-cfg-mode-seg"), false);
      const mode = b.dataset.val;
      if (state.modConfig) state.modConfig.mode = mode;
      document.getElementById("mc-cfg-visual-wrap").classList.toggle("hidden", mode !== "visual");
      document.getElementById("mc-cfg-raw-wrap").classList.toggle("hidden", mode !== "raw");
      document.getElementById("mc-cfg-search").disabled = mode !== "visual";
      _updateModConfigStatus();
    };
  });
  const openBtn = document.getElementById("btn-mc-cfg-open");
  if (openBtn) {
    openBtn.onclick = () => {
      if (state.modConfig?.currentRelPath) {
        api().open_mod_config_file(state.modConfig.instanceId, state.modConfig.currentRelPath);
      }
    };
  }
  const reloadBtn = document.getElementById("btn-mc-cfg-reload");
  if (reloadBtn) {
    reloadBtn.onclick = () => {
      if (state.modConfig?.currentRelPath) _loadModConfigFile(state.modConfig.currentRelPath);
    };
  }
  const saveBtn = document.getElementById("btn-mc-cfg-save");
  if (saveBtn) {
    saveBtn.onclick = async () => {
      const mc = state.modConfig;
      if (!mc || !mc.currentRelPath) return;
      saveBtn.disabled = true;
      try {
        let saved;
        if (mc.mode === "raw") {
          const rawTxt = document.getElementById("mc-cfg-raw-editor").value;
          saved = await api().save_mod_config(mc.instanceId, mc.currentRelPath, null, rawTxt);
        } else {
          saved = await api().save_mod_config(mc.instanceId, mc.currentRelPath, mc.dirtyUpdates || {}, null);
        }
        mc.parsed = saved;
        mc.dirtyUpdates = {};
        document.getElementById("mc-cfg-raw-editor").value = saved.raw_text || "";
        _renderModConfigVisual();
        _updateModConfigStatus();
        showToast(_isEn() ? "Configuration saved" : "Настройки мода сохранены", "success");
      } catch (e) {
        showToast(String(e), "error");
      } finally {
        saveBtn.disabled = false;
      }
    };
  }
}

// ---- Loader Migration ----

function _openLoaderMigrationPrompt(instanceId, fromLoader, toLoader, mcVer) {
  const en = _isEn();
  state._pendingMigPrompt = { instanceId, fromLoader, toLoader, mcVer };
  document.getElementById("mig-prompt-title").textContent = en
    ? `Loader changed: ${fromLoader.toUpperCase()} → ${toLoader.toUpperCase()}`
    : `Загрузчик изменён: ${fromLoader.toUpperCase()} → ${toLoader.toUpperCase()}`;
  document.getElementById("mig-prompt-sub").textContent = `Minecraft ${mcVer}`;
  document.getElementById("mig-prompt-text").textContent = en
    ? `This instance has mods installed for ${fromLoader.toUpperCase()}. Would you like to search and migrate them to ${toLoader.toUpperCase()}? This step is optional.`
    : `В сборке уже установлены моды от ${fromLoader.toUpperCase()}. Хотите автоматически подобрать и перенести их под ${toLoader.toUpperCase()}? Это действие не обязательно.`;
  openModal("modal-migrate-prompt");
}

function _renderMigrationPlan(plan) {
  const sumEl = document.getElementById("mig-summary-strip");
  const listEl = document.getElementById("mig-items-list");
  const applyBtn = document.getElementById("btn-mig-apply");
  const footEl = document.getElementById("mig-foot-status");
  const en = _isEn();

  if (!plan || !(plan.items || []).length) {
    sumEl.classList.add("hidden");
    listEl.innerHTML = `<div class="empty-state"><h3>${en ? "No mods installed" : "В сборке нет модов для переноса"}</h3><p>${en ? "You can install mods for the new loader from the Mods browser." : "Установите нужные моды во вкладке «Моды и Пакеты»."}</p></div>`;
    applyBtn.disabled = true;
    footEl.textContent = "";
    return;
  }

  const s = plan.summary || {};
  sumEl.classList.remove("hidden");
  sumEl.innerHTML = `
    <span class="mig-status-pill ready">${en ? `Found: ${s.ready || 0}` : `Найдено: ${s.ready || 0}`}</span>
    <span class="mig-status-pill compatible">${en ? `Compatible: ${s.compatible || 0}` : `Уже подходят: ${s.compatible || 0}`}</span>
    <span class="mig-status-pill missing">${en ? `Not found: ${s.missing || 0}` : `Не найдены: ${s.missing || 0}`}</span>`;

  listEl.innerHTML = plan.items
    .map((it, idx) => {
      const st = it.status;
      const pillLabel =
        st === "ready"
          ? `${en ? "Found" : "Найден"} · ${(it.target_source || "").toUpperCase()}`
          : st === "compatible"
          ? (en ? "Compatible" : "Уже подходит")
          : (en ? `Not found for ${plan.target_loader}` : `Нет под ${plan.target_loader}`);
      const subText =
        st === "ready"
          ? `${it.current_version} → v${it.target_version_number}${it.note ? ` · ${it.note}` : ""}`
          : it.note || it.filename;
      return `
        <div class="mig-row is-${st}">
          <div class="mig-left">
            <input type="checkbox" class="mig-item-chk" data-midx="${idx}" ${st === "ready" && it.selected ? "checked" : ""} ${st !== "ready" ? "disabled" : ""} />
            <img class="im-icon" style="width:34px;height:34px" src="${escapeHtml(it.target_icon_url || it.icon_url || "assets/novaprism.svg")}" alt="" onerror="this.src='assets/novaprism.svg'" />
            <div class="mig-meta">
              <div class="mig-name">${escapeHtml(it.target_project_name || it.project_name)}</div>
              <div class="mig-sub">${escapeHtml(subText)}</div>
            </div>
          </div>
          <span class="mig-status-pill ${st}">${escapeHtml(pillLabel)}</span>
        </div>`;
    })
    .join("");

  const syncSelectedCount = () => {
    const checkedCnt = (plan.items || []).filter((x) => x.status === "ready" && x.selected).length;
    const disableUnmatched = !!document.getElementById("mig-disable-unmatched")?.checked;
    applyBtn.disabled = checkedCnt === 0 && !(disableUnmatched && (s.missing || 0) > 0);
    footEl.textContent = en
      ? `Selected to download: ${checkedCnt}`
      : `Выбрано к переносу: ${checkedCnt}`;
  };

  listEl.querySelectorAll(".mig-item-chk").forEach((chk) => {
    chk.onchange = () => {
      const it = plan.items[Number(chk.dataset.midx)];
      if (it) it.selected = !!chk.checked;
      syncSelectedCount();
    };
  });
  document.getElementById("mig-disable-unmatched").onchange = syncSelectedCount;
  syncSelectedCount();
}

async function _runLoaderMigrationScan() {
  const st = state.loaderMigration;
  if (!st || !st.instanceId) return;
  const en = _isEn();
  const tLoader = document.getElementById("mig-target-loader").value;
  const tMc = document.getElementById("mig-target-mc").value;
  const scanBtn = document.getElementById("btn-mig-scan");
  const applyBtn = document.getElementById("btn-mig-apply");
  const listEl = document.getElementById("mig-items-list");
  document.getElementById("mig-summary-strip").classList.add("hidden");
  applyBtn.disabled = true;
  scanBtn.disabled = true;
  listEl.innerHTML = `<div class="empty-state"><h3>${en ? `Searching versions for ${escapeHtml(tLoader.toUpperCase())}...` : `Поиск версий под ${escapeHtml(tLoader.toUpperCase())}...`}</h3><p>${en ? "Checking Modrinth & CurseForge for all installed mods" : "Проверяем Modrinth и CurseForge для всех установленных модов"}</p></div>`;
  try {
    const plan = await api().plan_loader_migration(st.instanceId, tLoader, tMc);
    st.plan = plan;
    _renderMigrationPlan(plan);
  } catch (e) {
    listEl.innerHTML = `<div class="empty-state"><h3>${en ? "Search Error" : "Ошибка поиска"}</h3><p>${escapeHtml(e)}</p></div>`;
  } finally {
    scanBtn.disabled = false;
  }
}

window.openLoaderMigrationModal = async (preferredLoader = "", preferredMc = "", autoScan = false, instIdOverride = null) => {
  const instId = instIdOverride || state.detailInstanceId;
  const inst = state.instances.find((i) => i.id === instId);
  if (!inst) return;
  const en = _isEn();

  const curLoader = (inst.loader || "vanilla").toLowerCase();
  const defaultTarget =
    preferredLoader ||
    (curLoader === "fabric" ? "forge" : curLoader === "forge" ? "fabric" : "forge");

  const loaderSel = document.getElementById("mig-target-loader");
  if (loaderSel) loaderSel.value = defaultTarget;

  const mcSel = document.getElementById("mig-target-mc");
  if (mcSel) {
    const verIds = (state.mcVersions || []).map((v) => v.id);
    if (inst.mc_version && !verIds.includes(inst.mc_version)) verIds.unshift(inst.mc_version);
    mcSel.innerHTML = verIds.map((v) => `<option value="${escapeHtml(v)}">${escapeHtml(v)}</option>`).join("");
    mcSel.value = preferredMc || inst.mc_version || "";
  }

  document.getElementById("mig-sub").textContent = en
    ? `${inst.name} · currently ${curLoader.toUpperCase()} (${inst.mc_version})`
    : `${inst.name} · сейчас ${curLoader.toUpperCase()} (${inst.mc_version})`;
  document.getElementById("mig-summary-strip").classList.add("hidden");
  document.getElementById("mig-items-list").innerHTML = `<div class="empty-state"><h3>${en ? "Choose target loader and click «Find Mods»" : "Выберите новый загрузчик и нажмите «Найти моды»"}</h3><p>${en ? "The launcher will scan mods/ and find compatible versions" : "Лаунчер проверит каждый мод из папки mods/ и предложит совместимые версии"}</p></div>`;
  document.getElementById("mig-foot-status").textContent = "";
  document.getElementById("btn-mig-apply").disabled = true;

  state.loaderMigration = { instanceId: instId, plan: null };
  openModal("modal-migrate-loader");
  if (autoScan) {
    await _runLoaderMigrationScan();
  }
};

function bindLoaderMigrationUI() {
  const openBtnMods = document.getElementById("btn-detail-migrate-loader");
  if (openBtnMods) {
    openBtnMods.onclick = () => window.openLoaderMigrationModal("", "", true);
  }
  const openBtnSet = document.getElementById("btn-settings-migrate-loader");
  if (openBtnSet) {
    openBtnSet.onclick = () => {
      const targetL = document.getElementById("detail-edit-loader")?.value || "";
      const targetMc = document.getElementById("detail-edit-mc")?.value || "";
      const curInst = state.instances.find((i) => i.id === state.detailInstanceId);
      const pref = targetL && targetL !== "vanilla" && targetL !== curInst?.loader ? targetL : "";
      window.openLoaderMigrationModal(pref, targetMc, !!pref);
    };
  }
  const scanBtn = document.getElementById("btn-mig-scan");
  if (scanBtn) scanBtn.onclick = _runLoaderMigrationScan;

  const applyBtn = document.getElementById("btn-mig-apply");
  if (applyBtn) {
    applyBtn.onclick = async () => {
      const plan = state.loaderMigration?.plan;
      const instId = state.loaderMigration?.instanceId;
      if (!plan || !instId) return;
      const selected = (plan.items || []).filter((it) => it.status === "ready" && it.selected);
      const disableUnmatched = !!document.getElementById("mig-disable-unmatched")?.checked;
      applyBtn.disabled = true;
      try {
        const res = await api().apply_loader_migration(
          instId,
          plan.target_loader,
          plan.target_mc,
          selected,
          plan.items || [],
          disableUnmatched
        );
        if (res?.cancelled) {
          showToast(_isEn() ? "Migration cancelled" : "Перенос прерван", "info");
          return;
        }
        state.instances = await api().list_instances();
        renderInstances();
        renderTargetInstanceSelect();
        if (state.detailInstanceId === instId) {
          const updInst = state.instances.find((i) => i.id === instId);
          if (updInst) {
            document.getElementById("detail-inst-badge").textContent = (updInst.loader || "vanilla").toUpperCase();
            document.getElementById("detail-inst-meta").textContent = `${updInst.mc_version} · ${(updInst.loader || "vanilla").toUpperCase()}`;
            const dl = document.getElementById("detail-edit-loader");
            if (dl) dl.value = updInst.loader || "vanilla";
            refreshDetailLoaderVersions(updInst.loader_version || "");
          }
          state.detailMods = res.mods || (await api().list_installed_mods(instId));
          renderDetailMods();
        }
        closeModal("modal-migrate-loader");
        const en = _isEn();
        const disNote = res.disabled_count ? (en ? `, disabled incompatible: ${res.disabled_count}` : `, отключено несовместимых: ${res.disabled_count}`) : "";
        const depNote = res.deps_installed?.length ? (en ? `, +deps: ${res.deps_installed.length}` : `, +зависимости: ${res.deps_installed.length}`) : "";
        showToast(en ? `Mods migrated: ${res.migrated_count}${disNote}${depNote}` : `Перенесено модов: ${res.migrated_count}${disNote}${depNote}`, "success");
      } catch (e) {
        showToast(String(e), "error");
      } finally {
        applyBtn.disabled = false;
      }
    };
  }

  const promptSkip = document.getElementById("btn-mig-prompt-skip");
  if (promptSkip) {
    promptSkip.onclick = () => {
      state._pendingMigPrompt = null;
      closeModal("modal-migrate-prompt");
    };
  }
  const promptGo = document.getElementById("btn-mig-prompt-go");
  if (promptGo) {
    promptGo.onclick = () => {
      const pending = state._pendingMigPrompt;
      state._pendingMigPrompt = null;
      closeModal("modal-migrate-prompt");
      if (pending) {
        window.openLoaderMigrationModal(pending.toLoader, pending.mcVer, true, pending.instanceId);
      }
    };
  }
}

// ---- Mod Health Check, Instance Snapshots & RAM Diagnostic ----

function renderDetailRamHint(ramMb, modsCount) {
  const el = document.getElementById("detail-ram-hint");
  if (!el) return;
  const en = _isEn();
  const sysRam = state.systemRamMb || 16384;
  const mods = Number(modsCount) || 0;
  let msg = "";
  let recRam = 0;

  if (mods >= 75 && ramMb < 4096) {
    recRam = Math.min(6144, Math.max(4096, Math.floor((sysRam * 0.5) / 512) * 512));
    msg = en ? `For ${mods} mods, 4–6 GB RAM is recommended` : `Для сборки из ${mods} модов желательно от 4–6 GB RAM`;
  } else if (mods >= 160 && ramMb < 6144 && sysRam >= 12288) {
    recRam = 6144;
    msg = en ? `Large modpack (${mods} mods): ~6144 MB RAM recommended` : `Крупная сборка (${mods} модов): рекомендуется ~6144 MB RAM`;
  } else if (sysRam > 0 && ramMb > sysRam * 0.65) {
    recRam = Math.max(2048, Math.floor((sysRam * 0.5) / 512) * 512);
    msg = en ? `>65% of system RAM allocated (${sysRam} MB) — stutters possible` : `Выделено >65% всей ОЗУ ПК (${sysRam} MB) — возможны фризы`;
  }

  if (!msg) {
    el.classList.add("hidden");
    el.innerHTML = "";
    return;
  }
  el.classList.remove("hidden");
  el.innerHTML = `<span>${escapeHtml(msg)}</span><button type="button" class="btn btn-glass btn-sm" id="btn-ram-apply-rec">${en ? `Set ${recRam} MB` : `Поставить ${recRam} MB`}</button>`;
  const applyRecBtn = document.getElementById("btn-ram-apply-rec");
  if (applyRecBtn) {
    applyRecBtn.onclick = (ev) => {
      ev.preventDefault();
      const rng = document.getElementById("detail-edit-ram");
      if (rng) {
        rng.value = String(recRam);
        document.getElementById("detail-ram-val").textContent = `${recRam} MB`;
        _syncRangeFill(rng);
        renderDetailRamHint(recRam, modsCount);
      }
    };
  }
}

async function _refreshSnapshotsModalList() {
  const instId = state.detailInstanceId;
  const box = document.getElementById("snap-list");
  if (!instId || !box) return;
  const en = _isEn();
  box.innerHTML = `<div class="muted">${en ? "Loading..." : "Загрузка..."}</div>`;
  try {
    const items = await api().list_instance_snapshots(instId);
    window.librarySnapshots?.(box,instId,items);
    if (!items.length) {
      box.innerHTML = `<div class="empty-state"><h3>${en ? "No snapshots yet" : "Снапшотов пока нет"}</h3><p>${en ? "Create a snapshot before installing new mods or changing loaders." : "Создайте снимок перед установкой новых модов или сменой загрузчика."}</p></div>`;
      return;
    }
    box.innerHTML = items
      .map(
        (s) => `
      <div class="mig-row">
        <div class="mig-left">
          <div class="mig-meta">
            <div class="mig-name">${escapeHtml(s.label)}</div>
            <div class="mig-sub">${escapeHtml((s.loader || "").toUpperCase())} ${escapeHtml(s.mc_version)} · ${s.mods_count} ${en ? "mods" : "модов"} · ${formatBytes(s.size_bytes)} · ${new Date(s.created_at * 1000).toLocaleString()}</div>
          </div>
        </div>
        <div class="header-actions" style="gap:6px">
          <button type="button" class="btn btn-primary btn-sm" onclick="window.restoreInstSnapshot('${escapeHtml(s.filename)}')">${en ? "Restore" : "Восстановить"}</button>
          <button type="button" class="btn btn-danger btn-sm" onclick="window.deleteInstSnapshot('${escapeHtml(s.filename)}')">✕</button>
        </div>
      </div>`
      )
      .join("");
  } catch (e) {
    box.innerHTML = `<div class="muted">${escapeHtml(e)}</div>`;
  }
}

window.restoreInstSnapshot = async (filename) => {
  const instId = state.detailInstanceId;
  if (!instId) return;
  try {
    const upd = await api().restore_instance_snapshot(instId, filename);
    state.instances = await api().list_instances();
    renderInstances();
    renderTargetInstanceSelect();
    if (upd) {
      document.getElementById("detail-inst-badge").textContent = (upd.loader || "vanilla").toUpperCase();
      document.getElementById("detail-inst-meta").textContent = `Minecraft ${upd.mc_version}`;
    }
    await refreshDetailMods();
    closeModal("modal-inst-snapshots");
    showToast(_isEn() ? "Instance restored from snapshot" : "Сборка восстановлена из снапшота", "success");
  } catch (e) {
    showToast(String(e), "error");
  }
};

window.deleteInstSnapshot = async (filename) => {
  const instId = state.detailInstanceId;
  if (!instId) return;
  await api().delete_instance_snapshot(instId, filename);
  await _refreshSnapshotsModalList();
};

function bindInstanceToolsUI() {
  const healthBtn = document.getElementById("btn-check-mod-health");
  if (healthBtn) {
    healthBtn.onclick = async () => {
      const instId = state.detailInstanceId;
      if (!instId) return;
      const en = _isEn();
      const sumEl = document.getElementById("mh-summary");
      const bodyEl = document.getElementById("mh-body");
      const instBtn = document.getElementById("btn-mh-install-missing");
      const footEl = document.getElementById("mh-foot-status");
      sumEl.classList.add("hidden");
      instBtn.classList.add("hidden");
      footEl.textContent = "";
      bodyEl.innerHTML = `<div class="empty-state"><h3>${en ? "Scanning .jar files..." : "Проверка .jar файлов..."}</h3></div>`;
      openModal("modal-mod-health");

      try {
        const rep = await api().check_instance_mod_health(instId);
        state._lastModHealth = rep;
        const dupCnt = (rep.duplicates || []).length;
        const misCnt = (rep.missing || []).length;
        const ldrCnt = (rep.loader_mismatch || []).length;

        sumEl.classList.remove("hidden");
        sumEl.innerHTML = `
          <span class="mig-status-pill compatible">${en ? `Scanned .jar: ${rep.total_jars}` : `Проверено .jar: ${rep.total_jars}`}</span>
          <span class="mig-status-pill ${misCnt ? "missing" : "ready"}">${en ? `Missing deps: ${misCnt}` : `Не хватает зависимостей: ${misCnt}`}</span>
          <span class="mig-status-pill ${dupCnt ? "missing" : "ready"}">${en ? `Duplicates: ${dupCnt}` : `Дубликаты: ${dupCnt}`}</span>
          <span class="mig-status-pill ${ldrCnt ? "missing" : "ready"}">${en ? `Wrong loader: ${ldrCnt}` : `Другой лоадер: ${ldrCnt}`}</span>`;

        if (!dupCnt && !misCnt && !ldrCnt) {
          bodyEl.innerHTML = `<div class="empty-state"><h3>${en ? "No conflicts or missing libraries found" : "Конфликтов и недостающих библиотек не найдено"}</h3><p>${en ? `All ${rep.total_jars} active mods look compatible.` : `Все ${rep.total_jars} активных модов выглядят совместимыми.`}</p></div>`;
          return;
        }

        const sections = [];
        for (const dep of rep.missing || []) {
          sections.push(`
            <div class="mig-row is-missing" style="opacity:1">
              <div class="mig-left">
                <div class="mig-meta">
                  <div class="mig-name">${en ? `Missing mod: ${escapeHtml(dep.dep_id)}` : `Не найден мод: ${escapeHtml(dep.dep_id)}`}</div>
                  <div class="mig-sub">${en ? "Required by:" : "Требуется для:"} ${escapeHtml((dep.required_by || []).join(", "))}</div>
                </div>
              </div>
              <span class="mig-status-pill missing">${en ? "Dependency" : "Зависимость"}</span>
            </div>`);
        }
        for (const d of rep.duplicates || []) {
          sections.push(`
            <div class="mig-row is-missing" style="opacity:1">
              <div class="mig-left">
                <div class="mig-meta">
                  <div class="mig-name">${en ? `Duplicate ID: ${escapeHtml(d.mod_id)}` : `Дубликат ID: ${escapeHtml(d.mod_id)}`}</div>
                  <div class="mig-sub">${escapeHtml((d.files || []).join(" · "))}</div>
                </div>
              </div>
              <span class="mig-status-pill missing">${en ? "Duplicate" : "Дубликат"}</span>
            </div>`);
        }
        for (const lm of rep.loader_mismatch || []) {
          sections.push(`
            <div class="mig-row is-missing" style="opacity:1">
              <div class="mig-left">
                <div class="mig-meta">
                  <div class="mig-name">${escapeHtml(lm.name)} (${escapeHtml(lm.filename)})</div>
                  <div class="mig-sub">${en ? `Mod targets ${escapeHtml((lm.jar_loaders || []).join("/"))}, instance uses ${escapeHtml(lm.expected_loader)}` : `Мод для ${escapeHtml((lm.jar_loaders || []).join("/"))}, а сборка на ${escapeHtml(lm.expected_loader)}`}</div>
                </div>
              </div>
              <span class="mig-status-pill missing">${en ? "Conflict" : "Конфликт"}</span>
            </div>`);
        }
        bodyEl.innerHTML = sections.join("");

        if (misCnt > 0) {
          instBtn.classList.remove("hidden");
          instBtn.onclick = async () => {
            instBtn.disabled = true;
            try {
              const ids = (rep.missing || []).map((x) => x.dep_id);
              const res = await api().install_missing_dependencies(instId, ids);
              await refreshDetailMods();
              const okNote = res.installed?.length ? `${en ? "Installed:" : "Установлено:"} ${res.installed.join(", ")}` : "";
              const failNote = res.failed?.length ? `${en ? "Not found automatically:" : "Не найдено автоматически:"} ${res.failed.join(", ")}` : "";
              showToast([okNote, failNote].filter(Boolean).join(" · ") || (en ? "Done" : "Готово"), res.installed?.length ? "success" : "info");
              healthBtn.click();
            } catch (err) {
              showToast(String(err), "error");
            } finally {
              instBtn.disabled = false;
            }
          };
        }
      } catch (e) {
        bodyEl.innerHTML = `<div class="empty-state"><h3>${en ? "Check Error" : "Ошибка проверки"}</h3><p>${escapeHtml(e)}</p></div>`;
      }
    };
  }

  const snapBtn = document.getElementById("btn-open-snapshots");
  if (snapBtn) {
    snapBtn.onclick = async () => {
      if (!state.detailInstanceId) return;
      document.getElementById("snap-label-input").value = "";
      openModal("modal-inst-snapshots");
      await _refreshSnapshotsModalList();
    };
  }
  const createSnapBtn = document.getElementById("btn-snap-create");
  if (createSnapBtn) {
    createSnapBtn.onclick = async () => {
      const instId = state.detailInstanceId;
      if (!instId) return;
      createSnapBtn.disabled = true;
      try {
        const lbl = document.getElementById("snap-label-input").value.trim();
        await api().create_instance_snapshot(instId, lbl);
        document.getElementById("snap-label-input").value = "";
        await _refreshSnapshotsModalList();
        showToast(_isEn() ? "Instance snapshot created" : "Снапшот сборки создан", "success");
      } catch (e) {
        showToast(String(e), "error");
      } finally {
        createSnapBtn.disabled = false;
      }
    };
  }
}
