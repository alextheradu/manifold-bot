from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    manifold_api_key: str
    brave_search_api_key: str
    brave_search_base_url: str = "https://search.hackclub.com/res/v1/web/search"
    openrouter_api_key: str
    openrouter_model: str = "anthropic/claude-sonnet-4-5"
    max_bet_amount: float = 25.0
    max_turn_bet_amount: float = 100.0
    min_edge_threshold: float = 0.05
    low_mana_threshold: float = 100.0
    low_mana_beg_cooldown_minutes: int = 720
    scheduler_interval_minutes: int = 10
    database_path: str = "bot.db"
    admin_password: str = ""


settings = Settings()
