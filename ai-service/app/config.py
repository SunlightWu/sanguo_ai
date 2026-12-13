from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", "../.env.local"), extra="ignore"
    )
    ASK_MODEL_URL: str | None = None
    ASK_MODEL_NAME: str | None = None
    ASK_MODEL_API_KEY: str | None = None
    ASK_MODEL_API_STYLE: Literal["chat_completions", "responses"] = "chat_completions"
    ARK_API_KEY: str | None = None
    DATABASE_URL: str | None = None

    @property
    def key(self) -> str | None:
        return self.ASK_MODEL_API_KEY or self.ARK_API_KEY

    @property
    def configured(self) -> bool:
        return bool(
            self.ASK_MODEL_URL
            and self.ASK_MODEL_NAME
            and self.key
            and self.DATABASE_URL
        )


settings = Settings()
