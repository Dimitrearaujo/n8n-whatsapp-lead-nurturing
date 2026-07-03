"""
rate_limiter.py — Controle de limite diario de envios por canal (WhatsApp, Email).

Usado como biblioteca standalone e exposto via webhook.py para o n8n
consultar antes de cada disparo do workflow de lead nurturing.
"""

import json
import os
import random
import time
from datetime import date
from pathlib import Path

DEFAULT_LIMITS = {
    "whatsapp": 30,
    "email": 200,
}

DELAY_RANGES = {
    "whatsapp": (60, 120),
    "email": (15, 30),
}

STATE_PATH = Path(os.environ.get("RATE_LIMITER_STATE", "./data/rate_limits.json"))
LOCK_PATH = STATE_PATH.parent / "rate_limits.lock"
LOCK_TIMEOUT = 10


class FileLock:
    """Lock baseado em arquivo, sem dependencias externas (seguro entre processos)."""

    def __init__(self, lock_path: Path):
        self.lock_path = lock_path
        self._acquired = False

    def acquire(self, timeout: float = LOCK_TIMEOUT) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                self._acquired = True
                return True
            except FileExistsError:
                try:
                    mtime = self.lock_path.stat().st_mtime
                    if time.time() - mtime > LOCK_TIMEOUT:
                        self.lock_path.unlink(missing_ok=True)
                        continue
                except FileNotFoundError:
                    continue
                time.sleep(0.05)
        self.lock_path.unlink(missing_ok=True)
        return False

    def release(self):
        if self._acquired:
            self.lock_path.unlink(missing_ok=True)
            self._acquired = False

    def __enter__(self):
        if not self.acquire():
            raise RuntimeError(f"Nao foi possivel adquirir lock: {self.lock_path}")
        return self

    def __exit__(self, *_):
        self.release()


def _default_state() -> dict:
    today = date.today().isoformat()
    return {
        "channels": {
            channel: {"limit": limit, "sent_today": 0, "date": today}
            for channel, limit in DEFAULT_LIMITS.items()
        },
        "updated_at": today,
    }


def _load_state() -> dict:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not STATE_PATH.exists():
        return _default_state()
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return _default_state()


def _save_state(state: dict):
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def reset_if_new_day():
    """Zera contadores diarios quando a data muda. Thread/process-safe via FileLock."""
    today = date.today().isoformat()
    with FileLock(LOCK_PATH):
        state = _load_state()
        changed = False
        for channel in list(state.get("channels", {}).keys()):
            if state["channels"][channel].get("date") != today:
                state["channels"][channel]["sent_today"] = 0
                state["channels"][channel]["date"] = today
                changed = True
        if changed:
            state["updated_at"] = today
            _save_state(state)


def can_send(channel: str) -> bool:
    """True se o canal ainda esta abaixo do limite diario configurado."""
    channel = channel.lower()
    reset_if_new_day()
    with FileLock(LOCK_PATH):
        state = _load_state()
        ch = state.get("channels", {}).get(channel)
        if ch is None:
            return True
        return ch["sent_today"] < ch["limit"]


def record_send(channel: str):
    """Incrementa o contador de envios do canal para o dia atual."""
    channel = channel.lower()
    today = date.today().isoformat()
    with FileLock(LOCK_PATH):
        state = _load_state()
        channels = state.setdefault("channels", {})
        if channel not in channels:
            channels[channel] = {"limit": DEFAULT_LIMITS.get(channel, 50), "sent_today": 0, "date": today}
        if channels[channel].get("date") != today:
            channels[channel]["sent_today"] = 0
            channels[channel]["date"] = today
        channels[channel]["sent_today"] += 1
        state["updated_at"] = today
        _save_state(state)


def get_delay(channel: str) -> float:
    """Delay aleatorio (segundos) recomendado entre envios do canal, para simular ritmo humano."""
    lo, hi = DELAY_RANGES.get(channel.lower(), (30, 60))
    return round(random.uniform(lo, hi), 2)


def get_status() -> dict:
    """Retorna limites e uso atual de todos os canais configurados."""
    reset_if_new_day()
    with FileLock(LOCK_PATH):
        state = _load_state()

    channels = {}
    for channel, data in state.get("channels", {}).items():
        limit = data.get("limit", DEFAULT_LIMITS.get(channel, 50))
        sent = data.get("sent_today", 0)
        channels[channel] = {
            "limit": limit,
            "sent_today": sent,
            "remaining": max(0, limit - sent),
            "date": data.get("date", date.today().isoformat()),
        }
    return {"channels": channels, "updated_at": state.get("updated_at", date.today().isoformat())}
