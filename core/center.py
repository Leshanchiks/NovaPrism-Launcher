"""Local launcher maintenance. Work on staged files before replacing live data."""
import ctypes
import os
import shutil
import tempfile
import threading
import time
import uuid
import zipfile
from contextlib import contextmanager
from pathlib import Path

from .config import DATA_DIR, _MEMORYSTATUSEX, load_json, save_json

_lock = threading.RLock()


@contextmanager
def archive(dest, compression=zipfile.ZIP_DEFLATED, compresslevel=5):
    stage = dest.with_suffix(".partial")
    try:
        with zipfile.ZipFile(stage, "x", compression=compression, compresslevel=compresslevel) as z:
            yield z
        stage.rename(dest)
    finally:
        stage.unlink(missing_ok=True)


@contextmanager
def replace_set(pairs, folder):
    """Keep original files until the caller commits metadata too."""
    old = Path(tempfile.mkdtemp(dir=folder, prefix=".previous-"))
    saved, installed = [], []
    try:
        for source, target in pairs:
            if target.exists():
                backup = old / str(len(saved))
                target.rename(backup)
                saved.append((backup, target))
            if source.exists():
                source.rename(target)
                installed.append((target, source))
        yield
    except BaseException:
        for target, source in reversed(installed):
            target.rename(source)
        for backup, target in reversed(saved):
            backup.rename(target)
        raise
    finally:
        if not any(old.iterdir()):
            old.rmdir()
    shutil.rmtree(old, ignore_errors=True)


def child(parent, name):
    if not name or name in (".", "..") or Path(name).name != name or ":" in name:
        raise ValueError("Некорректное имя")
    p = parent / name
    if p.resolve().parent != parent.resolve():
        raise ValueError("Проверьте папку")
    return p


def world_action(root, action, name="", target=None):
    saves = root / "saves"
    trash = root.parent / "world-trash"
    if action == "list":
        return sorted([p.name for p in trash.iterdir() if (p/"level.dat").is_file()], reverse=True) if trash.exists() else []
    src = child(trash if action == "undo" else saves, name)
    if not (src/"level.dat").is_file():
        raise ValueError("Нет level.dat")
    if action == "trash":
        trash.mkdir(exist_ok=True)
        dst = trash / (time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6] + "__" + name)
        src.rename(dst)
        return dst.name
    if action == "undo":
        saves.mkdir(exist_ok=True)
        dst = child(saves, name.partition("__")[2])
        if dst.exists():
            dst = saves / (dst.name + "-" + uuid.uuid4().hex[:6])
        src.rename(dst)
        return dst.name
    if action == "copy" and target:
        parent = target / "saves"
        parent.mkdir(exist_ok=True)
        dst = child(parent, name)
        if dst.exists():
            dst = parent / (name + "-" + uuid.uuid4().hex[:6])
        with tempfile.TemporaryDirectory(dir=parent) as tmp:
            pending = Path(tmp)/"copy"
            shutil.copytree(src, pending, ignore=shutil.ignore_patterns("session.lock"))
            pending.rename(dst)
        return dst.name
    raise ValueError(action)


def record_session(iid, seconds, code, stopped):
    path = DATA_DIR / "sessions.json"
    with _lock:
        rows = load_json(path, [])
        if not isinstance(rows, list):
            rows = []
        rows.append(dict(id=iid, end=int(time.time()), seconds=seconds, code=code, stopped=stopped))
        save_json(path, rows[-2000:])


class Monitor:
    def __init__(self):
        self.previous = None

    def sample(self):
        m = _MEMORYSTATUSEX()
        m.dwLength = ctypes.sizeof(m)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            raise OSError("RAM")
        times = [ctypes.c_ulonglong() for _ in range(3)]
        cpu = None
        if ctypes.windll.kernel32.GetSystemTimes(*(ctypes.byref(t) for t in times)):
            idle, kernel, user = (t.value for t in times)
            total = kernel + user
            if self.previous and total > self.previous[0]:
                cpu = max(0, min(100, round(100*(1-(idle-self.previous[1])/(total-self.previous[0])))))
            self.previous = total, idle
        return dict(cpu=cpu, total=m.ullTotalPhys//1048576, free=m.ullAvailPhys//1048576, threads=os.cpu_count())


def batch(manager, iid, files, enable):
    mods = manager.get_mc_dir(iid)/"mods"
    changes = []
    for name in dict.fromkeys(files):
        src = child(mods, name)
        if not src.is_file() or not name.endswith(".jar.disabled" if enable else ".jar"):
            raise ValueError(name)
        dst = mods / (name[:-9] if enable else name+".disabled")
        if dst.exists():
            raise FileExistsError(dst.name)
        changes.append((src,dst))
    if not changes:
        return 0
    manager.create_instance_snapshot(iid, "Nova • Mods")
    moved = []
    try:
        for src,dst in changes:
            src.rename(dst)
            moved.append((src,dst))
    except Exception:
        for src,dst in reversed(moved):
            dst.rename(src)
        raise
    return len(moved)

def theme(settings):
    import re
    if not isinstance(settings,dict):
        return {}
    out = {}
    for key, choices in {
        "accent": ("emerald","violet","cyan","amber","rose","custom"),
        "base_theme": ("obsidian","amoled","midnight","slate","graphite"),
        "font_preset": ("sans","mono","rounded")
    }.items():
        if settings.get(key) in choices:
            out[key] = settings[key]
    for key in ("custom_accent","custom_accent_2"):
        if re.fullmatch("#[0-9A-Fa-f]{6}",str(settings.get(key))):
            out[key] = settings[key]
    for key in ("glass_blur","compact_sidebar","animations_enabled","nova_sky","nova_cursor"):
        if isinstance(settings.get(key),bool):
            out[key] = settings[key]
    for key,low,high in (("glass_strength",0,40),("card_opacity",10,100),("border_radius",0,32)):
        if type(settings.get(key)) is int and low<=settings[key]<=high:
            out[key] = settings[key]
    return out
class PackTransfer:
    """One aggregate download budget per pack, shared across its workers."""
    def __init__(self, settings, cancel):
        self.lock = threading.Lock()
        self.next = 0
        self.cancel = cancel
        self.workers = max(1, min(12, int(settings.get("download_workers", 8))))
        self.rate = max(0, int(settings.get("pack_mbps", 0))) * 1048576

    def account(self, size):
        if not self.rate:
            return
        with self.lock:
            now = time.monotonic()
            self.next = max(self.next, now) + size / self.rate
            delay = self.next - now
        if self.cancel is None:
            time.sleep(delay)
        elif self.cancel.wait(delay):
            raise InterruptedError()


def check_jars(root):
    failed = []
    paths = list((root/"mods").glob("*.jar"))
    for path in paths:
        try:
            with zipfile.ZipFile(path) as z:
                if not z.namelist() or z.testzip():
                    failed.append(path.name)
        except Exception:
            failed.append(path.name)
    return {"total":len(paths), "failed":failed}
