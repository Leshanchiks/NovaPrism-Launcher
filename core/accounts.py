"""Account management for NovaPrism Launcher (Microsoft OAuth2 + Offline accounts)."""

from __future__ import annotations

import base64
import hashlib
import io
import re
import time
import urllib.parse
import uuid
from pathlib import Path
from typing import Any

import minecraft_launcher_lib as mll
import requests
from PIL import Image

from .config import ACCOUNTS_PATH, SKINS_DIR, ensure_dirs, load_json, save_json

# Standard Mojang Desktop OAuth Client ID (used by Minecraft Launcher / Prism / MultiMC)
MS_LIVE_CLIENT_ID = "00000000402b5328"
MS_LIVE_REDIRECT_URI = "https://login.live.com/oauth20_desktop.srf"
MS_LIVE_AUTH_URL = "https://login.live.com/oauth20_authorize.srf"
MS_LIVE_TOKEN_URL = "https://login.live.com/oauth20_token.srf"
MS_LIVE_SCOPE = "service::user.auth.xboxlive.com::MBI_SSL"

REQUEST_TIMEOUT = 20
USER_AGENT = "NovaPrismLauncher/1.0"


def offline_uuid(username: str) -> str:
    """Compute standard Minecraft OfflinePlayer UUID v3 without hyphens."""
    digest = hashlib.md5(f"OfflinePlayer:{username}".encode("utf-8")).digest()
    raw = bytearray(digest)
    raw[6] = (raw[6] & 0x0F) | 0x30
    raw[8] = (raw[8] & 0x3F) | 0x80
    return str(uuid.UUID(bytes=bytes(raw)))


def get_ms_login_url() -> str:
    """Return interactive Microsoft Live OAuth URL for embedded WebView login."""
    params = {
        "client_id": MS_LIVE_CLIENT_ID,
        "response_type": "code",
        "redirect_uri": MS_LIVE_REDIRECT_URI,
        "scope": MS_LIVE_SCOPE,
        "prompt": "select_account",
    }
    return f"{MS_LIVE_AUTH_URL}?{urllib.parse.urlencode(params)}"


def extract_code_from_redirect(url: str) -> str | None:
    """Extract OAuth authorization code from Microsoft redirect URL."""
    parsed = urllib.parse.urlparse(url)
    if not parsed.netloc.endswith("login.live.com"):
        return None
    if not parsed.path.startswith("/oauth20_desktop.srf"):
        return None
    qs = urllib.parse.parse_qs(parsed.query)
    if "error" in qs:
        desc = qs.get("error_description", qs["error"])[0]
        raise RuntimeError(f"Microsoft OAuth error: {desc}")
    codes = qs.get("code")
    return codes[0] if codes else None


def _exchange_live_code(code: str) -> dict[str, Any]:
    resp = requests.post(
        MS_LIVE_TOKEN_URL,
        data={
            "client_id": MS_LIVE_CLIENT_ID,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": MS_LIVE_REDIRECT_URI,
            "scope": MS_LIVE_SCOPE,
        },
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT,
    )
    data = resp.json()
    if resp.status_code >= 400 or "access_token" not in data:
        raise RuntimeError(data.get("error_description") or data.get("error") or "OAuth token exchange failed")
    return data


def _refresh_live_token(refresh_token: str) -> dict[str, Any]:
    resp = requests.post(
        MS_LIVE_TOKEN_URL,
        data={
            "client_id": MS_LIVE_CLIENT_ID,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
            "redirect_uri": MS_LIVE_REDIRECT_URI,
            "scope": MS_LIVE_SCOPE,
        },
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT,
    )
    data = resp.json()
    if resp.status_code >= 400 or "access_token" not in data:
        raise RuntimeError(data.get("error_description") or data.get("error") or "Microsoft token refresh failed")
    return data


def _authenticate_xbox_live(ms_access_token: str) -> tuple[str, str]:
    """Authenticate against Xbox Live with Live RPS ticket."""
    for ticket in (ms_access_token, f"t={ms_access_token}", f"d={ms_access_token}"):
        resp = requests.post(
            "https://user.auth.xboxlive.com/user/authenticate",
            json={
                "Properties": {
                    "AuthMethod": "RPS",
                    "SiteName": "user.auth.xboxlive.com",
                    "RpsTicket": ticket,
                },
                "RelyingParty": "http://auth.xboxlive.com",
                "TokenType": "JWT",
            },
            headers={"Content-Type": "application/json", "Accept": "application/json", "User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code == 200:
            payload = resp.json()
            xbl_token = payload["Token"]
            uhs = payload["DisplayClaims"]["xui"][0]["uhs"]
            return xbl_token, uhs
    raise RuntimeError("Xbox Live authentication failed (RpsTicket rejected)")


def _complete_mc_chain(ms_access_token: str, ms_refresh_token: str, expires_in: int = 86400) -> dict[str, Any]:
    xbl_token, uhs = _authenticate_xbox_live(ms_access_token)
    xsts_resp = mll.microsoft_account.authenticate_with_xsts(xbl_token)
    if "Token" not in xsts_resp:
        xerr = xsts_resp.get("XErr")
        if xerr == 2148916233:
            raise RuntimeError("У этого Microsoft аккаунта нет профиля Xbox. Создайте профиль Xbox и повторите вход.")
        if xerr == 2148916238:
            raise RuntimeError("Детский аккаунт Microsoft требует добавления в семью Xbox.")
        raise RuntimeError(f"Ошибка XSTS: {xsts_resp}")

    xsts_token = xsts_resp["Token"]
    mc_auth = mll.microsoft_account.authenticate_with_minecraft(uhs, xsts_token)
    if "access_token" not in mc_auth:
        raise RuntimeError("Не удалось получить токен Minecraft Services.")

    mc_token = mc_auth["access_token"]
    profile = mll.microsoft_account.get_profile(mc_token)
    if "error" in profile or "id" not in profile:
        raise RuntimeError("На этом аккаунте Microsoft не найден купленный профиль Minecraft Java Edition.")

    skin_url = ""
    for skin in profile.get("skins", []):
        if skin.get("state") == "ACTIVE":
            skin_url = skin.get("url", "")
            break

    return {
        "id": profile["id"],
        "type": "microsoft",
        "username": profile["name"],
        "uuid": str(uuid.UUID(profile["id"])),
        "access_token": mc_token,
        "refresh_token": ms_refresh_token,
        "expires_at": int(time.time()) + int(mc_auth.get("expires_in", expires_in)),
        "skin_url": skin_url,
        "capes": [c.get("alias", "") for c in profile.get("capes", []) if c.get("state") == "ACTIVE"],
        "created_at": int(time.time()),
    }


def _crop_mc_head(raw_bytes: bytes) -> Image.Image:
    """Extract crisp 128x128 face + hat overlay from a standard Minecraft skin PNG."""
    im = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
    face = im.crop((8, 8, 16, 16))
    if im.width >= 48 and im.height >= 16:
        hat = im.crop((40, 8, 48, 16))
        # Guard against solid-black opaque hats in malformed legacy skins
        hat_alpha = hat.getchannel("A").getextrema()
        if hat_alpha != (255, 255):
            face = Image.alpha_composite(face, hat)
        else:
            # Check if hat has non-black pixels or matches face; composite cleanly if varied
            if len(set(hat.getdata())) > 1:
                face = Image.alpha_composite(face, hat)
    return face.resize((128, 128), Image.Resampling.NEAREST)


def _head_cache_path(account_id: str) -> Path:
    safe = re.sub(r"[^a-zA-Z0-9_-]", "_", account_id)
    return SKINS_DIR / f"{safe}_head.png"


def _skin_cache_path(account_id: str) -> Path:
    safe = re.sub(r"[^a-zA-Z0-9_-]", "_", account_id)
    return SKINS_DIR / f"{safe}_skin.png"


def ensure_account_skin_data(acc: dict[str, Any], force: bool = False) -> str:
    """Return data:image/png;base64 URI of the full 64x64/64x32 skin for 3D viewer."""
    skin_path = _skin_cache_path(acc["id"])
    custom_skin = (acc.get("custom_skin") or "").strip()
    if custom_skin and Path(custom_skin).exists():
        raw = Path(custom_skin).read_bytes()
        skin_path.write_bytes(raw)
        return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")

    if skin_path.exists() and not force:
        return "data:image/png;base64," + base64.b64encode(skin_path.read_bytes()).decode("ascii")

    skin_url = (acc.get("skin_url") or "").strip()
    if skin_url:
        candidates = [skin_url]
        if skin_url.startswith("https://"):
            candidates.append("http://" + skin_url[len("https://"):])
        for u in candidates:
            try:
                resp = requests.get(u, timeout=5, headers={"User-Agent": USER_AGENT})
                if resp.status_code == 200 and resp.content:
                    skin_path.write_bytes(resp.content)
                    return "data:image/png;base64," + base64.b64encode(resp.content).decode("ascii")
            except Exception:
                pass
    return ""


def ensure_account_head(acc: dict[str, Any], force: bool = False) -> str:
    """Return local file:/// URI of cached 128x128 head PNG, generating it from skin_url or custom_skin."""
    head_path = _head_cache_path(acc["id"])
    if head_path.exists() and not force:
        return f"{head_path.as_uri()}?v={int(head_path.stat().st_mtime)}"

    # 1. Local custom skin PNG
    custom_skin = (acc.get("custom_skin") or "").strip()
    if custom_skin and Path(custom_skin).exists():
        try:
            head = _crop_mc_head(Path(custom_skin).read_bytes())
            head.save(head_path, format="PNG")
            return f"{head_path.as_uri()}?v={int(head_path.stat().st_mtime)}"
        except Exception:
            pass

    # 2. Official Mojang skin_url (keep http:// as returned by Mojang, fallback https://)
    skin_url = (acc.get("skin_url") or "").strip()
    if skin_url:
        candidates = [skin_url]
        if skin_url.startswith("https://"):
            candidates.append("http://" + skin_url[len("https://"):])
        for u in candidates:
            try:
                resp = requests.get(u, timeout=5, headers={"User-Agent": USER_AGENT})
                if resp.status_code == 200 and resp.content:
                    head = _crop_mc_head(resp.content)
                    head.save(head_path, format="PNG")
                    return f"{head_path.as_uri()}?v={int(head_path.stat().st_mtime)}"
            except Exception:
                pass

    # 3. Online avatar APIs by username (for Offline accounts or missing skin_url)
    username = acc.get("username", "")
    if username:
        for u in (
            f"https://minotar.net/helm/{urllib.parse.quote(username)}/128.png",
            f"https://mc-heads.net/avatar/{urllib.parse.quote(username)}/128",
        ):
            try:
                resp = requests.get(u, timeout=4, headers={"User-Agent": USER_AGENT})
                if resp.status_code == 200 and resp.content:
                    im = Image.open(io.BytesIO(resp.content)).convert("RGBA")
                    im.resize((128, 128), Image.Resampling.NEAREST).save(head_path, format="PNG")
                    return f"{head_path.as_uri()}?v={int(head_path.stat().st_mtime)}"
            except Exception:
                pass

    return ""


class AccountManager:
    """Manages Microsoft and Offline account cards stored in accounts.json."""

    def __init__(self) -> None:
        ensure_dirs()
        self._load()

    def _load(self) -> None:
        raw = load_json(ACCOUNTS_PATH, {"active_id": None, "accounts": []})
        if not isinstance(raw, dict):
            raw = {"active_id": None, "accounts": []}
        self.active_id: str | None = raw.get("active_id")
        self.accounts: list[dict[str, Any]] = raw.get("accounts", [])

    def _save(self) -> None:
        save_json(ACCOUNTS_PATH, {"active_id": self.active_id, "accounts": self.accounts})

    def list_accounts(self) -> dict[str, Any]:
        """Return sanitized account list (never exposing raw refresh tokens unnecessarily) + active_id."""
        self._load()
        cards = []
        for acc in self.accounts:
            head_url = ensure_account_head(acc)
            skin_data_url = ensure_account_skin_data(acc)
            cards.append(
                {
                    "id": acc["id"],
                    "type": acc["type"],
                    "username": acc["username"],
                    "uuid": acc["uuid"],
                    "skin_url": acc.get("skin_url", ""),
                    "head_url": head_url,
                    "skin_data_url": skin_data_url,
                    "capes": acc.get("capes", []),
                    "card_theme": acc.get("card_theme", "emerald" if acc["type"] == "microsoft" else "violet"),
                    "custom_skin": acc.get("custom_skin", ""),
                    "created_at": acc.get("created_at", 0),
                    "active": acc["id"] == self.active_id,
                }
            )
        return {"active_id": self.active_id, "accounts": cards}

    def add_offline_account(self, username: str, card_theme: str = "violet") -> dict[str, Any]:
        """Create an Offline account without requiring Microsoft sign-in."""
        clean = username.strip()
        if not clean or len(clean) < 2 or len(clean) > 24:
            raise ValueError("Имя игрока должно быть от 2 до 24 символов.")
        allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")
        if not all(ch in allowed for ch in clean):
            raise ValueError("Никнейм может содержать только латинские буквы, цифры и символ '_'.")

        uid = offline_uuid(clean)
        acc_id = f"offline:{clean.lower()}"
        for existing in self.accounts:
            if existing["id"] == acc_id:
                raise ValueError(f"Offline-аккаунт '{clean}' уже добавлен.")

        account = {
            "id": acc_id,
            "type": "offline",
            "username": clean,
            "uuid": uid,
            "access_token": "0",
            "refresh_token": "",
            "expires_at": 0,
            "skin_url": "",
            "capes": [],
            "card_theme": card_theme,
            "custom_skin": "",
            "created_at": int(time.time()),
        }
        self.accounts.append(account)
        if not self.active_id:
            self.active_id = account["id"]
        self._save()
        return self.list_accounts()

    def complete_microsoft_login(self, auth_code: str) -> dict[str, Any]:
        """Complete Microsoft login from OAuth authorization code and store account card."""
        token_data = _exchange_live_code(auth_code)
        ms_access = token_data["access_token"]
        ms_refresh = token_data.get("refresh_token", "")
        profile = _complete_mc_chain(ms_access, ms_refresh, token_data.get("expires_in", 86400))
        profile["card_theme"] = "emerald"

        # Update existing or insert new
        replaced = False
        for idx, existing in enumerate(self.accounts):
            if existing["id"] == profile["id"]:
                profile["created_at"] = existing.get("created_at", profile["created_at"])
                self.accounts[idx] = profile
                replaced = True
                break
        if not replaced:
            self.accounts.append(profile)

        self.active_id = profile["id"]
        self._save()
        ensure_account_head(profile, force=True)
        return self.list_accounts()

    def set_active(self, account_id: str) -> dict[str, Any]:
        if not any(a["id"] == account_id for a in self.accounts):
            raise ValueError("Аккаунт не найден.")
        self.active_id = account_id
        self._save()
        return self.list_accounts()

    def set_card_theme(self, account_id: str, theme: str) -> dict[str, Any]:
        for acc in self.accounts:
            if acc["id"] == account_id:
                acc["card_theme"] = theme
                self._save()
                return self.list_accounts()
        raise ValueError("Аккаунт не найден.")

    def set_custom_skin(self, account_id: str, skin_file_path: str) -> dict[str, Any]:
        """Attach a local PNG skin file preview for an account card."""
        src = Path(skin_file_path)
        if not src.exists():
            raise ValueError("Файл скина не найден.")
        for acc in self.accounts:
            if acc["id"] == account_id:
                dest = SKINS_DIR / f"{acc['username']}.png"
                dest.write_bytes(src.read_bytes())
                acc["custom_skin"] = str(dest)
                self._save()
                ensure_account_head(acc, force=True)
                ensure_account_skin_data(acc, force=True)
                return self.list_accounts()
        raise ValueError("Аккаунт не найден.")

    def upload_mojang_skin(self, account_id: str, skin_file_path: str, variant: str = "classic") -> dict[str, Any]:
        """Upload a PNG skin directly to Mojang Services for a Microsoft account."""
        src = Path(skin_file_path)
        if not src.exists():
            raise ValueError("Файл скина не найден.")

        creds = self.get_launch_credentials(account_id)
        if creds["user_type"] != "msa":
            return self.set_custom_skin(account_id, skin_file_path)

        with src.open("rb") as fh:
            resp = requests.post(
                "https://api.minecraftservices.com/minecraft/profile/skins",
                headers={"Authorization": f"Bearer {creds['token']}"},
                data={"variant": "slim" if variant == "slim" else "classic"},
                files={"file": (src.name, fh, "image/png")},
                timeout=REQUEST_TIMEOUT,
            )
        if resp.status_code >= 400:
            raise RuntimeError(f"Ошибка загрузки скина Mojang ({resp.status_code}): {resp.text[:200]}")

        data = resp.json()
        skin_url = ""
        for sk in data.get("skins", []):
            if sk.get("state") == "ACTIVE":
                skin_url = sk.get("url", "")
                break
        for acc in self.accounts:
            if acc["id"] == account_id:
                if skin_url:
                    acc["skin_url"] = skin_url
                acc["custom_skin"] = ""
                self._save()
                ensure_account_head(acc, force=True)
                ensure_account_skin_data(acc, force=True)
                break
        return self.list_accounts()

    def remove_account(self, account_id: str) -> dict[str, Any]:
        self.accounts = [a for a in self.accounts if a["id"] != account_id]
        if self.active_id == account_id:
            self.active_id = self.accounts[0]["id"] if self.accounts else None
        self._save()
        return self.list_accounts()

    def refresh_account(self, account_id: str) -> dict[str, Any]:
        """Force-refresh Microsoft tokens and profile."""
        for idx, acc in enumerate(self.accounts):
            if acc["id"] == account_id:
                if acc["type"] != "microsoft":
                    return self.list_accounts()
                token_data = _refresh_live_token(acc["refresh_token"])
                updated = _complete_mc_chain(
                    token_data["access_token"],
                    token_data.get("refresh_token", acc["refresh_token"]),
                    token_data.get("expires_in", 86400),
                )
                updated["card_theme"] = acc.get("card_theme", "emerald")
                updated["created_at"] = acc.get("created_at", updated["created_at"])
                self.accounts[idx] = updated
                self._save()
                ensure_account_head(updated, force=True)
                return self.list_accounts()
        raise ValueError("Аккаунт не найден.")

    def get_launch_credentials(self, account_id: str | None = None) -> dict[str, Any]:
        """Return ready-to-launch credentials, refreshing Microsoft token if expired."""
        self._load()
        target_id = account_id or self.active_id
        if not target_id:
            raise RuntimeError("Нет активного аккаунта. Добавьте Offline или Microsoft аккаунт в разделе «Аккаунты».")

        acc = next((a for a in self.accounts if a["id"] == target_id), None)
        if not acc:
            raise RuntimeError("Выбранный аккаунт не найден.")

        if acc["type"] == "offline":
            return {
                "username": acc["username"],
                "uuid": acc["uuid"].replace("-", ""),
                "token": "0",
                "user_type": "legacy",
            }

        # Microsoft account: refresh if close to expiration (15 min buffer)
        if int(time.time()) >= int(acc.get("expires_at", 0)) - 900:
            self.refresh_account(acc["id"])
            acc = next(a for a in self.accounts if a["id"] == target_id)

        return {
            "username": acc["username"],
            "uuid": acc["uuid"].replace("-", ""),
            "token": acc["access_token"],
            "user_type": "msa",
        }
