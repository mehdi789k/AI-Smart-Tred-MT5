from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Smart Trade MT5"
    environment: str = "dev"
    debug: bool = False

    database_url: str = "postgresql+psycopg://postgres:***@localhost:5432/ai_smart_trading"
    timezone: str = "Asia/Tehran"
    sql_echo: bool = False

    paper_only: bool = True
    live_demo: bool = False
    live_approval_enabled: bool = False
    live_shadow: bool = False
    live_max_volume: float = 0.01
    live_max_open_positions: int = 1
    live_max_daily_loss_pct: float = 1.0
    live_max_total_drawdown_pct: float = 10.0
    live_magic: int = 20261218
    custom_strategy_execution_enabled: bool = False
    allow_fake_mt5: bool = False

    log_level: str = "INFO"
    log_dir: Path = PROJECT_ROOT / "logs"
    log_json: bool = True
    log_max_bytes: int = 10_000_000
    log_backup_count: int = 5
    log_retention_days: int = 30
    log_max_rows: int = 200_000
    log_purge_enabled: bool = True
    log_purge_mode: str = "manual"
    log_purge_interval_minutes: int = 60
    backup_dir: Path = PROJECT_ROOT / "backups"
    backup_offsite_dir: Path = PROJECT_ROOT / "backups" / "offsite"
    backup_retention_days: int = 14
    backup_staging_database: str = "ai_smart_trading_restore"
    backup_encryption_key_env: str = "BACKUP_ENCRYPTION_KEY"

    mt5_terminal_path: str = r"C:\Program Files\MetaTrader 5\terminal64.exe"
    mt5_login: str | None = None
    mt5_password: str | None = None
    mt5_server: str | None = None
    mt5_timeout: float = 10.0


@lru_cache
def get_settings() -> Settings:
    return Settings()