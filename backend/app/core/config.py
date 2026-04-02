from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    REDIS_TOKEN: str = "gQAAAAAAAWIMAAIncDEzOTI1N2Q1NjU1MDI0NzUwYjMzMmM2YzExZTAxM2FiZnAxOTA2MzY"
    REDIS_HOST: str = "informed-ferret-90636.upstash.io"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    UPLOAD_DIR: str = "./data/uploads"
    DB_FILE: str = "./data/jobs.json"
    MAX_FILE_SIZE_MB: int = 50
    ALLOWED_EXTENSIONS: set[str] = {".mp3", ".wav"}
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
