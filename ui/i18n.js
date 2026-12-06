/**
 * NovaPrism Launcher Lightweight Bilingual Localization (RU / EN)
 * Auto-selects based on Windows system UI language or user override.
 */
(function () {
  "use strict";

  const RU_TO_EN = {
    // Sidebar & Window
    "Сборки": "Instances",
    "Пресеты сборок": "Mod Presets",
    "Моды и Пакеты": "Mods & Packs",
    "Карты аккаунтов": "Account Cards",
    "Консоль": "Console",
    "Настройки": "Settings",
    "Нет аккаунта": "No Account",
    "Нажмите для входа": "Click to sign in",
    "Добавить профиль": "Add profile",
    "Переключить аккаунт": "Switch account",
    "Свернуть": "Minimize",
    "Развернуть": "Maximize",
    "Восстановить": "Restore",
    "Закрыть": "Close",
    "Проверить обновления на GitHub": "Check for GitHub updates",
    "Проверка...": "Checking...",
    "Обновление NovaPrism": "NovaPrism Update",
    "Проверка релизов GitHub": "Checking GitHub Releases",
    "Текущая версия": "Current Version",
    "На GitHub": "On GitHub",
    "Скачивание обновления...": "Downloading update...",
    "Открыть на GitHub": "Open on GitHub",
    "Проверить снова": "Check Again",
    "Проверить": "Recheck",
    "Обновить с GitHub": "Force Update (GitHub)",
    "Позже": "Later",
    "Обновить и перезапустить": "Update & Restart",
    "Обновить сейчас": "Update Now",
    "Перезапустить сборку": "Restart instance",
    "Экстренно закрыть игру": "Force close game",
    "Рестарт": "Restart",
    "Закрыть": "Close",
    "Прервать": "Cancel",
    "Прервать операцию": "Cancel operation",
    "Доступна новая версия": "A new version is available",
    "У вас установлена последняя версия": "You are running the latest version",

    // Instances View
    "Мои сборки": "My Instances",
    "Управляйте версиями, модлоадерами и модами в изолированных профилях": "Manage versions, mod loaders, and mods in isolated profiles",
    "Импорт Prism": "Import Prism",
    "Импорт из Prism Launcher": "Import from Prism Launcher",
    "Создать сборку": "Create Instance",
    "Поиск по сборкам...": "Search instances...",
    "Все": "All",
    "Недавняя сборка": "Recent Instance",
    "Готово к запуску": "Ready to Play",
    "Моды и настройки": "Mods & Settings",
    "Играть": "Play",
    "Стоп": "Stop",
    "Остановить": "Stop",
    "Моды": "Mods",
    "Настройки сборки": "Instance Settings",
    "Сменить баннер (Фото / GIF / Видео)": "Change Banner (Photo / GIF / Video)",
    "Создайте свою первую сборку": "Create your first instance",
    "Ничего не найдено": "Nothing found",
    "Нажмите «Создать сборку», импортируйте .mrpack или перенесите сборки из Prism Launcher.": "Click «Create Instance», import a .mrpack, or import from Prism Launcher.",

    // Presets View
    "Умные пресеты сборок": "Smart Mod Presets",
    "Добавляйте любые моды в пресет — лаунчер сам подберёт совместимую версию Minecraft, Fabric/NeoForge/Forge и версии модов": "Add mods to a preset — NovaPrism automatically resolves compatible Minecraft versions, mod loaders, and mod files",
    "Новый пресет": "New Preset",
    "Нет пресетов": "No Presets",
    "Создайте пресет и добавьте любимые моды — лаунчер сам подберёт версию игры и модлоадер.": "Create a preset and add favorite mods — the launcher will resolve MC version & loader.",
    "Подобрать и собрать": "Resolve & Build",
    "Автоподбор версии и модлоадера": "Auto-resolve MC version & loader",

    // Mods Browser View
    "Каталог модов и паков": "Mods & Content Browser",
    "Modrinth & CurseForge с фильтрами, автоустановкой зависимостей и автообновлением": "Modrinth & CurseForge with unified search, auto-dependencies, and updates",
    "Сборка:": "Target:",
    "В пресет:": "Preset:",
    "Показать из пресета": "Show from preset",
    "В пресете": "In preset",
    "Найти Sodium, Iris, JEI, Create, Distant Horizons...": "Search Sodium, Iris, JEI, Create, Distant Horizons...",
    "Найти": "Search",
    "Источник": "Source",
    "Тип": "Type",
    "Моды": "Mods",
    "Модпаки": "Modpacks",
    "Ресурспаки": "Resource Packs",
    "Шейдеры": "Shaders",
    "Версия MC": "MC Version",
    "Любая": "Any",
    "Лоадер": "Loader",
    "Любой": "Any",
    "Категория": "Category",
    "Все категории": "All Categories",
    "Среда": "Environment",
    "Сортировка": "Sort",
    "По скачиваниям": "Downloads",
    "По релевантности": "Relevance",
    "Недавно обновлённые": "Recently Updated",
    "Новые": "Newest",
    "← Назад": "← Prev",
    "Вперёд →": "Next →",
    "Установить": "Install",
    "Установлено": "Installed",
    "Версия": "Version",
    "Удалить из сборки": "Remove from Instance",
    "Установить в сборку": "Install to Instance",
    "Сменить версию": "Switch Version",
    "+ В пресет": "+ To Preset",
    "+ Пресет": "+ Preset",
    "Поиск модов...": "Searching mods...",
    "Запрашиваем Modrinth и CurseForge": "Querying Modrinth and CurseForge",
    "Откуда скачать?": "Choose Download Source",
    "Мод доступен сразу на двух площадках": "Available on multiple platforms",
    "Выберите площадку для скачивания:": "Choose platform to download from:",
    "Скачать": "Download",

    // Accounts View
    "Карты аккаунтов": "Account Cards",
    "Официальные аккаунты Microsoft и мгновенные Offline-профили без привязки к Microsoft": "Official Microsoft accounts and instant standalone Offline profiles",
    "+ Offline аккаунт": "+ Offline Account",
    "+ Войти в Microsoft": "+ Sign in with Microsoft",
    "Пока нет карт аккаунтов": "No account cards yet",
    "Добавьте Offline-профиль в 1 клик (без Microsoft) или войдите через официальный Microsoft аккаунт.": "Create an Offline profile in 1 click or sign in with an official Microsoft account.",
    "Активен": "Active",
    "Выбрать": "Select",
    "Обновить токен": "Refresh Token",
    "В Mojang": "To Mojang",
    "В Mojang Slim": "To Mojang Slim",
    "Скин (PNG)": "Skin (PNG)",
    "Удалить": "Delete",
    "Новый Offline аккаунт": "New Offline Account",
    "Работает полностью автономно — привязка к Microsoft не требуется.": "Works completely offline — no Microsoft account needed.",
    "Игровой никнейм (2–24 символа, латиница/цифры/_)": "Username (2–24 chars, letters/digits/_)",
    "Оформление карты аккаунта": "Card Theme",
    "Создать карту": "Create Card",

    // Console View
    "Консоль игры": "Game Console",
    "Потоковые логи запуска, ошибки модов и управление активными процессами": "Live game logs, crash diagnostics, and active process controls",
    "Все сообщения": "All Logs",
    "WARN и выше": "WARN+",
    "Только ERROR": "ERROR Only",
    "Анализ краша": "Analyze Crash",
    "Копировать": "Copy",
    "Очистить": "Clear",
    "Остановить игру": "Stop Game",

    // Settings View
    "Настройки и кастомизация": "Settings & Customization",
    "Полная настройка внешнего вида, обоев, стекла, шрифтов, JVM и API": "Full appearance, wallpapers, glassmorphism, fonts, JVM, and integrations",
    "Сбросить тему": "Reset Theme",
    "Сохранить настройки": "Save Settings",
    "Цвета и фон лаунчера": "Colors & Background",
    "Быстрые пресеты стиля": "Quick Style Presets",
    "Акцентный цвет": "Accent Color",
    "Готовые палитры или свой градиент": "Built-in palettes or custom gradient",
    "Свой градиент акцента": "Custom Accent Gradient",
    "Любые два цвета для кнопок и свечения": "Pick any two colors for buttons & glow",
    "Базовая палитра фона": "Base Background Theme",
    "Оттенок тёмного пространства": "Dark backdrop tone",
    "Obsidian (стандарт)": "Obsidian (Default)",
    "AMOLED Чёрный": "AMOLED Black",
    "Режим фона": "Background Mode",
    "Неоновые сферы, чистый цвет или свои обои/видео": "Neon orbs, solid backdrop, or custom image/video wallpaper",
    "Неоновые сферы": "Neon Orbs",
    "Чистый фон": "Solid Color",
    "Своя картинка / GIF": "Custom Image / GIF",
    "Своё видео (MP4/WebM)": "Custom Video (MP4/WebM)",
    "Загрузить обои / GIF / Видео": "Upload Image / GIF / Video",
    "Убрать обои": "Clear Wallpaper",
    "Адаптивные цвета под фон": "Adaptive Wallpaper Palette",
    "Кнопки и акценты подстраиваются под обои и видео с сохранением контраста": "Automatically adapts UI accents from your wallpaper with high contrast",
    "Стекло, форма и макет": "Glass, Shape & Layout",
    "Эффект матового стекла (Blur)": "Frosted Glass Effect (Blur)",
    "Полупрозрачные панели с размытием фона": "Translucent panels with backdrop blur",
    "Шрифт интерфейса": "UI Font",
    "Современный (Segoe / Inter)": "Modern (Segoe / Inter)",
    "Мягкий (Comfort / Rounded)": "Soft (Rounded)",
    "Технический (JetBrains Mono)": "Technical (JetBrains Mono)",
    "Компактное боковое меню": "Compact Sidebar",
    "Узкая панель только с иконками": "Narrow icon-only navigation rail",
    "Плавные анимации": "Smooth Animations",
    "Переходы, блики и движение сфер": "Transitions, ambient glows, and splash intro",
    "Показывать Snapshots": "Show Snapshots",
    "Отображать тестовые версии Minecraft при создании сборки": "Include snapshot builds in Minecraft version lists",
    "Java и производительность": "Java & Performance",
    "Рекомендуется 4–8 GB для сборок с модами": "4–8 GB recommended for modded instances",
    "Режим Java Runtime": "Java Runtime Mode",
    "Автоматическая загрузка нужной Java (8/17/21) или свой путь": "Auto-download required Java (8/17/21) or custom path",
    "Авто (рекомендуется)": "Auto (Recommended)",
    "Свой javaw.exe / java.exe": "Custom javaw.exe / java.exe",
    "Обзор": "Browse",
    "Пресеты оптимизации JVM (GC)": "JVM Optimization Presets (GC)",
    "Аргументы JVM по умолчанию": "Default JVM Arguments",
    "Установленные Java Runtimes": "Installed Java Runtimes",
    "Обновить список": "Refresh List",
    "Моды и автообновления": "Mods & Auto-Updates",
    "Автообновление модов перед запуском": "Auto-update mods before launch",
    "Автоперевод параметров модов на русский": "Auto-translate mod config parameters to Russian",
    "Автоматически переводить названия разделов, параметров и описания в редакторе конфигов": "Automatically translate section names, parameter labels, and descriptions in the mod config editor",
    "Проверять и обновлять моды с Modrinth и CurseForge перед стартом": "Check and update Modrinth/CurseForge mods before launching",
    "Автобэкап миров перед обновлением модов": "Auto-backup worlds before updating mods",
    "Создавать ZIP-копии миров перед массовым обновлением модов": "Create ZIP world backups before bulk mod updates",
    "Сворачивать/закрывать окно при запуске": "Minimize/hide window on game launch",
    "Освобождает ресурсы пока открыт Minecraft": "Saves resources while Minecraft is running",
    "CurseForge API Key (опционально)": "CurseForge API Key (optional)",
    "По умолчанию используется встроенный шлюз api.curse.tools; свой ключ нужен только при желании прямого доступа": "Uses built-in api.curse.tools gateway by default",
    "Оставьте пустым для работы из коробки": "Leave empty to work out of the box",
    "Окно игры, интеграции и авторство": "Window, Language & Credits",
    "Язык интерфейса": "Interface Language",
    "Автоопределение по языку Windows (Русский / English)": "Auto-detect from Windows UI language (Russian / English)",
    "Авто (как в системе)": "Auto (System)",
    "Русский": "Русский",
    "English": "English",
    "Сворачивать в трей при закрытии": "Minimize to tray on close",
    "Нажатие на крестик прячет окно в системный трей для быстрого запуска сборок": "Clicking X hides the launcher to system tray for quick access",
    "Показывать текущую сборку и время игры в вашем профиле Discord": "Show active instance & playtime in your Discord profile",
    "Разрешение окна Minecraft": "Minecraft Window Resolution",
    "Разрешение окна": "Window Resolution",
    "Создатель:": "Creator:",

    // New Instance Defaults
    "Пресет настроек новых сборок": "New Instance Defaults Preset",
    "Общие параметры для всех новых сборок и модпаков": "Default settings applied automatically to all new instances and modpacks",
    "Разрешение окна игры": "Game Window Resolution",
    "Модлоадер по умолчанию": "Default Mod Loader",
    "Цвет карточки по умолчанию": "Default Card Cover",
    "Иконка новой сборки": "Default Instance Icon",
    "Включать автопроверку обновлений в новых сборках": "Enable auto-update checks on newly created instances",
    "Пресет сохраняется автоматически при изменении и действует на все новые сборки": "Preset auto-saves as you edit and applies to all new instances",
    "Применить к уже созданным сборкам": "Apply to Existing Instances",
    "Применить ко всем уже созданным": "Apply to All Existing",
    "Взять настройки из сборки": "Import from Instance",
    "Сборка и RAM": "Instance & RAM",
    "Графика и прорисовка": "Graphics & Render",
    "Клавиши, мышь и звук": "Keys, Mouse & Sound",
    "Записывать options.txt": "Write options.txt",
    "Дистанция симуляции:": "Simulation Distance:",
    "Быстрая": "Fast",
    "Детальная": "Fancy",
    "Мягкое освещение": "Smooth Lighting",
    "Тени сущностей": "Entity Shadows",
    "Покачивание камеры": "View Bobbing",
    "Полный экран": "Fullscreen",
    "Привязка клавиш (кликните и нажмите клавишу)": "Keybinds (click and press a key)",
    "Автопрыжок": "Auto-Jump",
    "Залипание бега": "Toggle Sprint",
    "Залипание приседа": "Toggle Sneak",
    "Язык в Minecraft": "Minecraft Language",
    "Пресет настроек:": "Default Preset:",
    "Настроить": "Configure",
    "Общие": "Global",
    "Лёгкий": "Lite",
    "Свои": "Custom",
    "⚙ Настроить": "⚙ Configure",
    "Настройка мода": "Mod Configuration",
    "Поиск настройки...": "Filter settings...",
    "Конструктор": "Visual",
    "Код": "Raw",

    // Modals & Detail Tabs
    "Новая сборка Minecraft": "New Minecraft Instance",
    "Название сборки": "Instance Name",
    "Например: Better Fabric 1.21": "Example: Better Fabric 1.21",
    "Версия Minecraft": "Minecraft Version",
    "Модлоадер": "Mod Loader",
    "Vanilla (без модов)": "Vanilla (No Mods)",
    "Версия модлоадера": "Loader Version",
    "Последняя стабильная": "Latest Stable",
    "Иконка сборки": "Instance Icon",
    "Цвет обложки карточки": "Card Cover Gradient",
    "Отмена": "Cancel",
    "Создать": "Create",

    "Миры": "Worlds",
    "Серверы": "Servers",
    "Ресурсы и Шейдеры": "Packs & Shaders",
    "Скриншоты": "Screenshots",
    "Параметры": "Settings",
    "Установленные моды": "Installed Mods",
    "Фильтр установленных модов...": "Filter installed mods...",
    "+ Скачать моды": "+ Browse Mods",
    "Проверить обновления": "Check Updates",
    "Обновить все": "Update All",
    "Quick Play прямо в мир и управление ZIP-бэкапами": "Quick Play into worlds and manage ZIP backups",
    "Обновить": "Refresh",
    "Сохранённые бэкапы миров": "Saved World Backups",
    "Список серверов из servers.dat с живым онлайном и пингом": "Servers from servers.dat with live online count & ping",
    "Пинговать заново": "Re-ping",
    "Шейдеры": "Shaders",
    "Открыть папку": "Open Folder",
    "+ Скачать из каталога": "+ Download from Browser",
    "Нажмите на скриншот для просмотра, копирования или установки фоном карточки": "Click any screenshot to view, copy, or set as instance banner",
    "Название": "Name",
    "Загрузить картинку (PNG/JPG/SVG)": "Upload Image (PNG/JPG/SVG)",
    "Кастомный баннер (Фото / GIF / Видео MP4, WebM)": "Custom Banner (Photo / GIF / MP4, WebM Video)",
    "Загрузить баннер": "Upload Banner",
    "Сбросить": "Reset",
    "Цвет обложки карточки (если нет баннера)": "Card Cover Color (if no banner)",
    "Дополнительные аргументы JVM": "Extra JVM Arguments",
    "Оставьте пустым для общих настроек": "Leave empty to use global JVM settings",
    "Автообновление модов для этой сборки": "Auto-update mods for this instance",
    "Разрешить обновление модов перед запуском": "Allow updating mods before launch",
    "Открыть .minecraft": "Open .minecraft",
    "Открыть mods": "Open mods",
    "Экспорт .mrpack": "Export .mrpack",
    "Сохранить как пресет": "Save as Preset",
    "Клонировать": "Clone",
    "Удалить сборку": "Delete Instance",
    "Сохранить": "Save",
    "Скриншот": "Screenshot",
    "Копировать в буфер": "Copy to Clipboard",
    "Сделать баннером сборки": "Set as Instance Banner",
    "Настройки сохранены": "Settings saved",
    "Офлайн": "Offline",
    "Подключиться": "Join",
    "+ Бэкап": "+ Backup",
    "Восстановить": "Restore",
    "⇄ Сменить загрузчик": "⇄ Switch Loader",
    "⇄ Перенести моды на другой загрузчик": "⇄ Migrate Mods to Another Loader",
    "Перенос сборки на другой загрузчик": "Migrate Instance to Another Loader",
    "Новый загрузчик": "Target Loader",
    "Найти моды": "Find Mods",
    "Отключать несовместимые (.disabled)": "Disable incompatible (.disabled)",
    "Перенести выбранные моды": "Migrate Selected Mods",
    "Загрузчик изменён": "Loader Changed",
    "Оставить без переноса": "Keep Without Migrating",
    "Перенести моды": "Migrate Mods",
    "Зависимости": "Dependencies",
    "Снапшоты": "Snapshots",
    "Зависимости и конфликты модов": "Mod Dependencies & Conflicts",
    "Докачать недостающие": "Install Missing",
    "Снапшоты сборки": "Instance Snapshots",
    "+ Создать снимок": "+ Create Snapshot",
    "Восстановить": "Restore",
  };

  const _origText = new WeakMap();
  window.__novaLang = "ru";
  let _translating = false;
  let _obsRaf = 0;

  function translateText(ru, lang) {
    if (lang === "ru") return ru;
    const trimmed = ru.trim();
    if (!trimmed) return ru;
    const en = RU_TO_EN[trimmed];
    if (!en) return ru;
    return ru.replace(trimmed, en);
  }

  window.tr = function tr(ruText) {
    return translateText(String(ruText || ""), window.__novaLang || "ru");
  };

  window.applyI18n = function applyI18n(lang) {
    const eff = lang === "en" ? "en" : "ru";
    window.__novaLang = eff;
    document.documentElement.lang = eff;
    _translating = true;
    try {
      const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
        acceptNode(node) {
          const p = node.parentElement;
          if (!p) return NodeFilter.FILTER_REJECT;
          if (p.closest("#console-output, #splash-intro, script, style")) return NodeFilter.FILTER_REJECT;
          if (!node.nodeValue || !node.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
          return NodeFilter.FILTER_ACCEPT;
        },
      });

      const nodes = [];
      let cur;
      while ((cur = walker.nextNode())) nodes.push(cur);

      for (const tn of nodes) {
        if (!_origText.has(tn)) {
          _origText.set(tn, tn.nodeValue);
        }
        const orig = _origText.get(tn);
        const next = translateText(orig, eff);
        if (tn.nodeValue !== next) tn.nodeValue = next;
      }

      document.querySelectorAll("[placeholder], [title]").forEach((el) => {
        if (el.hasAttribute("placeholder")) {
          if (!el.dataset.ruPh) el.dataset.ruPh = el.getAttribute("placeholder");
          el.setAttribute("placeholder", translateText(el.dataset.ruPh, eff));
        }
        if (el.hasAttribute("title")) {
          if (!el.dataset.ruTitle) el.dataset.ruTitle = el.getAttribute("title");
          el.setAttribute("title", translateText(el.dataset.ruTitle, eff));
        }
      });
    } finally {
      _translating = false;
    }
  };

  if (typeof MutationObserver !== "undefined" && document.body) {
    const obs = new MutationObserver(() => {
      if (_translating || window.__novaLang !== "en" || _obsRaf) return;
      _obsRaf = requestAnimationFrame(() => {
        _obsRaf = 0;
        if (window.__novaLang === "en") window.applyI18n("en");
      });
    });
    obs.observe(document.body, { childList: true, subtree: true });
  }
})();
