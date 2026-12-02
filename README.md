<div align="center">
  <img src="ui/assets/novaprism.svg" alt="NovaPrism Logo" width="92" height="92" />
  <h1>NovaPrism Launcher</h1>
  <p>
    <strong>Современный лаунчер Minecraft на Edge WebView2 с Glass UI, каталогом Modrinth + CurseForge, 3D-скинами и умным установщиком.</strong><br/>
    <em>A modern, glassmorphic Minecraft launcher on Edge WebView2 with unified Modrinth + CurseForge search, 3D skins, and a smart installer.</em>
  </p>

  <p>
    <img src="https://img.shields.io/badge/version-1.0.1-38bdf8?style=for-the-badge" alt="Version 1.0.1" />
    <img src="https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-6ee7b7?style=for-the-badge&logo=windows" alt="Windows x64" />
    <img src="https://img.shields.io/badge/UI-Edge%20WebView2-a78bfa?style=for-the-badge" alt="Edge WebView2" />
    <img src="https://img.shields.io/badge/i18n-RU%20%7C%20EN-38bdf8?style=for-the-badge" alt="Bilingual RU / EN" />
    <img src="https://img.shields.io/badge/license-MIT-93a3bc?style=for-the-badge" alt="MIT License" />
  </p>

  <p>
    <a href="https://leshanchiks.github.io/NovaPrism-Launcher/"><strong>🌐 Showcase Page</strong></a> ·
    <a href="https://github.com/Leshanchiks/NovaPrism-Launcher/releases/latest"><strong>⬇️ Download v1.0.1</strong></a> ·
    <a href="#-русский"><strong>🇷🇺 Русский</strong></a> ·
    <a href="#-english"><strong>🇬🇧 English</strong></a>
  </p>
</div>

<p align="center">
  <img src="docs/screenshots/launcher_home.png" alt="NovaPrism Launcher Home" width="95%" />
</p>

---

## 🇷🇺 Русский

**NovaPrism Launcher** — быстрый настольный лаунчер Minecraft для Windows x64, созданный **Levas_Ananas** на базе `pywebview` (Microsoft Edge WebView2) и `minecraft-launcher-lib`.

### ✨ Ключевые возможности

- **Изолированные сборки и лоадеры** — полная поддержка Vanilla, Fabric, Forge, NeoForge и Quilt, импорт `.mrpack` и сборок из Prism Launcher, а также фильтрация по версиям и лоадерам.
- **Единый каталог Modrinth + CurseForge** — поиск модов, модпаков, шейдеров и ресурс-паков без дублей, автоматическая установка зависимостей и проверка обновлений.
- **Умные пресеты сборок** — создавайте шаблоны с любимыми модами и собирайте под них совместимую сборку в один клик.
- **Quick Play и менеджер миров** — быстрый вход прямо в последний одиночный мир или на сервер (с живым пингом) и бэкапы миров в ZIP.
- **Карты аккаунтов и 3D-скины** — поддержка лицензионных аккаунтов Microsoft и мгновенных Offline-профилей с интерактивным 3D-превью и загрузкой скинов (Classic / Slim).
- **Анализатор крашей и живая консоль** — просмотр логов в реальном времени и подсказки по причинам падения игры.
- **Glass UI, 60 FPS анимация и системный трей** — плавная интро-анимация призмы при запуске, видео- и фотообои, адаптивные цветовые акценты, Discord Rich Presence и фирменное окно в системном трее Windows.
- **Автообновление с GitHub** — кнопка статуса обновлений всегда закреплена в верхней панели; при выходе новой версии на GitHub лаунчер сам предложит обновиться и установит новую версию без ручного скачивания.
- **Умный установщик (`NovaPrismSetup.exe`)** — режимы **Standard** и **Portable**, встроенный деинсталлятор, безопасное **обновление поверх существующей папки** (с сохранением `data/` и всех сборок) и автовыбор языка `RU / EN` по системе.

### ⬇️ Скачать

Откройте страницу [**Releases**](https://github.com/Leshanchiks/NovaPrism-Launcher/releases/latest):

| Файл | Назначение |
| :--- | :--- |
| **`NovaPrismSetup.exe`** | Рекомендуемый установщик и обновлятор с мастером настройки, ярлыками и деинсталлятором |
| **`NovaPrism.exe`** | Автономный исполняемый файл без установки (можно положить рядом `portable.flag`) |

---

## 🇬🇧 English

**NovaPrism Launcher** is a sleek, fast desktop Minecraft launcher for Windows x64 created by **Levas_Ananas**, powered by `pywebview` (Microsoft Edge WebView2) and `minecraft-launcher-lib`.

### ✨ Highlights

- **Isolated Instances & Mod Loaders** — Supports Vanilla, Fabric, Forge, NeoForge, and Quilt, plus `.mrpack` and Prism Launcher import.
- **Unified Modrinth + CurseForge Catalog** — Deduplicated search across mods, modpacks, shaders, and resource packs with automatic dependency resolution and update checks.
- **Smart Modpack Presets** — Group favorite mods into reusable presets and spin up compatible instances automatically.
- **Quick Play & World Tools** — Jump straight into singleplayer worlds or multiplayer servers with live ping and one-click ZIP backups.
- **3D Skin Account Cards** — Microsoft authentication and instant Offline profiles with live 3D skin rendering and PNG Classic/Slim upload.
- **Live Console & Crash Analyzer** — Real-time game output alongside automatic crash diagnostics.
- **Glass UI, 60 FPS Splash & Windows Tray** — Smooth startup prism intro, video/image backgrounds, Discord Rich Presence, and a native WebView2 system tray menu.
- **Bilingual RU/EN & Smart Setup** — Automatic system language detection (`RU` / `EN`) in both launcher and setup wizard, with Standard/Portable modes, uninstaller, and non-destructive in-place updates.

---

## 📸 Screenshots / Скриншоты

<div align="center">
  <table>
    <tr>
      <td width="50%" align="center">
        <img src="docs/screenshots/launcher_mods.png" alt="Unified Mods Catalog" /><br/>
        <sub><b>Modrinth + CurseForge Catalog</b></sub>
      </td>
      <td width="50%" align="center">
        <img src="docs/screenshots/launcher_presets.png" alt="Smart Modpack Presets" /><br/>
        <sub><b>Smart Modpack Presets</b></sub>
      </td>
    </tr>
    <tr>
      <td width="50%" align="center">
        <img src="docs/screenshots/launcher_accounts_3d.png" alt="3D Account Cards" /><br/>
        <sub><b>Microsoft &amp; Offline 3D Skin Cards</b></sub>
      </td>
      <td width="50%" align="center">
        <img src="docs/screenshots/setup_installer.png" alt="NovaPrism Setup Wizard" /><br/>
        <sub><b>NovaPrism Setup &amp; Update Wizard</b></sub>
      </td>
    </tr>
  </table>
</div>

---

## 🛠️ Build & Run from Source

Requires **Python 3.11+** on Windows 10/11 (with Edge WebView2 runtime installed — included by default in modern Windows).

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

### Project Layout

```text
prism_nova/
├── main.py              # Entry point, NovaAPI bridge, Windows Tray integration
├── requirements.txt     # Python dependencies (pywebview, minecraft-launcher-lib, pillow, requests)
├── core/                # Accounts, instances, presets, mod sources, launcher runner, crash analyzer, RPC
├── ui/                  # Edge WebView2 Glass UI, 60 FPS prism splash, 3D skin renderer, RU/EN i18n, tray popup
└── docs/                # GitHub Pages showcase & screenshots
```

---

<div align="center">
  <sub>Licensed under the <a href="LICENSE">MIT License</a> · Made by <b>Levas_Ananas</b></sub>
</div>
