"""
Configuration settings for Missing Person Finding System API
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings and configuration"""
    
    # Application
    APP_NAME: str = "Missing Person Finding System API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    
    # API Settings
    API_PREFIX: str = "/api"
    CORS_ORIGINS: list = ["*"]  # Update for production
    
    # Database
    DATABASE_URL: str = "sqlite:///./missing_persons.db"
    # For PostgreSQL, use format: "postgresql://user:password@localhost/dbname"
    
    # File Storage
    BASE_DIR: Path = Path(__file__).parent
    UPLOAD_DIR: Path = BASE_DIR / "uploads"
    REFERENCE_IMAGES_DIR: Path = BASE_DIR / "reference_images"
    MAX_UPLOAD_SIZE: int = 10 * 1024 * 1024  # 10MB
    ALLOWED_EXTENSIONS: set = {".jpg", ".jpeg", ".png"}
    
    # Face Recognition
    FACE_MATCH_TOLERANCE: float = 0.6  # Lower is stricter
    FACE_DETECTION_MODEL: int = 1  # MediaPipe: 0=short-range, 1=full-range
    MIN_DETECTION_CONFIDENCE: float = 0.5
    
    # CCTV Integration
    CCTV_SYNC_INTERVAL: int = 30  # seconds
    CCTV_API_ENABLED: bool = True
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Create settings instance
settings = Settings()

# Ensure upload directories exist
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
settings.REFERENCE_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
