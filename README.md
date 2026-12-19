<div align="center">
  <img src="ui/assets/novaprism.svg" alt="NovaPrism Logo" width="88" height="88" />
  <h1>NovaPrism Launcher</h1>
  <p>
    <strong>Лаунчер Minecraft для Windows на базе Edge WebView2.</strong><br/>
    <em>Minecraft launcher for Windows built on Edge WebView2.</em>
  </p>

  <p>
    <img src="https://img.shields.io/badge/version-1.2.0-38bdf8?style=for-the-badge" alt="Version 1.2.0" />
    <img src="https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-6ee7b7?style=for-the-badge&logo=windows" alt="Windows x64" />
    <img src="https://img.shields.io/badge/i18n-RU%20%7C%20EN-38bdf8?style=for-the-badge" alt="RU / EN" />
    <img src="https://img.shields.io/badge/license-MIT-93a3bc?style=for-the-badge" alt="MIT License" />
  </p>

  <p>
    <a href="https://leshanchiks.github.io/NovaPrism-Launcher/"><strong>Сайт</strong></a> ·
    <a href="https://github.com/Leshanchiks/NovaPrism-Launcher/releases/latest"><strong>Скачать (Releases)</strong></a> ·
    <a href="#русский"><strong>Русский</strong></a> ·
    <a href="#english"><strong>English</strong></a>
  </p>
</div>

<p align="center">
  <img src="docs/screenshots/launcher_center.png" alt="NovaPrism 1.2.0 · Центр управления / Control Center" width="95%" />
</p>

---

## Русский

**NovaPrism Launcher** — лаунчер Minecraft для Windows x64 (`pywebview` + `minecraft-launcher-lib`) от **Levas_Ananas**.

### Новое в 1.2.0

- **Центр управления** показывает время в игре за неделю, состояние модов и различия между сборками. В разделе «Миры» можно скопировать мир в другую сборку или вернуть его из корзины.
- **Ctrl + K** открывает поиск по сборкам, модам, мирам, серверам и настройкам. Здесь же доступны галерея, экспорт карточки в PNG и списка модов в Markdown, импорт и QR-коды для прямых ссылок Modrinth.
- **Снимки и восстановление** позволяют сравнить список модов с сохранённым состоянием. Включи автоснимки через Ctrl + K, чтобы хранить до трёх автоматических точек на сборку. Миры сохраняются отдельно.
- **Производительность и запуски** показывают график памяти процесса Java и историю сессий. Разница пиков между запусками с одним изменённым модом помогает выбрать, что проверить дальше.

### Основные возможности

- **Сборки и лоадеры** — Vanilla, Fabric, Forge, NeoForge и Quilt. В параметрах сборки можно менять версию Minecraft и версию загрузчика. Импорт `.mrpack` и сборок из Prism Launcher (с подтягиванием метаданных, иконок и ссылок на моды).
- **Каталог Modrinth и CurseForge** — поиск модов, модпаков, шейдеров, ресурспаков и миров, фильтр `Client` / `Server`, установка зависимостей, отметка уже установленных позиций, смена версии и переход на страницу проекта.
- **Визуальный редактор конфигов модов** — настройка модов прямо в лаунчере вместо ручной правки файлов: переключатели, ползунки с диапазонами, кнопки выбора, подбор биомов из сборки и автоперевод параметров на русский.
- **Перенос загрузчика, зависимости и снапшоты** — подбор и перенос установленных модов на другой модлоадер, проверка дубликатов и недостающих библиотек по `.jar`, снимки сборки (`mods/` + `config/` + `options.txt`), порядок ресурспаков и проверка RAM.
- **Пресет новых сборок и `options.txt`** — общие параметры (RAM, разрешение, лоадер, прорисовка, FPS, FOV, графика, управление, звук), импорт настроек из существующей сборки и применение ко всем сборкам.
- **Быстрый запуск и управление процессом** — готовые сборки запускаются без повторной проверки скачанных файлов; во время загрузки или запуска действие можно прервать, а запущенную игру перезапустить или закрыть из верхней панели.
- **Миры, серверы и пресеты модов** — вход сразу в мир или на сервер (с проверкой пинга), ZIP-бэкапы миров и шаблоны сборок с подбором совместимых версий.
- **Аккаунты и 3D-скины** — вход через Microsoft и offline-профили, просмотр 3D-скина и загрузка PNG-скинов (Classic / Slim).
- **Консоль и разбор крашей** — вывод логов в реальном времени и определение частых ошибок запуска.
- **Автообновление и установщик** — проверка новых релизов на GitHub, обновление через `NovaPrismSetup.exe` (режимы Standard и Portable, удаление, обновление без потери `data/`).

### Скачать

Сборка под Windows доступна в разделе [**Releases**](https://github.com/Leshanchiks/NovaPrism-Launcher/releases/latest):

| Файл | Описание |
| :--- | :--- |
| **`NovaPrismSetup.exe`** | Установщик (Standard / Portable, обновление поверх установленной версии, деинсталлятор) |
| **`NovaPrism.exe`** | Отдельный exe-файл без установки |

---

## English

**NovaPrism Launcher** is a Minecraft launcher for Windows x64 (`pywebview` + `minecraft-launcher-lib`) by **Levas_Ananas**.

### New in 1.2.0

- **Control Center** brings weekly playtime, mod diagnostics, instance comparison, world transfer and a world recycle bin together.
- **Ctrl + K** searches instances, mods, worlds, servers and settings. Open the screenshot gallery, export a PNG card or Markdown mod list, or share a direct Modrinth pack link as a QR code.
- **Snapshots and restore** compares the current mod list with a saved state. Enable automatic snapshots to keep up to three per instance. Back up worlds separately.
- **Performance and launches** shows Java memory usage and session history. Compare peak memory across runs with one mod changed to guide further testing.

### Key Features

- **Instances & Loaders** — Vanilla, Fabric, Forge, NeoForge, and Quilt. Switch Minecraft version and loader version in instance settings. Import `.mrpack` archives and Prism Launcher instances (with automatic metadata, icon, and project link resolution).
- **Modrinth + CurseForge Catalog** — Search mods, modpacks, shaders, resource packs, and worlds, filter by `Client` / `Server`, resolve dependencies, see installed status in the catalog, switch mod versions inline, and open project pages directly.
- **Visual Mod Config Editor** — Configure `.toml`, `.json`, `.json5`, `.ini`, `.cfg`, and `.txt` mod configs with switches, sliders, option pills, instance-aware biome/entity pickers, and optional Russian auto-translation.
- **Loader Migration, Mod Health & Snapshots** — Migrate installed mods to another mod loader, scan `.jar` manifests for duplicates or missing dependencies, save/restore instance snapshots (`mods/` + `config/` + `options.txt`), reorder resource packs, and check RAM sizing.
- **Global Default Preset & `options.txt`** — Default RAM, resolution, loader, render distance, FPS, FOV, video settings, keybinds, and audio applied to new instances, plus one-click import from an instance or apply-to-all.
- **Fast Launch & Process Controls** — Installed instances skip redundant re-verification on launch; cancel active launches or installs at any time, and restart or force-stop running instances from the top bar.
- **Worlds, Servers & Mod Presets** — Quick Play into worlds or servers (with ping check), ZIP world backups, and reusable mod presets with compatibility resolution.
- **Accounts & 3D Skins** — Microsoft login and offline accounts with 3D skin preview and PNG skin upload (Classic / Slim).
- **Live Console & Crash Analyzer** — Real-time logs and automatic detection of common launch errors.
- **GitHub Updater & Setup** — Built-in GitHub release checker and `NovaPrismSetup.exe` (Standard / Portable modes, non-destructive upgrades preserving `data/`).

---

## Скриншоты / Screenshots

<div align="center">
  <table>
    <tr>
      <td width="50%" align="center"><img src="docs/screenshots/launcher_search.png" alt="Ctrl + K" /><br/><sub><b>Поиск и инструменты / Search and tools</b></sub></td>
      <td width="50%" align="center"><img src="docs/screenshots/launcher_home.png" alt="Instances" /><br/><sub><b>Сборки / Instances</b></sub></td>
    </tr>
    <tr>
      <td width="50%" align="center">
        <img src="docs/screenshots/launcher_mod_config.png" alt="Visual Mod Config Editor" /><br/>
        <sub><b>Визуальный редактор конфигов модов / Mod Config Editor</b></sub>
      </td>
      <td width="50%" align="center">
        <img src="docs/screenshots/launcher_presets.png" alt="Modpack Presets" /><br/>
        <sub><b>Modpack Presets</b></sub>
      </td>
    </tr>
    <tr>
      <td width="50%" align="center">
        <img src="docs/screenshots/launcher_mods.png" alt="Modrinth &amp; CurseForge Catalog" /><br/>
        <sub><b>Modrinth + CurseForge Catalog</b></sub>
      </td>
      <td width="50%" align="center">
        <img src="docs/screenshots/launcher_accounts_3d.png" alt="Account Cards" /><br/>
        <sub><b>Microsoft &amp; Offline 3D Skins</b></sub>
      </td>
    </tr>
    <tr>
      <td colspan="2" align="center">
        <img src="docs/screenshots/setup_installer.png" alt="Setup" width="50%" /><br/>
        <sub><b>NovaPrism Setup</b></sub>
      </td>
    </tr>
  </table>
</div>

---

## Запуск из исходников / Run from Source

Требуется **Python 3.11+** на Windows 10/11 (с Edge WebView2 Runtime).

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

```text
prism_nova/
├── main.py              # Entry point, NovaAPI bridge, Windows Tray
├── requirements.txt     # Python dependencies
├── core/                # Accounts, instances, presets, options preset, mod sources, launcher, crash analyzer, RPC, updater
├── ui/                  # WebView2 UI, 3D skin viewer, RU/EN i18n, tray window
└── docs/                # Site & screenshots
```

---

<div align="center">
  <sub><a href="LICENSE">MIT License</a> · <b>Levas_Ananas</b></sub>
</div>
