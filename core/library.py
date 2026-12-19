"""On-demand library tools and bounded per-session telemetry."""
import base64
import io
import json
import threading
import time
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

from . import world_tools, center
from .config import DATA_DIR, load_json, save_json, load_settings

_lock = threading.RLock()
_snapshot_lock = threading.Lock()


def files(root):
    return sorted(p.name for p in (root/"mods").glob("*.jar*")
                  if p.is_file() and p.name.endswith((".jar", ".jar.disabled")))


def index(manager):
    rows = []
    for inst in manager.list_instances():
        iid = inst["id"]
        try:
            root = manager.get_mc_dir(iid)
            for name in files(root):
                rows.append([iid, "mods", name])
            for folder in (root/"saves").glob("*"):
                if (folder/"level.dat").is_file():
                    rows.append([iid, "worlds", folder.name])
            for server in world_tools.list_servers(root):
                rows.append([iid, "servers", server["name"], server["ip"]])
        except (OSError, ValueError):
            continue
    return rows


def checkpoint(manager, iid, label, keep=None):
    if not load_settings().get("auto_points", False):
        return
    with _snapshot_lock:
        with _lock:
            history = session_data(DATA_DIR/"performance.json").get(iid,[])
        previous = next((r for r in reversed(history) if r.get("ready") and r.get("code")==0),None)
        if previous and previous.get("mods")==[n for n in files(manager.get_mc_dir(iid)) if n.endswith(".jar")]:
            label = "✓ " + label
        manager.create_instance_snapshot(iid, label, automatic=True)
        old = [s for s in manager.list_instance_snapshots(iid) if s.get("automatic")]
        remaining = [s for s in old if s["filename"] != keep]
        allowed = 3 - (len(old) - len(remaining))
        for snap in remaining[allowed:]:
            center.child(manager._snapshots_dir(iid), snap["filename"]).unlink(missing_ok=True)


def compare(manager, iid, filename):
    path = center.child(manager._snapshots_dir(iid), filename)
    with zipfile.ZipFile(path) as z:
        old = {n[8:] for n in z.namelist() if n.startswith("mc/mods/") and n.endswith((".jar",".jar.disabled"))}
    new = set(files(manager.get_mc_dir(iid)))
    return {"added":sorted(new-old), "removed":sorted(old-new)}


def pack_url(link):
    parsed = urlsplit(link)
    if parsed.scheme != "https" or parsed.hostname != "cdn.modrinth.com" or not parsed.path.lower().endswith(".mrpack"):
        raise ValueError("Нужна прямая HTTPS-ссылка на .mrpack с cdn.modrinth.com")
    return link


def qr(link):
    import qrcode
    data = io.BytesIO()
    qrcode.make(pack_url(link)).save(data,format="PNG")
    return "data:image/png;base64,"+base64.b64encode(data.getvalue()).decode()


def download(link, path, cancel, progress):
    import requests
    with requests.get(pack_url(link), stream=True, timeout=30, allow_redirects=False) as r:
        if r.status_code != 200:
            raise ValueError(f"HTTP {r.status_code}")
        size = int(r.headers.get("Content-Length",0))
        with path.open("xb") as out:
            for chunk in r.iter_content(262144):
                if cancel.is_set():
                    raise InterruptedError()
                if out.tell()+len(chunk)>512*1024*1024:
                    raise ValueError("Максимум 512 МБ")
                out.write(chunk)
                progress("Modrinth", out.tell(), size or out.tell()+1)
    with zipfile.ZipFile(path) as z:
        json.loads(z.read("modrinth.index.json"))


def markdown(manager,iid):
    inst = manager.get_instance(iid)
    lines = [f"# {inst['name']}", "", f"Minecraft {inst['mc_version']} · {inst['loader']} {inst.get('loader_version','')}", ""]
    for m in manager.list_installed_mods(iid):
        lines.append("- [{}] `{}`".format("x" if m["enabled"] else " ",m["filename"].replace("`","")))
    return "\n".join(lines)+"\n"


def session_data(path):
    data = load_json(path,{})
    if not isinstance(data,dict):
        return {}
    return {k:[r for r in v if isinstance(r,dict) and "ready" in r] for k,v in data.items() if isinstance(v,list)}


class Sessions:
    def __init__(self):
        self.live = {}
        self.path = DATA_DIR/"performance.json"

    def begin(self, iid, proc, start, root=None, profile=None):
        now = time.monotonic()
        try:
            mods = [name for name in files(root) if name.endswith(".jar")] if root else []
        except OSError:
            mods = None
        with _lock:
            self.live[iid] = dict(mods=mods, profile=profile, start=start, spawned=now, last=now, peak=0, samples=[], ready=0, pid=proc.pid)
        threading.Thread(target=self.sample,args=(iid,proc),daemon=True).start()

    def sample(self, iid, proc):
        try:
            import psutil
            game = psutil.Process(proc.pid)
            while proc.poll() is None:
                mb = round(game.memory_info().rss/1048576)
                with _lock:
                    row = self.live.get(iid)
                    if not row or row["pid"]!=proc.pid:
                        return
                    row["peak"] = max(mb,row["peak"])
                    row["samples"] = (row["samples"]+[mb])[-120:]
                time.sleep(5)
        except (ImportError, OSError):
            return
        except psutil.Error:
            return

    def line(self, iid, text):
        with _lock:
            r = self.live.get(iid)
            if r and not r["ready"]:
                r["last"] = time.monotonic()
                if any(t in text for t in ("Sound engine started","OpenAL initialized on device","Created: ")) and "Render thread" in text:
                    r["ready"] = round(r["last"]-r["start"],1)

    def finish(self, iid, code):
        with _lock:
            row = self.live.pop(iid,None)
            if row:
                history = session_data(self.path)
                record = {k:row[k] for k in ("peak","ready","samples")}
                record.update(mods=row["mods"], profile=row["profile"], end=int(time.time()),code=code,prepare=round(row["spawned"]-row["start"],1))
                history[iid] = (history.get(iid,[])+[record])[-20:]
                save_json(self.path, history)

    def status(self, iid):
        with _lock:
            live = self.live.get(iid)
            if not live:
                return {}
            now = time.monotonic()
            return dict(pid=live["pid"], ready=live["ready"], idle=int(now-live["last"]),
                        elapsed=int(now-live["start"]))

    def report(self, iid):
        with _lock:
            rows = session_data(self.path).get(iid,[])
            live = dict(self.live.get(iid,{}))
            if live:
                live["idle"] = int(time.monotonic()-live["last"])
                live["elapsed"] = int(time.monotonic()-live["start"])
            times = [x["ready"] for x in rows if x["ready"]]
            compact = [{k:v for k,v in r.items() if k!="mods"} for r in rows]
            live.pop("mods",None)
            return dict(history=compact, live=live, comparisons=compare_runs(rows), average=round(sum(times)/len(times)) if times else 0)


def compare_runs(rows):
    """Only compare runs of the same profile differing by one active filename."""
    pairs = {}
    valid = [r for r in rows if r.get("profile") and r.get("mods") is not None
             and r.get("ready") and not r.get("code") and r.get("peak")]
    for a,b in zip(valid,valid[1:]):
        if a["profile"] != b["profile"]:
            continue
        delta = set(a["mods"]) ^ set(b["mods"])
        if len(delta)!=1:
            continue
        name = delta.pop()
        on,off = (a,b) if name in a["mods"] else (b,a)
        pairs.setdefault(name,[]).append(on["peak"]-off["peak"])
    results = [dict(name=name,delta=round(sum(v)/len(v)),pairs=len(v)) for name,v in pairs.items()]
    return sorted(results,key=lambda r:-r["delta"])
