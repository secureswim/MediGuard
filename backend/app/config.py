"""Configuration settings for the application."""
import os
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv()


class Settings(BaseSettings):
    """Application settings."""
    
    # MongoDB
    mongodb_uri: str = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    mongodb_db_name: str = os.getenv("MONGODB_DB_NAME", "medicine_checker")
    
    # JWT
    secret_key: str = os.getenv("SECRET_KEY", "default-secret-key")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24  # 24 hours
    
    # OpenRouter
    openrouter_api_key: str = os.getenv("OPENROUTER_API_KEY", "")
    openrouter_base_url: str = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    openrouter_model: str = os.getenv(
        "OPENROUTER_MODEL",
        "meta-llama/llama-3.1-8b-instruct:free",
    )
    openrouter_fallback_model: str = os.getenv(
        "OPENROUTER_FALLBACK_MODEL",
        "openrouter/auto",
    )
    
    # Data paths
    data_dir: str = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "Resources")
    model_path: str = os.path.join(data_dir, "best_ddi_model_kaggle.pt")
    indian_medicine_csv: str = os.path.join(data_dir, "Indian-Medicine-Dataset", "DATA", "indian_medicine_data.csv")
    
    class Config:
        env_file = ".env"


settings = Settings()
