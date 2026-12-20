from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from pydantic import Field

class Settings(BaseSettings):
    ENVIRONMENT : str = "development"
    DATABASE_URL : str 
    SECRET_KEY : str
    ACCESS_TOKEN_EXPIRE_MINUTE : int = 15
    REFRESH_TOKEN_EXPIRE_DAYS : int = 7
    CORS_ORIGINS : str = "http//localhost:3000"
    TEST_DATABASE_URL: str | None = None


    model_config = SettingsConfigDict(env_file= ".env",extra="ignore")

@lru_cache
def get_settings() -> Settings:
    return Settings ()
