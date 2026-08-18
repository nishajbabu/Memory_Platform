from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    """
    Centralized configuration management using Pydantic.
    Automatically reads from the .env file.
    """
    environment: str = "development"
    api_secret_token: str
    gemini_api_key: str
    database_url: str
    redis_url: str

    class Config:
        env_file = ".env"
        extra = "ignore" # Ignores any extra variables in the .env file

# Instantiate the settings so they can be imported across the app
settings = Settings()