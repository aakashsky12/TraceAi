from functools import lru_cache
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "postgresql+psycopg://traceai:traceai@localhost:5432/traceai"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = Field(min_length=32)
    access_minutes: int = Field(default=30, ge=1, le=60)
    ollama_url: str = "http://host.docker.internal:11434"
    ollama_model: str = ""
    cookie_secure: bool = False
    environment: str = "development"
    @model_validator(mode="after")
    def validate_production(self):
        if self.environment == "production" and not self.cookie_secure:
            raise ValueError("Production requires secure cookies and HTTPS")
        if self.jwt_secret.lower().startswith(("change", "replace", "example")):
            raise ValueError("Generate a random JWT secret")
        return self

@lru_cache
def settings():
    return Settings()
