"""
coding-plan-usage-monitor/core/config_store.py
Configuration management with Windows DPAPI encryption for API keys.
"""

import json
import base64
import os
import uuid
from typing import Optional, List
from dataclasses import dataclass, asdict

from cryptography.fernet import Fernet


# ── Windows DPAPI helpers ────────────────────────────────────

def _dpapi_encrypt(plaintext: bytes) -> bytes:
    """Encrypt data using Windows DPAPI (CryptProtectData)."""
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", wintypes.LPBYTE),
        ]

    pDataIn = DATA_BLOB(len(plaintext), ctypes.cast(plaintext, wintypes.LPBYTE))
    pDataOut = DATA_BLOB()

    crypt32 = ctypes.windll.crypt32
    if not crypt32.CryptProtectData(
        ctypes.byref(pDataIn),
        None,  # description
        None,  # optional entropy
        None,  # reserved
        None,  # prompt struct
        0,     # flags
        ctypes.byref(pDataOut),
    ):
        raise RuntimeError("CryptProtectData failed")

    encrypted = ctypes.string_at(pDataOut.pbData, pDataOut.cbData)
    # LocalFree is not strictly necessary for small allocations but good practice
    kernel32 = ctypes.windll.kernel32
    kernel32.LocalFree(pDataOut.pbData)
    return encrypted


def _dpapi_decrypt(ciphertext: bytes) -> bytes:
    """Decrypt data using Windows DPAPI (CryptUnprotectData)."""
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", wintypes.LPBYTE),
        ]

    pDataIn = DATA_BLOB(len(ciphertext), ctypes.cast(ciphertext, wintypes.LPBYTE))
    pDataOut = DATA_BLOB()

    crypt32 = ctypes.windll.crypt32
    if not crypt32.CryptUnprotectData(
        ctypes.byref(pDataIn),
        None,  # description
        None,  # optional entropy
        None,  # reserved
        None,  # prompt struct
        0,     # flags
        ctypes.byref(pDataOut),
    ):
        raise RuntimeError("CryptUnprotectData failed")

    decrypted = ctypes.string_at(pDataOut.pbData, pDataOut.cbData)
    kernel32 = ctypes.windll.kernel32
    kernel32.LocalFree(pDataOut.pbData)
    return decrypted


# ── Fernet key backed by DPAPI ───────────────────────────────

_KEY_FILE_NAME = "fernet.key"


def _get_or_create_fernet_key() -> bytes:
    app_dir = os.path.join(os.path.expanduser("~"), ".coding-plan-usage-monitor")
    key_path = os.path.join(app_dir, _KEY_FILE_NAME)

    if os.path.exists(key_path):
        with open(key_path, "rb") as f:
            encrypted_key = f.read()
        return _dpapi_decrypt(encrypted_key)

    key = Fernet.generate_key()
    encrypted_key = _dpapi_encrypt(key)
    with open(key_path, "wb") as f:
        f.write(encrypted_key)
    return key


_fernet: Optional[Fernet] = None


def _get_fernet() -> Fernet:
    global _fernet
    if _fernet is None:
        _fernet = Fernet(_get_or_create_fernet_key())
    return _fernet


def encrypt_api_key(api_key: str) -> str:
    """Encrypt an API key string; returns base64-encoded ciphertext."""
    if not api_key:
        return ""
    f = _get_fernet()
    return base64.urlsafe_b64encode(f.encrypt(api_key.encode("utf-8"))).decode("ascii")


def decrypt_api_key(ciphertext: str) -> str:
    """Decrypt a base64-encoded ciphertext back to API key string."""
    if not ciphertext:
        return ""
    f = _get_fernet()
    return f.decrypt(base64.urlsafe_b64decode(ciphertext.encode("ascii"))).decode("utf-8")


# ── Config models ────────────────────────────────────────────

@dataclass
class PlatformConfig:
    id: str
    name: str
    platform_type: str          # 'volcengine' | 'qianfan' | 'jdcloud' | 'codebuddy'
    base_url: str
    api_key: str                # plaintext (encrypted before storage)
    is_enabled: bool = True
    
    # 三种周期的限额（可同时设置）
    limit_5h_token: Optional[int] = None
    limit_5h_request: Optional[int] = None
    limit_weekly_token: Optional[int] = None
    limit_weekly_request: Optional[int] = None
    limit_monthly_token: Optional[int] = None
    limit_monthly_request: Optional[int] = None
    
    # 周期起始日（默认周从周一开始，月从1号开始）
    weekly_start_day: Optional[int] = None  # 0=周一, 1=周二, ..., 6=周日
    monthly_start_day: Optional[int] = None  # 1-28（每月几号重置）
    
    # 初始用量百分比（用于同步已有用量）
    initial_weekly_percent: Optional[float] = None  # 0-100
    initial_monthly_percent: Optional[float] = None  # 0-100
    
    # 用量分析基准值（用于计算每请求token数）
    analysis_base_requests: Optional[int] = None
    analysis_base_tokens: Optional[int] = None

    def mask_key(self) -> str:
        if len(self.api_key) <= 8:
            return "****"
        return self.api_key[:4] + "****" + self.api_key[-4:]


# ── Config store ─────────────────────────────────────────────

_CONFIG_FILE = "config.json"


class ConfigStore:
    _instance: Optional["ConfigStore"] = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, "_initialized"):
            return
        self._initialized = True

        self.app_dir = os.path.join(os.path.expanduser("~"), ".coding-plan-usage-monitor")
        os.makedirs(self.app_dir, exist_ok=True)
        self.config_path = os.path.join(self.app_dir, _CONFIG_FILE)
        self._platforms: List[PlatformConfig] = []
        self._load()

    def _load(self) -> None:
        if not os.path.exists(self.config_path):
            self._platforms = []
            return

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            self._platforms = []
            return

        self._platforms = []
        for item in data.get("platforms", []):
            # 迁移旧格式（单一限额）到新格式（三种限额）
            old_token_limit = item.get("total_token_limit")
            old_request_limit = item.get("total_request_limit")
            old_reset_cycle = item.get("reset_cycle", "monthly")
            
            # 如果使用旧格式，迁移到对应的周期
            limit_5h_token = item.get("limit_5h_token")
            limit_5h_request = item.get("limit_5h_request")
            limit_weekly_token = item.get("limit_weekly_token")
            limit_weekly_request = item.get("limit_weekly_request")
            limit_monthly_token = item.get("limit_monthly_token")
            limit_monthly_request = item.get("limit_monthly_request")
            
            # 旧格式迁移
            if old_token_limit is not None and limit_5h_token is None and limit_weekly_token is None and limit_monthly_token is None:
                if old_reset_cycle == "5hour":
                    limit_5h_token = old_token_limit
                    limit_5h_request = old_request_limit
                elif old_reset_cycle == "weekly":
                    limit_weekly_token = old_token_limit
                    limit_weekly_request = old_request_limit
                else:
                    limit_monthly_token = old_token_limit
                    limit_monthly_request = old_request_limit
            
            self._platforms.append(PlatformConfig(
                id=item.get("id", str(uuid.uuid4())),
                name=item.get("name", ""),
                platform_type=item.get("platform_type", ""),
                base_url=item.get("base_url", ""),
                api_key=decrypt_api_key(item.get("encrypted_api_key", "")),
                is_enabled=item.get("is_enabled", True),
                limit_5h_token=limit_5h_token,
                limit_5h_request=limit_5h_request,
                limit_weekly_token=limit_weekly_token,
                limit_weekly_request=limit_weekly_request,
                limit_monthly_token=limit_monthly_token,
                limit_monthly_request=limit_monthly_request,
                weekly_start_day=item.get("weekly_start_day"),
                monthly_start_day=item.get("monthly_start_day"),
                initial_weekly_percent=item.get("initial_weekly_percent"),
                initial_monthly_percent=item.get("initial_monthly_percent"),
                analysis_base_requests=item.get("analysis_base_requests"),
                analysis_base_tokens=item.get("analysis_base_tokens"),
            ))

    def _save(self) -> None:
        data = {
            "platforms": [
                {
                    "id": p.id,
                    "name": p.name,
                    "platform_type": p.platform_type,
                    "base_url": p.base_url,
                    "encrypted_api_key": encrypt_api_key(p.api_key),
                    "is_enabled": p.is_enabled,
                    "limit_5h_token": p.limit_5h_token,
                    "limit_5h_request": p.limit_5h_request,
                    "limit_weekly_token": p.limit_weekly_token,
                    "limit_weekly_request": p.limit_weekly_request,
                    "limit_monthly_token": p.limit_monthly_token,
                    "limit_monthly_request": p.limit_monthly_request,
                    "weekly_start_day": p.weekly_start_day,
                    "monthly_start_day": p.monthly_start_day,
                    "initial_weekly_percent": p.initial_weekly_percent,
                    "initial_monthly_percent": p.initial_monthly_percent,
                    "analysis_base_requests": p.analysis_base_requests,
                    "analysis_base_tokens": p.analysis_base_tokens,
                }
                for p in self._platforms
            ]
        }
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    # ── CRUD ───────────────────────────────────────────────────

    def add_platform(self, config: PlatformConfig) -> None:
        if not config.id:
            config.id = str(uuid.uuid4())
        self._platforms.append(config)
        self._save()

    def update_platform(self, config: PlatformConfig) -> None:
        for i, p in enumerate(self._platforms):
            if p.id == config.id:
                self._platforms[i] = config
                self._save()
                return

    def delete_platform(self, platform_id: str) -> None:
        self._platforms = [p for p in self._platforms if p.id != platform_id]
        self._save()

    def get_platform(self, platform_id: str) -> Optional[PlatformConfig]:
        for p in self._platforms:
            if p.id == platform_id:
                return p
        return None

    def get_all_platforms(self) -> List[PlatformConfig]:
        return list(self._platforms)

    def get_enabled_platforms(self) -> List[PlatformConfig]:
        return [p for p in self._platforms if p.is_enabled]

    # ── Backup / restore ───────────────────────────────────────

    def export_config(self, path: str) -> None:
        """Export config to JSON with masked API keys."""
        data = {
            "platforms": [
                {
                    "id": p.id,
                    "name": p.name,
                    "platform_type": p.platform_type,
                    "base_url": p.base_url,
                    "api_key": p.mask_key(),
                    "is_enabled": p.is_enabled,
                    "limit_5h_token": p.limit_5h_token,
                    "limit_5h_request": p.limit_5h_request,
                    "limit_weekly_token": p.limit_weekly_token,
                    "limit_weekly_request": p.limit_weekly_request,
                    "limit_monthly_token": p.limit_monthly_token,
                    "limit_monthly_request": p.limit_monthly_request,
                }
                for p in self._platforms
            ]
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def import_config(self, path: str) -> None:
        """Import config from JSON. API keys must be re-entered manually."""
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        for item in data.get("platforms", []):
            self._platforms.append(PlatformConfig(
                id=item.get("id", str(uuid.uuid4())),
                name=item.get("name", ""),
                platform_type=item.get("platform_type", ""),
                base_url=item.get("base_url", ""),
                api_key="",  # user must re-enter
                is_enabled=item.get("is_enabled", True),
                limit_5h_token=item.get("limit_5h_token"),
                limit_5h_request=item.get("limit_5h_request"),
                limit_weekly_token=item.get("limit_weekly_token"),
                limit_weekly_request=item.get("limit_weekly_request"),
                limit_monthly_token=item.get("limit_monthly_token"),
                limit_monthly_request=item.get("limit_monthly_request"),
            ))
        self._save()

    def reset_to_defaults(self) -> None:
        self._platforms = []
        self._save()
