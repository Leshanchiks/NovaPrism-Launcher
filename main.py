"""NovaPrism Launcher entrypoint and pywebview Python <-> JS API bridge."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import shutil
import sys
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from typing import Any

import webview

# Apply GitHub live_patch overrides BEFORE importing core modules when running frozen .exe
_LIVE_PATCH_DIR: Path | None = None
if getattr(sys, "frozen", False):
    try:
        _exe_path = Path(sys.executable).resolve()
        _exe_dir = _exe_path.parent
        _d_dir = (_exe_dir / "data") if (_exe_dir / "portable.flag").exists() else (
            Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "NovaPrismLauncher" / "data"
        )
        _lp = _d_dir / "live_patch"
        _man_f = _lp / "manifest.json"
        if (_lp / "core").is_dir() and _man_f.is_file():
            _man = json.loads(_man_f.read_text(encoding="utf-8"))
            if float(_man.get("exe_mtime", 0)) >= (_exe_path.stat().st_mtime - 2.0):
                sys.path.insert(0, str(_lp))
                _LIVE_PATCH_DIR = _lp
            else:
                shutil.rmtree(_lp, ignore_errors=True)
    except Exception:
        pass

from core.accounts import AccountManager, extract_code_from_redirect, get_ms_login_url
from core.config import (
    APP_NAME,
    APP_VERSION,
    BUNDLE_DIR,
    DATA_DIR,
    DEFAULT_SETTINGS,
    INSTANCES_DIR,
    detect_system_language,
    ensure_dirs,
    get_effective_language,
    get_system_ram_mb,
    load_settings,
    save_settings,
)
from core.crash_analyzer import analyze_crash
from core.discord_rpc import DiscordRPC
from core.instances import InstanceManager
from core.launcher import GameLauncher, LaunchCancelledError
from core.mod_sources import ModRepository, get_youtube_embed_url
from core.presets import PresetManager
from core import mod_configs, updater as app_updater
from core import world_tools, center, library
import tempfile
from core.config import load_json

UI_DIR = (_LIVE_PATCH_DIR / "ui") if (_LIVE_PATCH_DIR and (_LIVE_PATCH_DIR / "ui" / "index.html").is_file()) else (BUNDLE_DIR / "ui")
UI_INDEX = UI_DIR / "index.html"
UI_TRAY = UI_DIR / "tray.html"
APP_ICO = UI_DIR / "assets" / "novaprism.ico"

_SINGLE_MUTEX_NAME = "Local\\NovaPrismLauncher_Mutex_v1"
_SINGLE_SHOW_EVENT_NAME = "Local\\NovaPrismLauncher_Show_v1"


def _setup_k32() -> ctypes.WinDLL:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.argtypes = [wt.LPVOID, wt.BOOL, wt.LPCWSTR]
    k32.CreateMutexW.restype = wt.HANDLE
    k32.CreateEventW.argtypes = [wt.LPVOID, wt.BOOL, wt.BOOL, wt.LPCWSTR]
    k32.CreateEventW.restype = wt.HANDLE
    k32.OpenEventW.argtypes = [wt.DWORD, wt.BOOL, wt.LPCWSTR]
    k32.OpenEventW.restype = wt.HANDLE
    k32.SetEvent.argtypes = [wt.HANDLE]
    k32.SetEvent.restype = wt.BOOL
    k32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
    k32.WaitForSingleObject.restype = wt.DWORD
    k32.CloseHandle.argtypes = [wt.HANDLE]
    k32.CloseHandle.restype = wt.BOOL
    return k32


def _acquire_single_instance() -> tuple[Any, Any] | None:
    """Acquire Windows kernel mutex; signal existing instance to surface and return None if already running."""
    try:
        k32 = _setup_k32()
        for _ in range(8):
            h_mutex = k32.CreateMutexW(None, False, _SINGLE_MUTEX_NAME)
            err = ctypes.get_last_error()
            if err != 183:  # ERROR_ALREADY_EXISTS
                h_ev = k32.CreateEventW(None, False, False, _SINGLE_SHOW_EVENT_NAME)
                return h_mutex, h_ev
            if h_mutex:
                k32.CloseHandle(h_mutex)
            h_ev = k32.OpenEventW(0x0002, False, _SINGLE_SHOW_EVENT_NAME)  # EVENT_MODIFY_STATE
            if h_ev:
                try:
                    ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
                except Exception:
                    pass
                k32.SetEvent(h_ev)
                k32.CloseHandle(h_ev)
                return None
            time.sleep(0.12)
        return None
    except Exception:
        return None, None


def _set_app_user_model_id() -> None:
    """Ensure Windows Taskbar groups and displays our custom app icon."""
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("NovaPrism.Launcher.App")
    except Exception:
        pass


def _apply_window_icon(window: webview.Window) -> None:
    """Force-apply novaprism.ico to WinForms Form and Win32 HICON (taskbar + Alt+Tab)."""
    if not APP_ICO.exists():
        return
    ico_path = str(APP_ICO)
    try:
        from System import Action
        from System.Drawing import Icon as DotNetIcon

        def set_icon() -> None:
            try:
                native = getattr(window, "native", None)
                if native is None:
                    return
                native.Icon = DotNetIcon(ico_path)
                hwnd = native.Handle.ToInt32()
                user32 = ctypes.windll.user32
                big = user32.LoadImageW(0, ico_path, 1, 256, 256, 0x0010)
                small = user32.LoadImageW(0, ico_path, 1, 32, 32, 0x0010)
                if big:
                    user32.SendMessageW(hwnd, 0x0080, 1, big)
                if small:
                    user32.SendMessageW(hwnd, 0x0080, 0, small)
            except Exception:
                pass

        native = getattr(window, "native", None)
        if native is not None:
            native.Invoke(Action(set_icon))
    except Exception:
        pass


_CHROME_KEEPALIVE: list[Any] = []


class _NCCALCSIZE_PARAMS(ctypes.Structure):
    _fields_ = [("rgrc", wt.RECT * 3), ("lppos", ctypes.c_void_p)]


class _MARGINS(ctypes.Structure):
    _fields_ = [
        ("cxLeftWidth", ctypes.c_int),
        ("cxRightWidth", ctypes.c_int),
        ("cyTopHeight", ctypes.c_int),
        ("cyBottomHeight", ctypes.c_int),
    ]


def _install_native_window_chrome(window: webview.Window) -> None:
    """Keep native Windows DWM animations, Aero Snap swipes, and taskbar-safe maximize with zero native titlebar."""
    try:
        from System import Action

        user32 = ctypes.windll.user32
        dwmapi = ctypes.windll.dwmapi
        LRESULT = ctypes.c_ssize_t
        WPARAM = ctypes.c_size_t
        LPARAM = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, WPARAM, LPARAM)
        user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wt.HWND, wt.UINT, WPARAM, LPARAM]
        user32.CallWindowProcW.restype = LRESULT
        user32.SetWindowLongPtrW.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_void_p]
        user32.SetWindowLongPtrW.restype = ctypes.c_void_p

        def attach() -> None:
            native = getattr(window, "native", None)
            if native is None:
                return
            hwnd = native.Handle.ToInt32()
            old_proc = [None]

            def wnd_proc(h: int, msg: int, wparam: int, lparam: int) -> int:
                if msg == 0x0083 and wparam:  # WM_NCCALCSIZE
                    if user32.IsZoomed(h):
                        params = _NCCALCSIZE_PARAMS.from_address(lparam)
                        pad = user32.GetSystemMetrics(92)  # SM_CXPADDEDBORDER
                        fx = user32.GetSystemMetrics(32) + pad  # SM_CXSIZEFRAME
                        fy = user32.GetSystemMetrics(33) + pad  # SM_CYSIZEFRAME
                        params.rgrc[0].left += fx
                        params.rgrc[0].top += fy
                        params.rgrc[0].right -= fx
                        params.rgrc[0].bottom -= fy
                    return 0
                return user32.CallWindowProcW(old_proc[0], h, msg, wparam, lparam)

            cb = WNDPROC(wnd_proc)
            old_proc[0] = user32.SetWindowLongPtrW(hwnd, -4, ctypes.cast(cb, ctypes.c_void_p))
            _CHROME_KEEPALIVE.append((cb, old_proc))

            # Windows 11 rounded corners + 1px DWM frame extension for shadow & animations
            pref = ctypes.c_int(2)  # DWMWCP_ROUND
            dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), 4)
            margins = _MARGINS(0, 0, 1, 0)
            dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))
            user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0027)

        native = getattr(window, "native", None)
        if native is not None:
            native.Invoke(Action(attach))
    except Exception:
        pass


class NovaAPI:
    """Exposed JS API for the WebView2 UI. Internal state is underscore-prefixed."""

    def __init__(self) -> None:
        ensure_dirs()
        self._window: webview.Window | None = None
        self._account_mgr = AccountManager()
        self._instance_mgr = InstanceManager()
        self._mod_repo = ModRepository(self._instance_mgr)
        self._launcher = GameLauncher(self._instance_mgr, self._account_mgr, self._mod_repo)
        self._preset_mgr = PresetManager(self._instance_mgr, self._mod_repo, self._launcher)
        self._discord = DiscordRPC()
        settings = load_settings()
        self._discord.set_enabled(bool(settings.get("discord_rpc", True)))
        if settings.get("discord_rpc", True):
            self._discord.set_activity("В меню лаунчера", "Выбирает сборку")
        self._maximized = False
        self._last_progress_emit = 0.0
        self._allow_exit = False
        self._tray_window: webview.Window | None = None
        self._tray_popup_styled = False
        self._tray_shown_at = 0.0
        self._tray_icon: Any = None
        self._tray_notified = False
        self._tray_keepalive: list[Any] = []
        self._last_launch_opts: dict[str, tuple[str, str]] = {}
        self._manual_stops: set[str] = set()
        self._maintenance = set()
        self._monitor = center.Monitor()
        self._task_lock = threading.RLock()
        self._tasks: dict[threading.Event, tuple[str, int, int]] = {}
        self._log_lock = threading.Lock()
        self._log_queue: deque[str] = deque(maxlen=1500)
        self._log_worker_running = False
        self._launch_cancel_events: dict[str, threading.Event] = {}

    def attach_window(self, window: webview.Window) -> None:
        self._window = window

    def attach_tray_window(self, tray_window: webview.Window) -> None:
        self._tray_window = tray_window

    # ---- JS Event Dispatchers ----

    def _eval(self, script: str) -> None:
        if not self._window:
            return
        try:
            self._window.evaluate_js(script)
        except Exception:
            pass

    def _launching_snapshot(self) -> list[str]:
        with self._task_lock:
            return sorted(self._launch_cancel_events)

    def _emit_progress(self, status: str, progress: int, max_val: int, *, force: bool = False) -> None:
        # The newest cancellable task owns the single progress indicator.
        with self._task_lock:
            active = next(reversed(self._tasks), None)
            if active is not None:
                status, progress, max_val = self._tasks[active]
                if active.is_set():
                    status, progress, max_val = "Прерывание...", 0, 100
            now = time.monotonic()
            terminal = (not status and not max_val) or (max_val > 0 and progress >= max_val)
            if not force and not terminal and now - self._last_progress_emit < 0.08:
                return
            self._last_progress_emit = now
            can_cancel = active is not None and not active.is_set()
        self._eval(
            f"window.novaOnProgress({json.dumps(status)}, {int(progress)}, {int(max_val)}, {json.dumps(can_cancel)})"
        )

    def _task_progress(self, event: threading.Event, status: str, progress: int, max_val: int) -> None:
        with self._task_lock:
            first = event not in self._tasks
            self._tasks[event] = (status, progress, max_val)
            if next(reversed(self._tasks)) is not event:
                return
        self._emit_progress(status, progress, max_val, force=first)

    def _finish_task(self, event: threading.Event) -> None:
        with self._task_lock:
            visible = next(reversed(self._tasks), None) is event
            self._tasks.pop(event, None)
        if visible:
            self._emit_progress("", 0, 0, force=True)

    def _emit_log(self, line: str) -> None:
        # Bound the backlog to the same history length as the console.
        with self._log_lock:
            self._log_queue.append(line)
            if self._log_worker_running:
                return
            self._log_worker_running = True
        threading.Thread(target=self._drain_logs, daemon=True).start()

    def _drain_logs(self) -> None:
        while True:
            time.sleep(0.05)
            with self._log_lock:
                if not self._log_queue:
                    self._log_worker_running = False
                    return
                lines = list(self._log_queue)
                self._log_queue.clear()
            self._eval(f"window.novaOnLogs({json.dumps(lines)})")

    def _emit_toast(self, msg: str, kind: str = "info") -> None:
        self._eval(f"window.novaOnToast({json.dumps(msg)}, {json.dumps(kind)})")

    def _emit_instances_updated(self) -> None:
        instances = self._instance_mgr.list_instances()
        running = self._launcher.get_running_instances()
        launching = self._launching_snapshot()
        self._eval(
            f"window.novaOnInstancesUpdated({json.dumps(instances)}, {json.dumps(running)}, {json.dumps(launching)})"
        )

    def _emit_accounts_updated(self, payload: dict[str, Any] | None = None) -> None:
        data = payload or self._account_mgr.list_accounts()
        self._eval(f"window.novaOnAccountsUpdated({json.dumps(data)})")

    # ---- Window Controls (Native Windows DWM / Aero Snap) ----

    def _invoke_ui(self, fn: Any) -> None:
        if not self._window:
            return
        native = getattr(self._window, "native", None)
        if native is None:
            return
        try:
            if not getattr(native, "InvokeRequired", True):
                fn()
                return
            from System import Action
            native.Invoke(Action(fn))
        except Exception:
            pass

    def win_minimize(self) -> None:
        def act() -> None:
            hwnd = self._window.native.Handle.ToInt32()
            ctypes.windll.user32.PostMessageW(hwnd, 0x0112, 0xF020, 0)  # SC_MINIMIZE
        self._invoke_ui(act)

    def win_is_maximized(self) -> bool:
        if not self._window or getattr(self._window, "native", None) is None:
            return False
        try:
            hwnd = self._window.native.Handle.ToInt32()
            return bool(ctypes.windll.user32.IsZoomed(hwnd))
        except Exception:
            return False

    def win_maximize(self) -> None:
        def act() -> None:
            hwnd = self._window.native.Handle.ToInt32()
            user32 = ctypes.windll.user32
            cmd = 0xF120 if user32.IsZoomed(hwnd) else 0xF030  # SC_RESTORE / SC_MAXIMIZE
            user32.PostMessageW(hwnd, 0x0112, cmd, 0)
        self._invoke_ui(act)

    def win_close(self) -> None:
        def act() -> None:
            hwnd = self._window.native.Handle.ToInt32()
            ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
        self._invoke_ui(act)

    def win_start_drag(self) -> None:
        """Trigger native Win32 HTCAPTION drag so Aero Snap swipes & edge previews work."""
        def act() -> None:
            hwnd = self._window.native.Handle.ToInt32()
            user32 = ctypes.windll.user32
            user32.ReleaseCapture()
            user32.SendMessageW(hwnd, 0x00A1, 2, 0)  # WM_NCLBUTTONDOWN, HTCAPTION
        self._invoke_ui(act)

    def win_start_resize(self, edge_code: int) -> None:
        """Trigger native Win32 SC_SIZE drag from window edges/corners."""
        def act() -> None:
            hwnd = self._window.native.Handle.ToInt32()
            user32 = ctypes.windll.user32
            if user32.IsZoomed(hwnd):
                return
            user32.ReleaseCapture()
            user32.SendMessageW(hwnd, 0x0112, 0xF000 + int(edge_code), 0)
        self._invoke_ui(act)

    def win_system_menu(self) -> None:
        """Open native Windows titlebar context menu at current cursor position."""
        def act() -> None:
            hwnd = self._window.native.Handle.ToInt32()
            user32 = ctypes.windll.user32
            pt = wt.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            hmenu = user32.GetSystemMenu(hwnd, False)
            if not hmenu:
                return
            zoomed = bool(user32.IsZoomed(hwnd))
            # Enable/disable Restore vs Maximize cleanly
            user32.EnableMenuItem(hmenu, 0xF120, 0x0000 if zoomed else 0x0001)  # SC_RESTORE
            user32.EnableMenuItem(hmenu, 0xF030, 0x0001 if zoomed else 0x0000)  # SC_MAXIMIZE
            cmd = user32.TrackPopupMenu(hmenu, 0x0100 | 0x0002, pt.x, pt.y, 0, hwnd, None)  # TPM_RETURNCMD | TPM_RIGHTBUTTON
            if cmd:
                user32.PostMessageW(hwnd, 0x0112, cmd, 0)
        self._invoke_ui(act)

    # ---- Boot & Settings ----

    def get_initial_state(self) -> dict[str, Any]:
        settings = load_settings()
        try:
            mc_versions = self._launcher.get_minecraft_versions(bool(settings.get("show_snapshots")))
        except Exception:
            mc_versions = [{"id": "1.21.1", "type": "release"}, {"id": "1.20.1", "type": "release"}]
        return {
            "app_version": APP_VERSION,
            "system_ram_mb": get_system_ram_mb(),
            "settings": settings,
            "system_language": detect_system_language(),
            "effective_language": get_effective_language(settings),
            "accounts": self._account_mgr.list_accounts(),
            "instances": self._instance_mgr.list_instances(),
            "running_instances": self._launcher.get_running_instances(),
            "launching_instances": self._launching_snapshot(),
            "mc_versions": mc_versions,
            "categories": self._mod_repo.get_categories(),
            "presets": self._preset_mgr.list_presets(),
        }

    def save_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        res = save_settings(updates)
        if "discord_rpc" in updates:
            enabled = bool(res.get("discord_rpc", True))
            self._discord.set_enabled(enabled)
            if enabled and not self._launcher.get_running_instances():
                self._discord.set_activity("В меню лаунчера", "Выбирает сборку")
        if self._tray_window and ("language" in updates or "accent" in updates or "custom_accent" in updates or "custom_accent_2" in updates or "discord_rpc" in updates):
            try:
                payload = json.dumps(self.tray_get_state())
                threading.Thread(
                    target=lambda: self._tray_window and self._tray_window.evaluate_js(f"window.novaTrayRender({payload})"),
                    daemon=True,
                ).start()
            except Exception:
                pass
        return res

    def pick_app_wallpaper(self) -> dict[str, Any] | None:
        if not self._window:
            return None
        res = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=(
                "Media (*.mp4;*.webm;*.mov;*.m4v;*.gif;*.png;*.jpg;*.jpeg;*.webp;*.svg)",
                "Video (*.mp4;*.webm;*.mov;*.m4v)",
                "Images (*.gif;*.png;*.jpg;*.jpeg;*.webp;*.svg)",
                "All files (*.*)",
            ),
        )
        if not res:
            return None
        src = Path(res[0])
        if not src.exists():
            return None
        ext = src.suffix.lower()
        for old in DATA_DIR.glob("wallpaper.*"):
            old.unlink(missing_ok=True)
        dest = DATA_DIR / f"wallpaper{ext}"
        shutil.copy2(src, dest)
        mode = "video" if ext in {".mp4", ".webm", ".mov", ".m4v", ".ogg"} else "image"
        return save_settings({"bg_mode": mode, "bg_media_url": f"{dest.as_uri()}?v={int(dest.stat().st_mtime)}"})

    def clear_app_wallpaper(self) -> dict[str, Any]:
        for old in DATA_DIR.glob("wallpaper.*"):
            old.unlink(missing_ok=True)
        return save_settings({"bg_mode": "orbs", "bg_media_url": ""})

    def reset_ui_settings(self) -> dict[str, Any]:
        for old in DATA_DIR.glob("wallpaper.*"):
            old.unlink(missing_ok=True)
        ui_keys = (
            "accent",
            "custom_accent",
            "custom_accent_2",
            "base_theme",
            "bg_mode",
            "bg_media_url",
            "bg_blur",
            "bg_dim",
            "adaptive_palette",
            "glass_blur",
            "glass_strength",
            "card_opacity",
            "border_radius",
            "font_preset",
            "ui_scale",
            "compact_sidebar",
            "animations_enabled",
        )
        return save_settings({k: DEFAULT_SETTINGS[k] for k in ui_keys})

    def pick_java_executable(self) -> str:
        if not self._window:
            return ""
        res = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=("Java Executable (*.exe)", "All files (*.*)"),
        )
        return res[0] if res else ""

    # ---- Accounts ----

    def add_offline_account(self, username: str, card_theme: str = "violet") -> dict[str, Any]:
        return self._account_mgr.add_offline_account(username, card_theme)

    def set_active_account(self, account_id: str) -> dict[str, Any]:
        return self._account_mgr.set_active(account_id)

    def remove_account(self, account_id: str) -> dict[str, Any]:
        return self._account_mgr.remove_account(account_id)

    def refresh_account(self, account_id: str) -> dict[str, Any]:
        return self._account_mgr.refresh_account(account_id)

    def pick_account_skin(self, account_id: str) -> dict[str, Any] | None:
        if not self._window:
            return None
        res = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=("Minecraft Skin (*.png)", "All files (*.*)"),
        )
        if not res:
            return None
        return self._account_mgr.set_custom_skin(account_id, res[0])

    def upload_mojang_skin(self, account_id: str, variant: str = "classic") -> dict[str, Any] | None:
        if not self._window:
            return None
        res = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=("Minecraft Skin (*.png)", "All files (*.*)"),
        )
        if not res:
            return None
        return self._account_mgr.upload_mojang_skin(account_id, res[0], variant=variant)

    def start_microsoft_login(self) -> None:
        """Open interactive Microsoft OAuth2 WebView2 popup and watch for redirect code."""
        login_url = get_ms_login_url()
        auth_win = webview.create_window(
            "Вход в Microsoft — NovaPrism",
            url=login_url,
            width=520,
            height=680,
            background_color="#090c12",
        )
        auth_win.events.shown += lambda: _apply_window_icon(auth_win)

        def watch_auth() -> None:
            try:
                while True:
                    time.sleep(0.35)
                    try:
                        current_url = auth_win.get_current_url()
                    except Exception:
                        return
                    if not current_url:
                        continue
                    try:
                        code = extract_code_from_redirect(current_url)
                    except Exception as exc:
                        try:
                            auth_win.destroy()
                        except Exception:
                            pass
                        self._emit_toast(str(exc), "error")
                        return
                    if code:
                        try:
                            auth_win.destroy()
                        except Exception:
                            pass
                        self._emit_progress("Авторизация Xbox Live и Minecraft...", 55, 100)
                        try:
                            res = self._account_mgr.complete_microsoft_login(code)
                            self._emit_accounts_updated(res)
                            self._emit_toast("Microsoft аккаунт успешно добавлен!", "success")
                        except Exception as exc:
                            self._emit_toast(str(exc), "error")
                        finally:
                            self._emit_progress("", 0, 0)
                        return
            except Exception as exc:
                self._emit_toast(f"Ошибка входа: {exc}", "error")

        threading.Thread(target=watch_auth, daemon=True).start()

    # ---- Instances ----

    def list_instances(self) -> list[dict[str, Any]]:
        return self._instance_mgr.list_instances()

    def get_loader_versions(self, loader: str, mc_version: str) -> list[str]:
        return self._launcher.get_loader_versions(loader, mc_version)

    def create_instance(
        self,
        name: str,
        mc_version: str,
        loader: str = "vanilla",
        loader_version: str = "",
        cover: str = "emerald",
        icon: str = "prism",
    ) -> dict[str, Any]:
        return self._instance_mgr.create_instance(
            name=name,
            mc_version=mc_version,
            loader=loader,
            loader_version=loader_version,
            cover=cover,
            icon=icon,
        )

    def update_instance(self, instance_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        res = self._instance_mgr.update_instance(instance_id, updates)
        self._emit_instances_updated()
        return res

    def apply_preset_to_all_instances(self) -> int:
        count = self._instance_mgr.apply_preset_to_all_instances()
        self._emit_instances_updated()
        return count

    def import_preset_game_options(self, instance_id: str) -> dict[str, Any]:
        return self._instance_mgr.import_options_preset_from_instance(instance_id)

    def pick_instance_icon(self, instance_id: str) -> dict[str, Any] | None:
        if not self._window:
            return None
        res = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=("Images (*.png;*.jpg;*.jpeg;*.webp;*.svg;*.ico)", "All files (*.*)"),
        )
        if not res:
            return None
        return self._instance_mgr.set_custom_icon(instance_id, res[0])

    def set_instance_preset_icon(self, instance_id: str, icon: str) -> dict[str, Any]:
        return self._instance_mgr.clear_custom_icon(instance_id, icon)

    def pick_instance_banner(self, instance_id: str) -> dict[str, Any] | None:
        if not self._window:
            return None
        res = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=(
                "Media (*.mp4;*.webm;*.mov;*.m4v;*.gif;*.png;*.jpg;*.jpeg;*.webp;*.svg)",
                "Video (*.mp4;*.webm;*.mov;*.m4v)",
                "Images (*.gif;*.png;*.jpg;*.jpeg;*.webp;*.svg)",
                "All files (*.*)",
            ),
        )
        if not res:
            return None
        return self._instance_mgr.set_custom_banner(instance_id, res[0])

    def clear_instance_banner(self, instance_id: str) -> dict[str, Any]:
        return self._instance_mgr.clear_custom_banner(instance_id)

    def clone_instance(self, instance_id: str) -> dict[str, Any]:
        return self._instance_mgr.clone_instance(instance_id)

    def delete_instance(self, instance_id: str) -> bool:
        self._instance_mgr.delete_instance(instance_id)
        return True

    def open_instance_folder(self, instance_id: str, subfolder: str = "") -> str:
        return self._instance_mgr.open_instance_folder(instance_id, subfolder)

    def detect_prism_instances(self) -> list[dict[str, Any]]:
        return self._instance_mgr.detect_prism_instances()

    def import_prism_instance(self, prism_folder: str) -> dict[str, Any]:
        inst = self._instance_mgr.import_prism_instance(prism_folder)
        threading.Thread(
            target=self._mod_repo.enrich_instance_mods,
            args=(inst["id"], True),
            daemon=True,
        ).start()
        return inst

    def pick_and_import_mrpack(self) -> dict[str, Any] | None:
        if not self._window:
            return None
        res = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=False,
            file_types=("Modrinth Modpack (*.mrpack)", "All files (*.*)"),
        )
        if not res:
            return None
        return self._import_pack(res[0])

    def library_index(self):
        return library.index(self._instance_mgr)

    def library_status(self, instance_id):
        return self._launcher.sessions.status(instance_id)

    def library_performance(self, instance_id):
        return self._launcher.sessions.report(instance_id)

    def library_diff(self, instance_id, filename):
        return library.compare(self._instance_mgr, instance_id, filename)

    def library_qr(self, link):
        return library.qr(link)

    def library_export(self, instance_id, image=""):
        import base64
        if not self._window:
            return False
        ext = ".png" if image else ".md"
        path = self._window.create_file_dialog(webview.SAVE_DIALOG, save_filename="NovaPrism"+ext,
                                                file_types=("NovaPrism (*"+ext+")",))
        if not path:
            return False
        dest = Path(path[0] if isinstance(path,(list,tuple)) else path)
        if dest.suffix.lower()!=ext:
            dest=Path(str(dest)+ext)
        if image:
            data=base64.b64decode(image.removeprefix("data:image/png;base64,"),validate=True)
        else:
            data=library.markdown(self._instance_mgr,instance_id).encode()
        dest.write_bytes(data)
        return True

    def library_screenshots(self, instance_id):
        return world_tools.list_screenshots(self._instance_mgr.get_mc_dir(instance_id),limit=None)

    def library_background(self, instance_id, filename):
        root = self._instance_mgr.get_mc_dir(instance_id)
        src = center.child(root/"screenshots",filename)
        if src.suffix.lower() not in (".png",".jpg",".jpeg",".webp"):
            raise ValueError(filename)
        dest = DATA_DIR/("wallpaper"+src.suffix.lower())
        with tempfile.TemporaryDirectory(dir=DATA_DIR) as tmp:
            stage = Path(tmp)/"image"
            shutil.copy2(src,stage)
            stage.replace(dest)
        return save_settings({"bg_mode":"image","bg_media_url":dest.as_uri()+"?v="+str(time.time_ns())})

    def import_pack_link(self, link):
        with tempfile.TemporaryDirectory() as tmp:
            return self._import_pack(str(Path(tmp)/"download.mrpack"), link)

    def _import_pack(self, pack_path, link=None):
        cancel_ev = threading.Event()
        self._task_progress(cancel_ev, "Импорт .mrpack...", 20, 100)
        try:
            if link:
                library.download(link, Path(pack_path), cancel_ev, partial(self._task_progress,cancel_ev))
            inst = self._instance_mgr.import_mrpack(
                pack_path,
                progress_cb=lambda s, p, m: self._task_progress(cancel_ev, s or "Установка модпака...", p, m),
                cancel_event=cancel_ev,
            )
            self._emit_instances_updated()
            return inst
        except (InterruptedError, LaunchCancelledError):
            self._emit_toast("Установка модпака прервана", "info")
            self._emit_instances_updated()
            return None
        finally:
            self._finish_task(cancel_ev)

    # ---- Millida Pack & Instance Importer ----

    def preview_millida_pack(self, code_or_url: str, token: str = "") -> dict[str, Any]:
        return self._instance_mgr.preview_millida_pack(code_or_url, token=token)

    def install_millida_pack(
        self,
        code_or_url: str,
        custom_name: str = "",
        token: str = "",
    ) -> dict[str, Any]:
        cancel_ev = threading.Event()
        self._task_progress(cancel_ev, "Подключение к Millida...", 5, 100)
        try:
            res = self._instance_mgr.install_millida_pack(
                code_or_url=code_or_url,
                custom_name=custom_name,
                token=token,
                loader_version_resolver=lambda ld, mc: (self._launcher.get_loader_versions(ld, mc) or [""])[0],
                progress_cb=lambda s, p, m: self._task_progress(cancel_ev, s or "Установка сборки Millida...", p, m),
                cancel_event=cancel_ev,
            )
            inst = res.get("instance") or {}
            if inst.get("id"):
                threading.Thread(
                    target=self._mod_repo.enrich_instance_mods,
                    args=(inst["id"], True),
                    daemon=True,
                ).start()
            self._emit_instances_updated()
            return res
        except (InterruptedError, LaunchCancelledError):
            self._emit_toast("Установка сборки Millida прервана", "info")
            self._emit_instances_updated()
            return {"cancelled": True}
        finally:
            self._finish_task(cancel_ev)

    def detect_millida_instances(self) -> list[dict[str, Any]]:
        return self._instance_mgr.detect_millida_instances()

    def import_millida_instance(self, profile_name: str) -> dict[str, Any]:
        inst = self._instance_mgr.import_millida_instance(profile_name)
        threading.Thread(
            target=self._mod_repo.enrich_instance_mods,
            args=(inst["id"], True),
            daemon=True,
        ).start()
        return inst

    # ---- Installed Mods & Mod Browser ----

    def list_installed_mods(self, instance_id: str) -> list[dict[str, Any]]:
        return self._instance_mgr.list_installed_mods(instance_id)

    def enrich_instance_mods(self, instance_id: str, force: bool = False) -> list[dict[str, Any]]:
        return self._mod_repo.enrich_instance_mods(instance_id, force=force)

    def toggle_mod(self, instance_id: str, filename: str) -> list[dict[str, Any]]:
        library.checkpoint(self._instance_mgr, instance_id, "Переключение" + " · " + filename)
        return self._instance_mgr.toggle_mod(instance_id, filename)

    def delete_mod(self, instance_id: str, filename: str) -> list[dict[str, Any]]:
        library.checkpoint(self._instance_mgr, instance_id, "Удаление" + " · " + filename)
        mods = self._instance_mgr.delete_mod(instance_id, filename)
        self._emit_instances_updated()
        return mods

    def get_installed_catalog(self, instance_id: str) -> list[dict[str, Any]]:
        if not instance_id:
            return []
        return self._instance_mgr.list_installed_catalog(instance_id)

    def uninstall_catalog_item(self, instance_id: str, project_type: str, filename: str) -> list[dict[str, Any]]:
        if project_type == "mod":
            library.checkpoint(self._instance_mgr, instance_id, "Удаление" + " · " + filename)
            self._instance_mgr.delete_mod(instance_id, filename)
        elif project_type in ("resourcepack", "shader"):
            mc_dir = self._instance_mgr.get_mc_dir(instance_id)
            world_tools.delete_pack(mc_dir, project_type, filename)
            self._instance_mgr.remove_pack_record(instance_id, project_type, filename)
        elif project_type == "world":
            saves_dir = (self._instance_mgr.get_mc_dir(instance_id) / "saves").resolve()
            target_dir = (saves_dir / filename).resolve()
            if saves_dir in target_dir.parents and target_dir.is_dir():
                shutil.rmtree(target_dir, ignore_errors=True)
            self._instance_mgr.remove_pack_record(instance_id, "world", filename)
        self._emit_instances_updated()
        return self._instance_mgr.list_installed_catalog(instance_id)

    def search_mods(
        self,
        query: str,
        source: str,
        project_type: str,
        mc_version: str,
        loader: str,
        category: str,
        sort: str,
        offset: int,
        limit: int,
        environment: str = "",
    ) -> dict[str, Any]:
        return self._mod_repo.search(
            query=query,
            source=source,
            project_type=project_type,
            mc_version=mc_version,
            loader=loader,
            category=category,
            sort=sort,
            offset=offset,
            limit=limit,
            environment=environment,
        )

    def get_mod_details(self, source: str, project_id: str, mc_version: str, loader: str) -> dict[str, Any]:
        return self._mod_repo.get_project_details(source, project_id, mc_version, loader)

    def install_mod(
        self,
        instance_id: str,
        source: str,
        project_id: str,
        version_id: str | None = None,
        project_type: str = "mod",
    ) -> dict[str, Any]:
        cancel_ev = threading.Event()
        self._task_progress(cancel_ev, "Установка контента...", 30, 100)
        try:
            if project_type=="mod":
                library.checkpoint(self._instance_mgr, instance_id, "Установка · "+project_id)
            res = self._mod_repo.install_content(
                instance_id=instance_id,
                source=source,
                project_id=project_id,
                version_id=version_id,
                project_type=project_type,
                install_deps=True,
                progress_cb=lambda msg: self._task_progress(cancel_ev, msg, 65, 100),
                cancel_event=cancel_ev,
            )
            self._emit_instances_updated()
            return res
        except (InterruptedError, LaunchCancelledError):
            self._emit_instances_updated()
            return {"cancelled": True}
        finally:
            self._finish_task(cancel_ev)

    def check_mod_updates(self, instance_id: str) -> dict[str, Any]:
        return self._mod_repo.check_updates(instance_id)

    def get_installed_mod_versions(
        self,
        instance_id: str,
        filename: str,
        include_all_mc: bool = False,
    ) -> dict[str, Any]:
        return self._mod_repo.get_installed_mod_versions(
            instance_id=instance_id,
            filename=filename,
            include_all_mc=include_all_mc,
        )

    def switch_installed_mod_version(
        self,
        instance_id: str,
        filename: str,
        source: str,
        project_id: str,
        version_id: str,
    ) -> dict[str, Any]:
        cancel_ev = threading.Event()
        self._task_progress(cancel_ev, "Смена версии мода...", 30, 100)
        try:
            library.checkpoint(self._instance_mgr, instance_id, "Смена версии" + " · " + filename)
            res = self._mod_repo.switch_installed_mod_version(
                instance_id=instance_id,
                old_filename=filename,
                source=source,
                project_id=project_id,
                version_id=version_id,
                progress_cb=lambda msg: self._task_progress(cancel_ev, msg, 65, 100),
                cancel_event=cancel_ev,
            )
            self._emit_instances_updated()
            return res
        except (InterruptedError, LaunchCancelledError):
            self._emit_instances_updated()
            return {"cancelled": True}
        finally:
            self._finish_task(cancel_ev)

    def apply_mod_updates(self, instance_id: str) -> dict[str, Any]:
        self._emit_progress("Обновление модов...", 20, 100)
        try:
            settings = load_settings()
            if settings.get("auto_backup_on_update", True):
                mc_dir = self._instance_mgr.get_mc_dir(instance_id)
                inst_dir = self._instance_mgr.get_instance_dir(instance_id)
                worlds = world_tools.list_worlds(mc_dir, inst_dir)
                if worlds:
                    self._emit_progress("Автобэкап миров перед обновлением...", 35, 100)
                    for w in worlds[:3]:
                        try:
                            world_tools.create_world_backup(mc_dir, inst_dir, w["folder"])
                        except Exception:
                            pass
            library.checkpoint(self._instance_mgr, instance_id, "Обновление")
            return self._mod_repo.apply_updates(
                instance_id,
                progress_cb=lambda msg: self._emit_progress(msg, 65, 100),
            )
        finally:
            self._emit_progress("", 0, 0)

    def plan_loader_migration(
        self,
        instance_id: str,
        target_loader: str,
        target_mc_version: str = "",
    ) -> dict[str, Any]:
        self._emit_progress(f"Поиск модов под {target_loader}...", 15, 100)
        try:
            return self._mod_repo.plan_loader_migration(
                instance_id=instance_id,
                target_loader=target_loader,
                target_mc_version=target_mc_version,
                progress_cb=lambda msg, cur, tot: self._emit_progress(
                    msg, max(10, int((cur / max(1, tot)) * 95)), 100
                ),
            )
        finally:
            self._emit_progress("", 0, 0)

    def apply_loader_migration(
        self,
        instance_id: str,
        target_loader: str,
        target_mc_version: str = "",
        selected_items: list[dict[str, Any]] | None = None,
        all_items: list[dict[str, Any]] | None = None,
        disable_unmatched: bool = True,
    ) -> dict[str, Any]:
        cancel_ev = threading.Event()
        self._task_progress(cancel_ev, f"Перенос на {target_loader}...", 15, 100)
        try:
            inst = self._instance_mgr.get_instance(instance_id)
            mc = (target_mc_version or inst.get("mc_version") or "").strip()
            tloader = (target_loader or "forge").lower()
            loader_ver = ""
            if tloader != "vanilla":
                try:
                    vers = self._launcher.get_loader_versions(tloader, mc)
                    if vers:
                        loader_ver = vers[0]
                except Exception:
                    pass
            updated_inst = self._instance_mgr.update_instance(
                instance_id,
                {
                    "loader": tloader,
                    "mc_version": mc,
                    "loader_version": loader_ver,
                },
            )
            res = self._mod_repo.apply_loader_migration(
                instance_id=instance_id,
                target_loader=tloader,
                target_mc_version=mc,
                selected_items=selected_items,
                all_items=all_items,
                disable_unmatched=disable_unmatched,
                progress_cb=lambda msg, cur, tot: self._task_progress(
                    cancel_ev, msg, max(15, int((cur / max(1, tot)) * 95)), 100
                ),
                cancel_event=cancel_ev,
            )
            res["instance"] = updated_inst
            self._emit_instances_updated()
            return res
        except (InterruptedError, LaunchCancelledError):
            self._emit_instances_updated()
            return {"cancelled": True}
        finally:
            self._finish_task(cancel_ev)

    def find_mod_configs(
        self,
        instance_id: str,
        mod_filename: str = "",
        mod_name: str = "",
        mod_slug: str = "",
    ) -> dict[str, Any]:
        return mod_configs.find_mod_configs(
            self._instance_mgr,
            instance_id=instance_id,
            mod_filename=mod_filename,
            mod_name=mod_name,
            mod_slug=mod_slug,
        )

    def read_mod_config(self, instance_id: str, rel_path: str) -> dict[str, Any]:
        mc_dir = self._instance_mgr.get_mc_dir(instance_id)
        target = mod_configs._safe_config_path(mc_dir, rel_path)
        res = mod_configs.parse_config_file(target)
        res["rel_path"] = rel_path
        res["name"] = target.name
        res["suggestions"] = mod_configs.collect_instance_suggestions(mc_dir)
        if load_settings().get("translate_mod_configs", True):
            mod_configs.translate_parsed_config_ru(res)
        return res

    def save_mod_config(
        self,
        instance_id: str,
        rel_path: str,
        updates: dict[str, Any] | None = None,
        raw_text: str | None = None,
    ) -> dict[str, Any]:
        mc_dir = self._instance_mgr.get_mc_dir(instance_id)
        target = mod_configs._safe_config_path(mc_dir, rel_path)
        res = mod_configs.save_config_file(target, updates=updates, raw_text_override=raw_text)
        res["rel_path"] = rel_path
        res["name"] = target.name
        res["suggestions"] = mod_configs.collect_instance_suggestions(mc_dir)
        if load_settings().get("translate_mod_configs", True):
            mod_configs.translate_parsed_config_ru(res)
        return res

    def open_mod_config_file(self, instance_id: str, rel_path: str) -> None:
        mod_configs.open_mod_config_file(self._instance_mgr, instance_id, rel_path)

    # ---- Worlds, Backups, Servers, Screenshots & Packs ----

    def center_theme(self, importing):
        if not self._window:
            return None
        options = {} if importing else {"save_filename": "NovaTheme.json"}
        path = self._window.create_file_dialog(webview.OPEN_DIALOG if importing else webview.SAVE_DIALOG,
            file_types=("Nova Theme (*.json)",), **options)
        if not path:
            return None
        path = Path(path[0] if isinstance(path, (list,tuple)) else path)
        if importing:
            theme = center.theme(load_json(path, {}))
            if not theme:
                raise ValueError("Нет параметров темы")
            return self.save_settings(theme)
        center.save_json(path if path.suffix.lower()==".json" else Path(str(path)+".json"), center.theme(load_settings()))
        return True

    def center_monitor(self):
        return self._monitor.sample()

    def center_check_jars(self, instance_id):
        return center.check_jars(self._instance_mgr.get_mc_dir(instance_id))

    def center_history(self):
        rows = load_json(DATA_DIR / "sessions.json", [])
        return rows if isinstance(rows, list) else []

    def center_action(self, instance_id, action, arg="", other=""):
        mgr = self._instance_mgr
        if action == "list":
            return center.world_action(mgr.get_mc_dir(instance_id), action)
        ids = {instance_id}
        if action == "copy":
            ids.add(other)
        with self._task_lock:
            if ids.intersection(self._maintenance) or ids.intersection(self._launch_cancel_events) or ids.intersection(self._launcher.get_running_instances()):
                raise ValueError("Сначала остановите игру и дождитесь завершения операций")
            self._maintenance.update(ids)
        try:
            root = mgr.get_mc_dir(instance_id)
            if action in ("enable","disable"):
                return center.batch(mgr, instance_id, arg, action == "enable")
            if action == "restore":
                return world_tools.restore_world_backup(root, mgr.get_instance_dir(instance_id), arg)
            if action == "snapshot":
                library.checkpoint(mgr, instance_id, "До восстановления", filename)
                return mgr.restore_instance_snapshot(instance_id, arg)
            if action == "size":
                return sum(f.stat().st_size for f in center.child(root/"saves", arg).rglob("*") if f.is_file())
            return center.world_action(root, action, arg, mgr.get_mc_dir(other) if action=="copy" else None)
        finally:
            with self._task_lock:
                self._maintenance.difference_update(ids)
            if action in ("enable","disable","snapshot"):
                self._emit_instances_updated()

    def list_worlds(self, instance_id: str) -> list[dict[str, Any]]:
        return world_tools.list_worlds(
            self._instance_mgr.get_mc_dir(instance_id),
            self._instance_mgr.get_instance_dir(instance_id),
        )

    def create_world_backup(self, instance_id: str, world_folder: str) -> dict[str, Any]:
        return world_tools.create_world_backup(
            self._instance_mgr.get_mc_dir(instance_id),
            self._instance_mgr.get_instance_dir(instance_id),
            world_folder,
        )

    def list_world_backups(self, instance_id: str, world_folder: str = "") -> list[dict[str, Any]]:
        return world_tools.list_world_backups(
            self._instance_mgr.get_instance_dir(instance_id),
            world_folder,
        )

    def restore_world_backup(self, instance_id: str, filename: str) -> str:
        return self.center_action(instance_id, "restore", filename)

    def delete_world_backup(self, instance_id: str, filename: str) -> bool:
        world_tools.delete_world_backup(self._instance_mgr.get_instance_dir(instance_id), filename)
        return True

    def list_servers_with_ping(self, instance_id: str) -> list[dict[str, Any]]:
        servers = world_tools.list_servers(self._instance_mgr.get_mc_dir(instance_id))
        if not servers:
            return []
        with ThreadPoolExecutor(max_workers=min(8, len(servers))) as pool:
            pings = list(pool.map(lambda s: world_tools.ping_minecraft_server(s["ip"]), servers))
        for srv, ping in zip(servers, pings):
            srv["ping"] = ping
            if ping.get("favicon") and not srv.get("icon_data_url"):
                srv["icon_data_url"] = ping["favicon"]
        return servers

    def list_screenshots(self, instance_id: str) -> list[dict[str, Any]]:
        return world_tools.list_screenshots(self._instance_mgr.get_mc_dir(instance_id))

    def set_screenshot_as_banner(self, instance_id: str, image_path: str) -> dict[str, Any]:
        inst = self._instance_mgr.set_custom_banner(instance_id, image_path)
        self._emit_instances_updated()
        return inst

    def copy_image_to_clipboard(self, image_path: str) -> bool:
        """Copy an image file onto the Windows clipboard via PowerShell System.Windows.Forms."""
        import subprocess
        safe = str(Path(image_path).resolve()).replace("'", "''")
        ps = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "Add-Type -AssemblyName System.Drawing; "
            f"$img = [System.Drawing.Image]::FromFile('{safe}'); "
            "[System.Windows.Forms.Clipboard]::SetImage($img); "
            "$img.Dispose()"
        )
        subprocess.run(
            ["powershell", "-NoProfile", "-STA", "-Command", ps],
            check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return True

    def list_packs(self, instance_id: str, kind: str) -> list[dict[str, Any]]:
        self._instance_mgr.sync_prism_index(instance_id)
        items = world_tools.list_packs(self._instance_mgr.get_mc_dir(instance_id), kind)
        packs_db = self._instance_mgr.get_pack_records(instance_id)
        for item in items:
            fname = item["filename"]
            base = fname[: -len(".disabled")] if fname.endswith(".disabled") else fname
            meta = packs_db.get(f"{kind}:{base}") or packs_db.get(f"{kind}:{fname}") or {}
            src = meta.get("source", "local")
            pid = str(meta.get("project_id") or "")
            slug = str(meta.get("slug") or "")
            url = str(meta.get("project_url") or "")
            if not url:
                if src == "modrinth" and (slug or pid):
                    mr_t = "resourcepack" if kind == "resourcepack" else "shader"
                    url = f"https://modrinth.com/{mr_t}/{slug or pid}"
                elif src == "curseforge" and (slug or pid):
                    cf_s = "texture-packs" if kind == "resourcepack" else "shaders"
                    url = f"https://www.curseforge.com/minecraft/{cf_s}/{slug}" if slug else f"https://www.curseforge.com/projects/{pid}"
            if meta.get("project_name"):
                item["name"] = meta["project_name"]
            if not item.get("icon_url") and meta.get("icon_url"):
                item["icon_url"] = meta["icon_url"]
            item["source"] = src
            item["project_id"] = pid
            item["project_url"] = url
        return items

    def list_instance_snapshots(self, instance_id: str) -> list[dict[str, Any]]:
        return self._instance_mgr.list_instance_snapshots(instance_id)

    def create_instance_snapshot(self, instance_id: str, label: str = "") -> dict[str, Any]:
        return self._instance_mgr.create_instance_snapshot(instance_id, label)

    def restore_instance_snapshot(self, instance_id: str, filename: str) -> dict[str, Any]:
        return self.center_action(instance_id, "snapshot", filename)

    def delete_instance_snapshot(self, instance_id: str, filename: str) -> list[dict[str, Any]]:
        return self._instance_mgr.delete_instance_snapshot(instance_id, filename)

    def check_instance_mod_health(self, instance_id: str) -> dict[str, Any]:
        return self._mod_repo.check_instance_mod_health(instance_id)

    def install_missing_dependencies(self, instance_id: str, dep_ids: list[str]) -> dict[str, Any]:
        self._emit_progress("Установка зависимостей...", 25, 100)
        try:
            res = self._mod_repo.install_missing_dependencies(
                instance_id,
                dep_ids,
                progress_cb=lambda msg: self._emit_progress(msg, 65, 100),
            )
            self._emit_instances_updated()
            return res
        finally:
            self._emit_progress("", 0, 0)

    def toggle_pack(self, instance_id: str, kind: str, filename: str) -> list[dict[str, Any]]:
        world_tools.toggle_pack(self._instance_mgr.get_mc_dir(instance_id), kind, filename)
        return self.list_packs(instance_id, kind)

    def move_resourcepack_priority(self, instance_id: str, filename: str, direction: int) -> list[dict[str, Any]]:
        world_tools.move_resourcepack_priority(self._instance_mgr.get_mc_dir(instance_id), filename, direction)
        return self.list_packs(instance_id, "resourcepack")

    def delete_pack(self, instance_id: str, kind: str, filename: str) -> list[dict[str, Any]]:
        world_tools.delete_pack(self._instance_mgr.get_mc_dir(instance_id), kind, filename)
        return self.list_packs(instance_id, kind)

    def pick_and_export_mrpack(self, instance_id: str) -> str:
        if not self._window:
            return ""
        inst = self._instance_mgr.get_instance(instance_id)
        safe_name = "".join(c if c.isalnum() or c in " -_" else "_" for c in inst["name"]).strip() or "modpack"
        res = self._window.create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename=f"{safe_name}.mrpack",
            file_types=("Modrinth Modpack (*.mrpack)", "All files (*.*)"),
        )
        if not res:
            return ""
        dest = res[0] if isinstance(res, (list, tuple)) else res
        if not dest.lower().endswith(".mrpack"):
            dest += ".mrpack"
        return self._instance_mgr.export_mrpack(instance_id, dest)

    def analyze_crash(self, instance_id: str = "") -> dict[str, Any]:
        iid = instance_id
        if not iid:
            instances = self._instance_mgr.list_instances()
            if not instances:
                return {"found": False, "summary": "Нет сборок для анализа.", "issues": [], "report_name": ""}
            instances.sort(key=lambda x: x.get("last_played", 0), reverse=True)
            iid = instances[0]["id"]
        mc_dir = self._instance_mgr.get_mc_dir(iid)
        lines = list(self._launcher.last_logs.get(iid, []))
        return analyze_crash(mc_dir, lines)

    def list_installed_javas(self) -> list[dict[str, Any]]:
        return self._launcher.list_installed_javas()

    def delete_java_runtime(self, runtime_name: str) -> list[dict[str, Any]]:
        return self._launcher.delete_java_runtime(runtime_name)

    # ---- App Auto-Updater ----

    def check_app_update(self, force: bool = False) -> dict[str, Any]:
        return app_updater.check_for_update(APP_VERSION, force=bool(force), channel=load_settings().get("release_channel","stable"))

    def library_releases(self):
        return app_updater.releases()

    def install_app_update(self, release_info: dict[str, Any] | None = None) -> bool:
        def _worker() -> None:
            def _on_prog(pct: float, stage: str, detail: str) -> None:
                self._eval(
                    f"window.novaOnUpdateProgress({pct:.1f}, {json.dumps(stage)}, {json.dumps(detail)})"
                )

            try:
                tag = (release_info or {}).get("tag_name","")
                info = app_updater.check_for_update(APP_VERSION, force=True, tag=tag)
                if not info.get("ok"):
                    raise ValueError(info.get("error"))
                res = app_updater.download_and_apply_update(
                    release_info=info,
                    on_progress=_on_prog,
                    on_exit_request=lambda: threading.Timer(0.25, self.exit_app).start(),
                )
                self._eval(f"window.novaOnUpdateStarted({json.dumps(res)})")
            except Exception as exc:
                self._eval(f"window.novaOnUpdateError({json.dumps(str(exc))})")

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def force_app_update(self) -> bool:
        def _worker() -> None:
            def _on_prog(pct: float, stage: str, detail: str) -> None:
                self._eval(
                    f"window.novaOnUpdateProgress({pct:.1f}, {json.dumps(stage)}, {json.dumps(detail)})"
                )

            try:
                res = app_updater.force_update_from_main(
                    on_progress=_on_prog,
                    on_exit_request=lambda: threading.Timer(0.25, self.exit_app).start(),
                )
                self._eval(f"window.novaOnUpdateStarted({json.dumps(res)})")
            except Exception as exc:
                self._eval(f"window.novaOnUpdateError({json.dumps(str(exc))})")

        threading.Thread(target=_worker, daemon=True).start()
        return True

    def open_external_url(self, url: str) -> bool:
        target = str(url or "").strip()
        if target.startswith(("https://", "http://")):
            os.startfile(target)
            return True
        return False

    def get_media_embed_url(self, video_id: str) -> str:
        return get_youtube_embed_url(video_id)

    # ---- Smart Presets ----

    def list_presets(self) -> list[dict[str, Any]]:
        return self._preset_mgr.list_presets()

    def create_preset(self, name: str, description: str = "", cover: str = "violet", icon: str = "prism") -> dict[str, Any]:
        return self._preset_mgr.create_preset(name, description, cover, icon)

    def delete_preset(self, preset_id: str) -> list[dict[str, Any]]:
        return self._preset_mgr.delete_preset(preset_id)

    def add_mod_to_preset(self, preset_id: str, mod_item: dict[str, Any]) -> dict[str, Any]:
        return self._preset_mgr.add_mod(preset_id, mod_item)

    def remove_mod_from_preset(self, preset_id: str, source: str, project_id: str) -> dict[str, Any]:
        return self._preset_mgr.remove_mod(preset_id, source, project_id)

    def save_instance_as_preset(self, instance_id: str, name: str = "", description: str = "") -> dict[str, Any]:
        return self._preset_mgr.save_instance_as_preset(instance_id, name, description)

    def resolve_preset(self, preset_id: str, preferred_mc: str = "", preferred_loader: str = "") -> dict[str, Any]:
        return self._preset_mgr.resolve_preset(preset_id, preferred_mc, preferred_loader)

    def deploy_preset(
        self,
        preset_id: str,
        instance_name: str = "",
        target_instance_id: str = "",
        mc_version: str = "",
        loader: str = "",
        loader_version: str = "",
        cover: str = "",
        icon: str = "",
    ) -> dict[str, Any]:
        cancel_ev = threading.Event()
        self._task_progress(cancel_ev, "Развёртывание пресета...", 10, 100)
        try:
            res = self._preset_mgr.deploy_preset(
                preset_id=preset_id,
                instance_name=instance_name,
                target_instance_id=target_instance_id,
                mc_version=mc_version,
                loader=loader,
                loader_version=loader_version,
                cover=cover,
                icon=icon,
                progress_cb=partial(self._task_progress, cancel_ev),
                cancel_event=cancel_ev,
            )
            self._emit_instances_updated()
            return res
        except (InterruptedError, LaunchCancelledError):
            self._emit_instances_updated()
            return {"cancelled": True, "installed": [], "skipped": []}
        finally:
            self._finish_task(cancel_ev)

    # ---- Launch & Process Control ----

    def cancel_active_task(self) -> bool:
        with self._task_lock:
            event = next(reversed(self._tasks), None)
            if event is None:
                return False
            event.set()
        self._emit_progress("", 0, 0, force=True)
        return True

    def cancel_instance_launch(self, instance_id: str) -> bool:
        with self._task_lock:
            event = self._launch_cancel_events.get(instance_id)
            if event is None:
                return False
            event.set()
        self._emit_progress("", 0, 0, force=True)
        return True

    def launch_instance(
        self,
        instance_id: str,
        quick_play_world: str = "",
        quick_play_server: str = "",
    ) -> bool:
        with self._task_lock:
            if instance_id in self._maintenance or instance_id in self._launch_cancel_events or instance_id in self._launcher.get_running_instances():
                return False
            cancel_ev = threading.Event()
            self._launch_cancel_events[instance_id] = cancel_ev
            self._manual_stops.discard(instance_id)
            self._last_launch_opts[instance_id] = (quick_play_world, quick_play_server)

        try:
            inst = self._instance_mgr.get_instance(instance_id)
            detail = f"Играет в {inst['name']}"
            state = f"Minecraft {inst['mc_version']} · {inst.get('loader', 'vanilla').capitalize()}"
            self._discord.set_activity(detail, state, start_timestamp=int(time.time()))
        except Exception:
            pass

        def finish_preparation() -> None:
            # The game may exit after a new launch of the same instance has begun.
            with self._task_lock:
                if self._launch_cancel_events.get(instance_id) is not cancel_ev:
                    return
                del self._launch_cancel_events[instance_id]
            self._finish_task(cancel_ev)
            self._emit_instances_updated()

        def runner() -> None:
            try:
                self._task_progress(cancel_ev, "Подготовка запуска...", 5, 100)
                if load_settings().get("nova_backup"):
                    root = self._instance_mgr.get_mc_dir(instance_id)
                    worlds = self.list_worlds(instance_id)
                    for n, world in enumerate(worlds):
                        if cancel_ev.is_set():
                            raise InterruptedError()
                        self._task_progress(cancel_ev, "ZIP · " + world["folder"], n, len(worlds))
                        world_tools.create_world_backup(root, root.parent, world["folder"])
                if cancel_ev.is_set():
                    raise InterruptedError()
                self._launcher.launch_instance(
                    instance_id=instance_id,
                    progress_cb=partial(self._task_progress, cancel_ev),
                    log_cb=self._emit_log,
                    exit_cb=lambda code, secs: self._on_game_exit(instance_id, code, secs),
                    started_cb=finish_preparation,
                    cancel_event=cancel_ev,
                    quick_play_world=quick_play_world,
                    quick_play_server=quick_play_server,
                )
            except (LaunchCancelledError, InterruptedError):
                self._emit_log("[NovaPrism] Запуск / установка прерваны пользователем.")
                self._emit_toast("Запуск прерван", "info")
                if not self._launcher.get_running_instances():
                    self._discord.set_activity("В меню лаунчера", "Выбирает сборку")
            except Exception as exc:
                self._emit_log(f"[NovaPrism] ОШИБКА: {exc}")
                self._emit_toast(str(exc), "error")
                if not self._launcher.get_running_instances():
                    self._discord.set_activity("В меню лаунчера", "Выбирает сборку")
            finally:
                finish_preparation()

        threading.Thread(target=runner, daemon=True).start()
        self._emit_instances_updated()
        return True

    def _on_game_exit(self, instance_id: str, code: int, elapsed_secs: int) -> None:
        was_manual = instance_id in self._manual_stops
        self._manual_stops.discard(instance_id)
        try:
            center.record_session(instance_id, elapsed_secs, code, was_manual)
        except OSError as exc:
            self._emit_log(str(exc))
        self._emit_log(f"[NovaPrism] Процесс игры завершён (код {code}, сессия {elapsed_secs} сек).")
        if not self._launcher.get_running_instances():
            self._discord.set_activity("В меню лаунчера", "Выбирает сборку")
        if code != 0 and not was_manual:
            self._emit_toast(f"Игра завершилась с кодом {code}. Проверьте вкладку «Консоль».", "error")
            try:
                mc_dir = self._instance_mgr.get_mc_dir(instance_id)
                lines = list(self._launcher.last_logs.get(instance_id, []))
                report = analyze_crash(mc_dir, lines)
                if report.get("found") or report.get("issues"):
                    self._eval(f"window.novaOnCrashReport({json.dumps(report)})")
            except Exception:
                pass
        self._emit_instances_updated()

    def stop_instance(self, instance_id: str, force: bool = False) -> bool:
        self._manual_stops.add(instance_id)
        ok = self._launcher.stop_instance(instance_id, force=bool(force))
        if not ok:
            self._manual_stops.discard(instance_id)
        self._emit_instances_updated()
        return ok

    def restart_instance(self, instance_id: str) -> bool:
        def _worker() -> None:
            try:
                self._emit_progress("Перезапуск сборки...", 35, 100)
                self._manual_stops.add(instance_id)
                self._launcher.stop_instance(instance_id, force=True)
                if not self._launcher.wait_instance_exit(instance_id, timeout_s=6.0):
                    self._manual_stops.discard(instance_id)
                    raise RuntimeError("Игра не завершилась за 6 секунд. Повторите перезапуск.")
                self._emit_instances_updated()
                time.sleep(0.35)
                qw, qs = self._last_launch_opts.get(instance_id, ("", ""))
                if not self.launch_instance(instance_id, qw, qs):
                    self._emit_progress("", 0, 0)
            except Exception as exc:
                self._emit_progress("", 0, 0)
                self._emit_toast(str(exc), "error")

        threading.Thread(target=_worker, daemon=True).start()
        return True

    # ---- System Tray (WinForms NotifyIcon + Styled WebView2 Popup Menu) ----

    def tray_get_state(self) -> dict[str, Any]:
        s = load_settings()
        return {
            "lang": get_effective_language(s),
            "accent": s.get("accent", "emerald"),
            "custom_accent": s.get("custom_accent", "#10b981"),
            "custom_accent_2": s.get("custom_accent_2", "#38bdf8"),
            "discord_rpc": bool(s.get("discord_rpc", True)),
            "running": self._launcher.get_running_instances(),
            "instances": self._instance_mgr.list_instances(),
        }

    def tray_hide(self) -> None:
        if not self._tray_window:
            return

        def _hide() -> None:
            try:
                native = getattr(self._tray_window, "native", None)
                if native is not None:
                    native.Hide()
                else:
                    self._tray_window.hide()
            except Exception:
                pass

        self._invoke_ui(_hide)

    def tray_action(self, action: str, arg: str = "") -> None:
        if action == "toggle_rpc":
            cur = bool(load_settings().get("discord_rpc", True))
            updated = self.save_settings({"discord_rpc": not cur})
            self._eval(f"window.novaOnSettingsUpdated({json.dumps(updated)})")
            if self._tray_window:
                payload = json.dumps(self.tray_get_state())
                threading.Thread(
                    target=lambda: self._tray_window and self._tray_window.evaluate_js(f"window.novaTrayRender({payload})"),
                    daemon=True,
                ).start()
            return

        self.tray_hide()
        if action == "open_view":
            self.restore_from_tray(arg)
        elif action == "launch" and arg:
            self.launch_instance(arg)
        elif action == "stop" and arg:
            self.stop_instance(arg)
        elif action == "open_instances_dir":
            try:
                os.startfile(str(INSTANCES_DIR))
            except Exception:
                pass
        elif action == "exit":
            self.exit_app()

    def _ensure_tray_popup_chrome(self) -> None:
        if self._tray_popup_styled or not self._tray_window:
            return
        native = getattr(self._tray_window, "native", None)
        if native is None:
            return
        try:
            from System import EventHandler
            native.ShowInTaskbar = False
            native.TopMost = True
            hwnd = native.Handle.ToInt32()
            ex = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
            ctypes.windll.user32.SetWindowLongW(hwnd, -20, ex | 0x00000080)  # WS_EX_TOOLWINDOW
            pref = ctypes.c_int(2)  # DWMWCP_ROUND
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), 4)
            border = ctypes.c_int(0x00443227)  # Dark slate DWM border
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border), 4)

            def on_deact(_s: Any, _e: Any) -> None:
                if time.monotonic() - self._tray_shown_at > 0.25:
                    self.tray_hide()

            h_deact = EventHandler(on_deact)
            native.Deactivate += h_deact
            self._tray_keepalive.append(h_deact)
            self._tray_popup_styled = True
        except Exception:
            pass

    def tray_resize(self, content_h: int) -> None:
        if not self._tray_window:
            return
        popup_w = 290
        target_h = max(320, min(int(content_h or 420), 620))

        def _resize() -> None:
            try:
                from System.Drawing import Point, Size
                from System.Windows.Forms import Cursor, Screen

                native = getattr(self._tray_window, "native", None)
                if native is None:
                    return
                pt = Cursor.Position
                wa = Screen.FromPoint(pt).WorkingArea
                scale = float(native.DeviceDpi or 96) / 96.0
                phys_h = int(round(target_h * scale))
                phys_w = int(round(popup_w * scale))
                prev_bottom = native.Location.Y + native.ClientSize.Height
                native.ClientSize = Size(phys_w, phys_h)
                cur_loc = native.Location
                x = max(wa.Left + 8, min(cur_loc.X, wa.Right - phys_w - 8))
                y = max(wa.Top + 8, min(prev_bottom - phys_h, wa.Bottom - phys_h - 8))
                native.Location = Point(x, y)
            except Exception:
                pass

        self._invoke_ui(_resize)

    def show_tray_popup(self) -> None:
        if not self._tray_window:
            return
        state_payload = self.tray_get_state()
        inst_count = len(state_payload.get("instances", []))
        popup_w = 290
        popup_h = 414 if inst_count == 0 else 434 + min(4, inst_count) * 36

        def _show() -> None:
            try:
                from System.Drawing import Point, Size
                from System.Windows.Forms import Cursor, Screen

                self._ensure_tray_popup_chrome()
                native = getattr(self._tray_window, "native", None)
                pt = Cursor.Position
                wa = Screen.FromPoint(pt).WorkingArea
                scale = float(getattr(native, "DeviceDpi", 96) or 96) / 96.0
                phys_w = int(round(popup_w * scale))
                phys_h = int(round(popup_h * scale))
                x = max(wa.Left + 8, min(pt.X - phys_w + 26, wa.Right - phys_w - 8))
                y = pt.Y - phys_h - 10
                if y < wa.Top + 8:
                    y = min(pt.Y + 10, wa.Bottom - phys_h - 8)

                self._tray_shown_at = time.monotonic()
                if native is not None:
                    native.TopMost = True
                    native.ClientSize = Size(phys_w, phys_h)
                    native.Location = Point(x, y)
                    ctypes.windll.user32.SetForegroundWindow(native.Handle.ToInt32())
                    native.Show()
                    native.Location = Point(x, y)
                    native.BringToFront()
                    native.Activate()
                    ctypes.windll.user32.SetForegroundWindow(native.Handle.ToInt32())
                else:
                    self._tray_window.show()
            except Exception:
                pass

        self._invoke_ui(_show)

        def _push_js() -> None:
            try:
                self._tray_window.evaluate_js(f"window.novaTrayRender({json.dumps(state_payload)})")
            except Exception:
                pass

        threading.Thread(target=_push_js, daemon=True).start()

    def hide_to_tray(self) -> None:
        if self._tray_icon is not None:
            try:
                def _show_tip() -> None:
                    self._tray_icon.Visible = True
                    if not self._tray_notified:
                        self._tray_notified = True
                        from System.Windows.Forms import ToolTipIcon
                        # ToolTipIcon.None renders the app's own icon instead of Windows' blue (i) icon
                        self._tray_icon.ShowBalloonTip(
                            2000,
                            APP_NAME,
                            "Лаунчер свёрнут в трей. ПКМ по иконке — быстрое меню.",
                            getattr(ToolTipIcon, "None"),
                        )
                self._invoke_ui(_show_tip)
            except Exception:
                pass
        if self._window:
            self._window.hide()

    def restore_from_tray(self, view_name: str = "") -> None:
        if not self._window:
            return

        def _restore() -> None:
            try:
                from System.Windows.Forms import FormWindowState
                native = getattr(self._window, "native", None)
                self._window.show()
                if native is not None:
                    native.Visible = True
                    if native.WindowState == FormWindowState.Minimized:
                        native.WindowState = FormWindowState.Normal
                    native.Show()
                    native.BringToFront()
                    prev_top = bool(native.TopMost)
                    native.TopMost = True
                    native.TopMost = prev_top
                    native.Activate()
                    try:
                        hwnd = native.Handle.ToInt32()
                        ctypes.windll.user32.ShowWindow(hwnd, 9 if native.WindowState == FormWindowState.Normal else 5)
                        ctypes.windll.user32.SetForegroundWindow(hwnd)
                    except Exception:
                        pass
            except Exception:
                pass

        self._invoke_ui(_restore)
        if view_name:
            threading.Timer(0.12, lambda: self._eval(f"window.novaSwitchView({json.dumps(view_name)})")).start()

    def exit_app(self) -> None:
        self._allow_exit = True
        self._discord.disconnect()
        self.dispose_tray()

        def _close_all() -> None:
            for win in (self._tray_window, self._window):
                if win is not None:
                    try:
                        win.destroy()
                    except Exception:
                        pass

        self._invoke_ui(_close_all)

    def dispose_tray(self) -> None:
        if self._tray_icon is None:
            return

        def _dispose() -> None:
            try:
                if self._tray_icon is not None:
                    self._tray_icon.Visible = False
                    self._tray_icon.Dispose()
            except Exception:
                pass

        self._invoke_ui(_dispose)
        self._tray_icon = None
        self._tray_keepalive.clear()

    def setup_tray(self) -> None:
        """Create WinForms NotifyIcon wired to the custom WebView2 tray popup."""
        def _build() -> None:
            try:
                from System import EventHandler
                from System.Drawing import Icon as DotNetIcon, Size, SystemIcons
                from System.Windows.Forms import MouseButtons, MouseEventHandler, NotifyIcon

                ni = NotifyIcon()
                if APP_ICO.exists():
                    try:
                        ni.Icon = DotNetIcon(str(APP_ICO), Size(32, 32))
                    except Exception:
                        ni.Icon = DotNetIcon(str(APP_ICO))
                else:
                    ni.Icon = SystemIcons.Application
                ni.Text = f"{APP_NAME} · by Levas_Ananas"
                ni.Visible = True

                def on_dbl(_s: Any, _e: Any) -> None:
                    self.restore_from_tray()

                def on_mouse_up(_s: Any, e: Any) -> None:
                    if e.Button == MouseButtons.Right:
                        self.show_tray_popup()
                    elif e.Button == MouseButtons.Left:
                        self.restore_from_tray()

                h_dbl = EventHandler(on_dbl)
                h_up = MouseEventHandler(on_mouse_up)
                ni.DoubleClick += h_dbl
                ni.MouseUp += h_up

                self._tray_icon = ni
                self._tray_keepalive.extend([h_dbl, h_up])
            except Exception:
                pass

        self._invoke_ui(_build)


def main() -> None:
    lock = _acquire_single_instance()
    if lock is None:
        return
    h_mutex, h_show_ev = lock
    stop_wake = threading.Event()

    _set_app_user_model_id()
    api = NovaAPI()

    if h_show_ev:
        k32 = _setup_k32()

        def _watch_wake() -> None:
            while not stop_wake.is_set():
                try:
                    res = k32.WaitForSingleObject(h_show_ev, 400)
                    if res == 0 and not stop_wake.is_set():
                        api.restore_from_tray("")
                except Exception:
                    time.sleep(0.25)

        threading.Thread(target=_watch_wake, daemon=True).start()
    window = webview.create_window(
        title=APP_NAME,
        url=UI_INDEX.as_uri(),
        js_api=api,
        width=1260,
        height=780,
        min_size=(980, 620),
        frameless=False,
        easy_drag=False,
        background_color="#090c12",
    )
    tray_window = webview.create_window(
        title="NovaPrism Tray",
        url=UI_TRAY.as_uri(),
        js_api=api,
        width=282,
        height=440,
        frameless=True,
        on_top=True,
        hidden=True,
        resizable=False,
        background_color="#0a0e17",
    )
    api.attach_window(window)
    api.attach_tray_window(tray_window)

    def on_shown() -> None:
        _install_native_window_chrome(window)
        _apply_window_icon(window)
        api.setup_tray()

    def on_tray_closing() -> bool | None:
        if not api._allow_exit:
            api.tray_hide()
            return False
        return None

    def on_closing() -> bool | None:
        if not api._allow_exit and load_settings().get("minimize_to_tray", True):
            api.hide_to_tray()
            return False
        if api._allow_exit:
            return None
        # Even when minimize_to_tray is disabled, destroy hidden tray popup cleanly
        api._allow_exit = True
        try:
            tray_window.destroy()
        except Exception:
            pass
        return None

    def on_closed() -> None:
        api._discord.disconnect()
        api.dispose_tray()

    window.events.shown += on_shown
    window.events.closing += on_closing
    window.events.closed += on_closed
    tray_window.events.closing += on_tray_closing
    try:
        webview.start(gui="edgechromium", debug=False, icon=str(APP_ICO) if APP_ICO.exists() else None)
    finally:
        stop_wake.set()
        try:
            k32_rel = _setup_k32()
            if h_show_ev:
                k32_rel.SetEvent(h_show_ev)
                k32_rel.CloseHandle(h_show_ev)
            if h_mutex:
                k32_rel.CloseHandle(h_mutex)
        except Exception:
            pass


if __name__ == "__main__":
    main()
