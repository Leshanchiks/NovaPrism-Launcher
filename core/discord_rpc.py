"""Zero-dependency Discord Rich Presence over Windows Named Pipe IPC."""

from __future__ import annotations

import json
import os
import struct
import threading
import time
import uuid
from typing import Any

# Standard Minecraft Java Edition Discord Application ID (fallback public client id for rich presence)
DEFAULT_DISCORD_CLIENT_ID = "1218314820468412456"


class DiscordRPC:
    """Lightweight Windows Named Pipe Discord IPC client."""

    def __init__(self, client_id: str = DEFAULT_DISCORD_CLIENT_ID) -> None:
        self.client_id = client_id
        self._pipe: Any = None
        self._lock = threading.Lock()
        self._enabled = True

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)
        if not self._enabled:
            self.disconnect()

    def _send_frame(self, opcode: int, payload: dict[str, Any]) -> None:
        if not self._pipe:
            return
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        header = struct.pack("<II", opcode, len(data))
        self._pipe.write(header + data)
        self._pipe.flush()

    def _read_frame(self) -> tuple[int, dict[str, Any]] | None:
        if not self._pipe:
            return None
        hdr = self._pipe.read(8)
        if len(hdr) < 8:
            return None
        opcode, length = struct.unpack("<II", hdr)
        body = self._pipe.read(length)
        return opcode, json.loads(body.decode("utf-8", errors="replace"))

    def connect(self) -> bool:
        if self._pipe:
            return True
        if not self._enabled:
            return False
        for i in range(10):
            pipe_path = rf"\\.\pipe\discord-ipc-{i}"
            try:
                fh = open(pipe_path, "r+b", buffering=0)
                self._pipe = fh
                self._send_frame(0, {"v": 1, "client_id": self.client_id})
                self._read_frame()
                return True
            except Exception:
                self.disconnect()
        return False

    def disconnect(self) -> None:
        if self._pipe:
            try:
                self._pipe.close()
            except Exception:
                pass
            self._pipe = None

    def set_activity(
        self,
        details: str,
        state: str = "",
        start_timestamp: int | None = None,
    ) -> None:
        """Non-blocking activity update (silently ignored if Discord is not running)."""
        if not self._enabled:
            return

        def worker() -> None:
            with self._lock:
                try:
                    if not self.connect():
                        return
                    activity: dict[str, Any] = {
                        "details": details[:128],
                        "assets": {
                            "large_image": "minecraft",
                            "large_text": "NovaPrism Launcher · by Levas_Ananas",
                        },
                    }
                    if state:
                        activity["state"] = state[:128]
                    if start_timestamp:
                        activity["timestamps"] = {"start": int(start_timestamp)}

                    self._send_frame(
                        1,
                        {
                            "cmd": "SET_ACTIVITY",
                            "args": {"pid": os.getpid(), "activity": activity},
                            "nonce": str(uuid.uuid4()),
                        },
                    )
                    self._read_frame()
                except Exception:
                    self.disconnect()

        threading.Thread(target=worker, daemon=True).start()
