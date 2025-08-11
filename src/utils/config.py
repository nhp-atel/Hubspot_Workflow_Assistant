"""Configuration management for the HubSpot Workflow Assistant."""

import os
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application configuration settings."""
    
    # LLM Configuration
    openai_api_key: str = Field(..., env="OPENAI_API_KEY")
    langsmith_api_key: Optional[str] = Field(None, env="LANGSMITH_API_KEY")
    langsmith_project: str = Field("hubspot-workflow-assistant", env="LANGSMITH_PROJECT")
    
    # Database Configuration
    database_url: str = Field(..., env="DATABASE_URL")
    vector_store_path: str = Field("./data/vector_store", env="VECTOR_STORE_PATH")
    
    # n8n Configuration
    n8n_base_url: str = Field("http://localhost:5678", env="N8N_BASE_URL")
    n8n_api_key: Optional[str] = Field(None, env="N8N_API_KEY")
    
    # HubSpot Configuration
    hubspot_api_key: Optional[str] = Field(None, env="HUBSPOT_API_KEY")
    hubspot_base_url: str = Field("https://api.hubapi.com", env="HUBSPOT_BASE_URL")
    
    # API Configuration
    api_host: str = Field("0.0.0.0", env="API_HOST")
    api_port: int = Field(8000, env="API_PORT")
    debug: bool = Field(True, env="DEBUG")
    
    # Webhook Configuration
    webhook_secret: Optional[str] = Field(None, env="WEBHOOK_SECRET")
    
    # Logging
    log_level: str = Field("INFO", env="LOG_LEVEL")
    log_format: str = Field("structured", env="LOG_FORMAT")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get application settings."""
    return settings