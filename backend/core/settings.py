# -*- coding: utf-8 -*-
"""运行配置：全部来自环境变量，便于本地/服务器两套环境复用。"""
import os
from dataclasses import dataclass, field
from pathlib import Path

APP_NAME = "雾散 Dehaze Studio"
APP_VERSION = "1.0.0"
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_dotenv(path: Path):
    """极简 .env 读取：只支持 KEY=VALUE 与 # 注释，不覆盖已有环境变量。"""
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key, val = key.strip(), val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val
    except OSError:
        pass


_load_dotenv(PROJECT_ROOT / ".env")


def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _env_float(name, default):
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


@dataclass
class Settings:
    host: str = "127.0.0.1"
    port: int = 8010
    max_upload_mb: float = 25.0
    max_pixels: int = 24_000_000
    job_ttl: float = 1800.0
    job_limit: int = 24
    job_max_bytes: int = 256 * 1024 * 1024
    concurrency: int = 2
    timeout: float = 90.0
    allow_origins: list = field(default_factory=list)

    @property
    def max_upload_bytes(self) -> int:
        return int(self.max_upload_mb * 1024 * 1024)

    @classmethod
    def from_env(cls) -> "Settings":
        origins = [o.strip() for o in os.environ.get("DEHAZE_ALLOW_ORIGINS", "").split(",") if o.strip()]
        return cls(
            host=os.environ.get("DEHAZE_HOST", "127.0.0.1"),
            port=_env_int("DEHAZE_PORT", 8010),
            max_upload_mb=_env_float("DEHAZE_MAX_UPLOAD_MB", 25.0),
            max_pixels=_env_int("DEHAZE_MAX_PIXELS", 24_000_000),
            job_ttl=_env_float("DEHAZE_JOB_TTL", 1800.0),
            job_limit=_env_int("DEHAZE_JOB_LIMIT", 24),
            job_max_bytes=_env_int("DEHAZE_JOB_MAX_BYTES", 256 * 1024 * 1024),
            concurrency=max(1, _env_int("DEHAZE_CONCURRENCY", 2)),
            timeout=_env_float("DEHAZE_TIMEOUT", 90.0),
            allow_origins=origins,
        )
