from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None


PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class DbConfig:
    host: str
    port: int
    database: str
    user: str
    password: str
    timezone: str
    export_dir: Path

    def to_conninfo(self) -> str:
        return (
            f"host={self.host} "
            f"port={self.port} "
            f"dbname={self.database} "
            f"user={self.user} "
            f"password={self.password} "
            f"connect_timeout=5"
        )


def _fallback_load_env(env_path: Path) -> None:
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
            val = val[1:-1]
        if key and key not in os.environ:
            os.environ[key] = val


def resolve_env_path(explicit_path: str | None = None) -> Path | None:
    if explicit_path:
        p = Path(explicit_path).expanduser().resolve()
        return p if p.is_file() else None
    candidates = [
        Path.cwd() / ".env",
        PROJECT_ROOT / ".env",
    ]
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def load_config(explicit_env_path: str | None = None) -> DbConfig:
    env_path = resolve_env_path(explicit_env_path)
    if env_path is not None:
        if load_dotenv is not None:
            load_dotenv(dotenv_path=env_path, override=False)
        else:
            _fallback_load_env(env_path)

    host = os.environ.get("POSTGRES_HOST", "localhost").strip() or "localhost"
    port_raw = os.environ.get("POSTGRES_PORT", "5432").strip() or "5432"
    try:
        port = int(port_raw)
        if not (1 <= port <= 65535):
            raise ValueError
    except ValueError as exc:
        raise ValueError(f"POSTGRES_PORT không hợp lệ: {port_raw}") from exc

    database = os.environ.get("POSTGRES_DB", "favorites_db").strip() or "favorites_db"
    user = os.environ.get("POSTGRES_USER", "favorites_user").strip() or "favorites_user"
    password = os.environ.get("POSTGRES_PASSWORD", "")
    if not password:
        raise ValueError("Thiếu POSTGRES_PASSWORD trong .env hoặc biến môi trường.")

    timezone = os.environ.get("PGTZ", "UTC").strip() or "UTC"
    raw_export = os.environ.get("APP_EXPORT_DIR", "./data").strip() or "./data"
    export_path = Path(raw_export)
    if not export_path.is_absolute():
        export_path = (PROJECT_ROOT / export_path).resolve()

    return DbConfig(
        host=host,
        port=port,
        database=database,
        user=user,
        password=password,
        timezone=timezone,
        export_dir=export_path,
    )
