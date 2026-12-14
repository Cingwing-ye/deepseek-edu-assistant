from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "DeepSeek 教育问答助手"
    debug: bool = False
    secret_key: str = "dev-only-change-me"

    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-flash"
    deepseek_timeout: float = 60.0

    @property
    def sqlalchemy_url(self) -> URL:
        # 强制使用本地 SQLite 数据库，忽略 .env 中可能残留的 MySQL 配置
        return make_url("sqlite:///./ds_edu.db")


@lru_cache
def get_settings() -> Settings:
    return Settings()
