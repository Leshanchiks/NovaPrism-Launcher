"""Minecraft version management, mod loader installer, auto Java runtime, and game process runner."""

from __future__ import annotations

from collections import deque
import json
import shlex
import shutil
import subprocess
import threading
import time
from .library import Sessions, checkpoint
from pathlib import Path
from typing import Any, Callable

import minecraft_launcher_lib as mll

from .accounts import AccountManager
from .config import CACHE_DIR, SHARED_MC_DIR, load_json, load_settings, save_json
from .instances import InstanceManager
from .mod_sources import ModRepository

VERSION_CACHE_PATH = CACHE_DIR / "mc_versions.json"
VERSION_CACHE_TTL = 3600  # 1 hour


class LaunchCancelledError(Exception):
    """Raised when instance preparation or launch is cancelled."""


def ensure_shared_junctions(mc_dir: Path) -> None:
    """Link shared assets, libraries, versions, and runtime folders via Windows NTFS junctions."""
    SHARED_MC_DIR.mkdir(parents=True, exist_ok=True)
    for folder in ("assets", "libraries", "versions", "runtime"):
        shared_target = SHARED_MC_DIR / folder
        shared_target.mkdir(parents=True, exist_ok=True)
        link_path = mc_dir / folder
        if link_path.exists():
            continue
        # Only create junction if path does not exist yet
        res = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link_path), str(shared_target)],
            capture_output=True,
            text=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if res.returncode != 0 and not link_path.exists():
            link_path.mkdir(parents=True, exist_ok=True)


class GameLauncher:
    """Orchestrates installing Java, Minecraft, Mod Loaders, and running the game process."""

    def __init__(
        self,
        instance_mgr: InstanceManager,
        account_mgr: AccountManager,
        mod_repo: ModRepository,
    ) -> None:
        self.instance_mgr = instance_mgr
        self.account_mgr = account_mgr
        self.mod_repo = mod_repo
        self.sessions = Sessions()
        self.running_processes: dict[str, subprocess.Popen[str]] = {}
        self.last_logs: dict[str, deque[str]] = {}

    def get_minecraft_versions(self, include_snapshots: bool = False) -> list[dict[str, str]]:
        """Fetch Mojang version list with local short-lived caching."""
        cached = load_json(VERSION_CACHE_PATH, {})
        if not isinstance(cached, dict):
            cached = {}
        now = time.time()
        versions = cached.get("versions")
        if not isinstance(versions, list):
            versions = []
        versions = [v for v in versions if isinstance(v, dict) and v.get("id") and v.get("type")]
        fetched = cached.get("fetched_at", 0)
        if not versions or not isinstance(fetched, (int, float)) or now - fetched > VERSION_CACHE_TTL:
            try:
                fresh = [{"id": v["id"], "type": v["type"]} for v in mll.utils.get_version_list()]
                if not any(v["type"] == "release" for v in fresh):
                    raise ValueError("В списке Minecraft нет релизов")
            except Exception:
                if not versions:
                    raise
                # Keep the old timestamp so the next request can retry.
            else:
                versions = fresh
                try:
                    save_json(VERSION_CACHE_PATH, {"fetched_at": now, "versions": versions})
                except OSError:
                    pass  # The downloaded list is usable even if the cache is read-only.

        if include_snapshots:
            return [v for v in versions if v["type"] in ("release", "snapshot")]
        return [v for v in versions if v["type"] == "release"]

    def get_loader_versions(self, loader: str, mc_version: str) -> list[str]:
        """Return available loader versions for the given loader and Minecraft version."""
        clean_loader = loader.lower().strip()
        if clean_loader == "vanilla" or not mc_version:
            return []
        try:
            ml = mll.mod_loader.get_mod_loader(clean_loader)
            versions = ml.get_loader_versions(mc_version, True)
            if not versions:
                versions = ml.get_loader_versions(mc_version, False)
            return versions[:40]
        except Exception:
            return []

    def _check_cancel(self, cancel_event: threading.Event | None) -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise LaunchCancelledError("Операция прервана пользователем.")

    def _make_callback(
        self,
        progress_cb: Callable[[str, int, int], None] | None,
        cancel_event: threading.Event | None = None,
    ) -> dict[str, Any]:
        state = {"status": "", "max": 100, "progress": 0}

        def set_status(text: str) -> None:
            self._check_cancel(cancel_event)
            state["status"] = text
            if progress_cb:
                progress_cb(state["status"], state["progress"], state["max"])

        def set_progress(val: int) -> None:
            self._check_cancel(cancel_event)
            state["progress"] = val
            if progress_cb:
                progress_cb(state["status"], state["progress"], state["max"])

        def set_max(val: int) -> None:
            self._check_cancel(cancel_event)
            state["max"] = max(1, val)
            if progress_cb:
                progress_cb(state["status"], state["progress"], state["max"])

        return {"setStatus": set_status, "setProgress": set_progress, "setMax": set_max}

    def ensure_java_runtime(
        self,
        mc_version: str,
        mc_dir: Path,
        inst: dict[str, Any],
        settings: dict[str, Any],
        progress_cb: Callable[[str, int, int], None] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> str:
        """Resolve or automatically install the Mojang JVM runtime required by mc_version."""
        self._check_cancel(cancel_event)
        custom_inst_java = (inst.get("java_path") or "").strip()
        if custom_inst_java and Path(custom_inst_java).exists():
            return custom_inst_java

        if settings.get("java_mode") == "custom":
            custom_global = (settings.get("custom_java_path") or "").strip()
            if custom_global and Path(custom_global).exists():
                return custom_global

        # Determine exact Mojang JVM runtime name from installed version json
        runtime_info = None
        try:
            runtime_info = mll.runtime.get_version_runtime_information(mc_version, str(mc_dir))
        except Exception:
            runtime_info = None

        jvm_name = runtime_info["name"] if runtime_info else "java-runtime-delta"
        exe_path = mll.runtime.get_executable_path(jvm_name, str(mc_dir))
        if exe_path and Path(exe_path).exists():
            return exe_path

        self._check_cancel(cancel_event)
        if progress_cb:
            progress_cb(f"Загрузка Java ({jvm_name})...", 0, 100)
        cb = self._make_callback(progress_cb, cancel_event)
        mll.runtime.install_jvm_runtime(jvm_name, str(mc_dir), callback=cb)
        self._check_cancel(cancel_event)
        exe_path = mll.runtime.get_executable_path(jvm_name, str(mc_dir))
        if not exe_path:
            raise RuntimeError(f"Не удалось установить Java Runtime ({jvm_name}).")
        return exe_path

    def _is_version_ready(self, version_id: str, mc_dir: Path) -> bool:
        """Check locally if version JSON, client JAR, libraries, and assets are already present."""
        if not version_id:
            return False
        ver_json = mc_dir / "versions" / version_id / f"{version_id}.json"
        if not ver_json.is_file():
            return False
        try:
            data = json.loads(ver_json.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False

        inherits = data.get("inheritsFrom")
        if inherits:
            parent_json = mc_dir / "versions" / inherits / f"{inherits}.json"
            if not parent_json.is_file():
                return False
            try:
                data = mll.install.inherit_json(data, str(mc_dir))
            except (OSError, ValueError, KeyError):
                return False

        target_id = data.get("id") or version_id
        client_jar = mc_dir / "versions" / target_id / f"{target_id}.jar"
        if not client_jar.is_file() or client_jar.stat().st_size == 0:
            if not inherits:
                return False
            parent_jar = mc_dir / "versions" / inherits / f"{inherits}.jar"
            if not parent_jar.is_file() or parent_jar.stat().st_size == 0:
                return False

        idx_id = (data.get("assetIndex") or {}).get("id")
        if idx_id:
            idx_path = mc_dir / "assets" / "indexes" / f"{idx_id}.json"
            if not idx_path.is_file():
                return False
            try:
                objs = json.loads(idx_path.read_text(encoding="utf-8")).get("objects", {})
                obj_dir = mc_dir / "assets" / "objects"
                for obj in objs.values():
                    h = obj.get("hash", "")
                    if h and not (obj_dir / h[:2] / h).is_file():
                        return False
            except (OSError, ValueError, TypeError):
                return False

        libs_dir = mc_dir / "libraries"
        for lib in data.get("libraries", []):
            if "rules" in lib and not mll.install.parse_rule_list(lib["rules"], {}):
                continue
            art = ((lib.get("downloads") or {}).get("artifact") or {})
            rel = art.get("path")
            if not rel and lib.get("name"):
                parts = lib["name"].split(":")
                if len(parts) >= 3:
                    grp = parts[0].replace(".", "/")
                    name = parts[1]
                    ver_part = parts[2]
                    ver = ver_part.split("@")[0]
                    ext = ver_part.split("@")[1] if "@" in ver_part else "jar"
                    cls = ""
                    if len(parts) > 3:
                        cls_part = parts[3]
                        cls = f"-{cls_part.split('@')[0]}"
                        if "@" in cls_part:
                            ext = cls_part.split("@")[1]
                    rel = f"{grp}/{name}/{ver}/{name}-{ver}{cls}.{ext}"
            if rel and not (libs_dir / rel).is_file():
                return False

        return True

    def prepare_instance(
        self,
        instance_id: str,
        progress_cb: Callable[[str, int, int], None] | None = None,
        log_cb: Callable[[str], None] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> tuple[str, str]:
        """Install/verify Vanilla MC, Java Runtime, and selected Mod Loader. Returns (version_id, java_exe)."""
        self._check_cancel(cancel_event)
        inst = self.instance_mgr.get_instance(instance_id)
        settings = load_settings()
        mc_dir = self.instance_mgr.get_mc_dir(instance_id)
        ensure_shared_junctions(mc_dir)

        mc_version = inst["mc_version"]
        loader = (inst.get("loader") or "vanilla").lower()
        loader_version = (inst.get("loader_version") or "").strip()
        cb = self._make_callback(progress_cb, cancel_event)

        if loader == "vanilla":
            if self._is_version_ready(mc_version, mc_dir):
                if log_cb:
                    log_cb(f"[NovaPrism] Файлы Minecraft {mc_version} готовы — быстрый запуск.")
            else:
                if log_cb:
                    log_cb(f"[NovaPrism] Загрузка файлов Minecraft {mc_version}...")
                if progress_cb:
                    progress_cb(f"Установка Minecraft {mc_version}...", 0, 100)
                mll.install.install_minecraft_version(mc_version, str(mc_dir), callback=cb)

            self._check_cancel(cancel_event)
            java_exe = self.ensure_java_runtime(mc_version, mc_dir, inst, settings, progress_cb, cancel_event=cancel_event)
            if log_cb:
                log_cb(f"[NovaPrism] Java: {java_exe}")
            launch_version = mc_version
        else:
            ml = mll.mod_loader.get_mod_loader(loader)
            if not loader_version:
                loader_version = ml.get_latest_loader_version(mc_version)
                self.instance_mgr.update_instance(instance_id, {"loader_version": loader_version})

            installed_ver = ml.get_installed_version(mc_version, loader_version)
            if self._is_version_ready(installed_ver, mc_dir):
                if log_cb:
                    log_cb(f"[NovaPrism] Файлы {loader.capitalize()} ({installed_ver}) готовы — быстрый запуск.")
                self._check_cancel(cancel_event)
                java_exe = self.ensure_java_runtime(mc_version, mc_dir, inst, settings, progress_cb, cancel_event=cancel_event)
                if log_cb:
                    log_cb(f"[NovaPrism] Java: {java_exe}")
            else:
                if not self._is_version_ready(mc_version, mc_dir):
                    if log_cb:
                        log_cb(f"[NovaPrism] Загрузка файлов Minecraft {mc_version}...")
                    if progress_cb:
                        progress_cb(f"Установка Minecraft {mc_version}...", 0, 100)
                    mll.install.install_minecraft_version(mc_version, str(mc_dir), callback=cb)

                self._check_cancel(cancel_event)
                java_exe = self.ensure_java_runtime(mc_version, mc_dir, inst, settings, progress_cb, cancel_event=cancel_event)
                if log_cb:
                    log_cb(f"[NovaPrism] Java: {java_exe}")

                ver_json = mc_dir / "versions" / installed_ver / f"{installed_ver}.json"
                if not ver_json.exists():
                    self._check_cancel(cancel_event)
                    if progress_cb:
                        progress_cb(f"Установка {loader.capitalize()} {loader_version}...", 0, 100)
                    if log_cb:
                        log_cb(f"[NovaPrism] Установка {loader.capitalize()} {loader_version} для MC {mc_version}...")
                    installed_ver = ml.install(
                        mc_version,
                        str(mc_dir),
                        loader_version=loader_version,
                        callback=cb,
                        java=java_exe,
                    )
                else:
                    if progress_cb:
                        progress_cb(f"Проверка {loader.capitalize()} {loader_version}...", 0, 100)
                    mll.install.install_minecraft_version(installed_ver, str(mc_dir), callback=cb)

            launch_version = installed_ver

        self._check_cancel(cancel_event)
        if inst.get("installed_version_id") != launch_version:
            self.instance_mgr.update_instance(instance_id, {"installed_version_id": launch_version})
        return launch_version, java_exe

    def launch_instance(
        self,
        instance_id: str,
        progress_cb: Callable[[str, int, int], None] | None = None,
        log_cb: Callable[[str], None] | None = None,
        exit_cb: Callable[[int, int], None] | None = None,
        started_cb: Callable[[], None] | None = None,
        cancel_event: threading.Event | None = None,
        quick_play_world: str = "",
        quick_play_server: str = "",
    ) -> None:
        """Prepare files, optionally auto-update mods, and launch Minecraft in a tracked subprocess."""
        launch_start = time.monotonic()
        if instance_id in self.running_processes and self.running_processes[instance_id].poll() is None:
            raise RuntimeError("Эта сборка уже запущена!")

        self._check_cancel(cancel_event)
        settings = load_settings()
        inst = self.instance_mgr.get_instance(instance_id)

        # Optional pre-launch auto-update of mods
        if settings.get("auto_update_mods_on_launch") and inst.get("auto_update_mods", True):
            try:
                self._check_cancel(cancel_event)
                if progress_cb:
                    progress_cb("Проверка обновлений модов...", 10, 100)
                if log_cb:
                    log_cb("[NovaPrism] Автопроверка обновлений модов...")
                check = self.mod_repo.check_updates(instance_id)
                self._check_cancel(cancel_event)
                if check["updates_count"] > 0:
                    if log_cb:
                        log_cb(f"[NovaPrism] Найдено обновлений: {check['updates_count']}. Обновляем...")
                    checkpoint(self.instance_mgr, instance_id, "Автообновление")
                    res = self.mod_repo.apply_updates(
                        instance_id,
                        progress_cb=lambda msg: progress_cb(msg, 50, 100) if progress_cb else None,
                    )
                    if log_cb:
                        log_cb(f"[NovaPrism] Обновлено модов: {', '.join(res['updated'])}")
            except LaunchCancelledError:
                raise
            except Exception as exc:
                if log_cb:
                    log_cb(f"[NovaPrism] Предупреждение автообновления: {exc}")

        self._check_cancel(cancel_event)
        creds = self.account_mgr.get_launch_credentials()
        if log_cb:
            log_cb(f"[NovaPrism] Аккаунт: {creds['username']} ({'Microsoft' if creds['user_type'] == 'msa' else 'Offline'})")

        launch_version, java_exe = self.prepare_instance(
            instance_id,
            progress_cb=progress_cb,
            log_cb=log_cb,
            cancel_event=cancel_event,
        )
        self._check_cancel(cancel_event)

        mc_dir = self.instance_mgr.get_mc_dir(instance_id)
        ram_mb = int(inst.get("ram_mb") or settings.get("default_ram_mb") or 4096)
        min_ram = min(int(settings.get("min_ram_mb") or 1024), ram_mb)
        raw_jvm = (inst.get("jvm_args") or settings.get("jvm_args") or "").strip()
        jvm_args = [f"-Xms{min_ram}M", f"-Xmx{ram_mb}M"]
        if raw_jvm:
            jvm_args.extend(shlex.split(raw_jvm))

        options: dict[str, Any] = {
            "username": creds["username"],
            "uuid": creds["uuid"],
            "token": creds["token"],
            "launcherName": "NovaPrism",
            "launcherVersion": "1.1.1",
            "executablePath": java_exe,
            "jvmArguments": jvm_args,
            "customResolution": True,
            "resolutionWidth": str(inst.get("window_width") or settings.get("window_width", 1280)),
            "resolutionHeight": str(inst.get("window_height") or settings.get("window_height", 720)),
        }

        if quick_play_world:
            options["quickPlaySingleplayer"] = quick_play_world
            if log_cb:
                log_cb(f"[NovaPrism] Быстрый вход в мир: {quick_play_world}")
        elif quick_play_server:
            ver_parts = [int(x) for x in inst["mc_version"].split(".")[:2] if x.isdigit()]
            if len(ver_parts) >= 2 and (ver_parts[0] > 1 or ver_parts[1] >= 20):
                options["quickPlayMultiplayer"] = quick_play_server
            else:
                if ":" in quick_play_server and not quick_play_server.startswith("["):
                    h, p = quick_play_server.rsplit(":", 1)
                    options["server"] = h
                    options["port"] = p
                else:
                    options["server"] = quick_play_server
            if log_cb:
                log_cb(f"[NovaPrism] Быстрое подключение к серверу: {quick_play_server}")

        command = mll.command.get_minecraft_command(launch_version, str(mc_dir), options)
        self._check_cancel(cancel_event)

        if progress_cb:
            progress_cb("Запуск Minecraft...", 100, 100)
        if log_cb:
            log_cb(f"[NovaPrism] Запуск версии {launch_version} (RAM: {ram_mb} MB)...")

        started_at = time.time()
        self.instance_mgr.update_instance(instance_id, {"last_played": int(started_at)})

        proc = subprocess.Popen(
            command,
            cwd=str(mc_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.running_processes[instance_id] = proc
        self.sessions.begin(instance_id, proc, launch_start, mc_dir, [launch_version,ram_mb])
        if started_cb:
            started_cb()
        log_buf: deque[str] = deque(maxlen=600)
        self.last_logs[instance_id] = log_buf

        if proc.stdout:
            for line in proc.stdout:
                clean = line.rstrip("\r\n")
                log_buf.append(clean)
                self.sessions.line(instance_id, clean)
                if log_cb:
                    log_cb(clean)

        returncode = proc.wait()
        try:
            self.sessions.finish(instance_id, returncode)
        except (OSError, ValueError, TypeError):
            pass
        if self.running_processes.get(instance_id) is proc:
            self.running_processes.pop(instance_id, None)
        elapsed = max(0, int(time.time() - started_at))
        try:
            latest_inst = self.instance_mgr.get_instance(instance_id)
            self.instance_mgr.update_instance(
                instance_id,
                {"play_seconds": int(latest_inst.get("play_seconds", 0)) + elapsed},
            )
        except Exception:
            pass

        if exit_cb:
            exit_cb(returncode, elapsed)

    def stop_instance(self, instance_id: str, force: bool = False) -> bool:
        proc = self.running_processes.get(instance_id)
        if not proc or proc.poll() is not None:
            self.running_processes.pop(instance_id, None)
            return False
        if force:
            try:
                subprocess.run(
                    ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    timeout=6,
                )
            except Exception:
                pass
            if proc.poll() is None:
                try:
                    proc.kill()
                except Exception:
                    pass
        else:
            try:
                proc.terminate()
            except Exception:
                pass
        return True

    def wait_instance_exit(self, instance_id: str, timeout_s: float = 6.0) -> bool:
        proc = self.running_processes.get(instance_id)
        if not proc:
            return True
        try:
            proc.wait(timeout=timeout_s)
            return True
        except Exception:
            return proc.poll() is not None

    def get_running_instances(self) -> list[str]:
        active = []
        for iid, proc in list(self.running_processes.items()):
            if proc.poll() is None:
                active.append(iid)
            else:
                self.running_processes.pop(iid, None)
        return active

    def list_installed_javas(self) -> list[dict[str, Any]]:
        """Return installed Mojang JVM runtimes inside shared runtime directory."""
        rt_root = SHARED_MC_DIR / "runtime"
        if not rt_root.exists():
            return []
        out: list[dict[str, Any]] = []
        for entry in sorted(rt_root.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_dir():
                continue
            exe = mll.runtime.get_executable_path(entry.name, str(SHARED_MC_DIR))
            size_mb = 0
            try:
                size_bytes = sum(f.stat().st_size for f in entry.rglob("*") if f.is_file())
                size_mb = round(size_bytes / (1024 * 1024))
            except Exception:
                pass
            out.append(
                {
                    "name": entry.name,
                    "exe": exe or "",
                    "size_mb": size_mb,
                    "valid": bool(exe and Path(exe).exists()),
                }
            )
        return out

    def delete_java_runtime(self, runtime_name: str) -> list[dict[str, Any]]:
        target = SHARED_MC_DIR / "runtime" / runtime_name
        if target.exists() and target.is_dir():
            shutil.rmtree(target)
        return self.list_installed_javas()
