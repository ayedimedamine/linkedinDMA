"""Centralized logging configuration for the LinkedIn service application.

Provides console and file logging with rotation support for production environments.
"""
import os
from pathlib import Path
from logging.config import dictConfig
from typing import Optional
from app.core.config import get_settings


def get_log_file_path() -> str:
    """Get the log file path based on environment.
    
    Returns:
        Path to the log file. Creates logs directory if it doesn't exist.
    """
    settings = get_settings()
    # Use LOGS_DIR env var if set, otherwise use logs/ in project root
    logs_dir = settings.LOGS_DIR
    if not logs_dir:
        # Default to logs directory in project root (2 levels up from this file)
        project_root = Path(__file__).resolve().parents[2]
        logs_dir = project_root / "logs"
    else:
        logs_dir = Path(logs_dir)
    
    # Create logs directory if it doesn't exist
    logs_dir.mkdir(parents=True, exist_ok=True)
    
    return str(logs_dir / "linkedin_service.log")


def get_logging_config(enable_file_logging: bool | None = None) -> dict:
    """Generate logging configuration dictionary.
    
    Args:
        enable_file_logging: Whether to enable file logging. If None, 
                           auto-detects based on ENVIRONMENT variable.
    
    Returns:
        dictConfig-compatible logging configuration.
    """
    settings = get_settings()
    
    if enable_file_logging is None:
        # Enable file logging in production or when LOG_TO_FILE=true
        env = settings.ENVIRONMENT.lower()
        log_to_file = settings.LOG_TO_FILE
        enable_file_logging = env == "production" or log_to_file
    
    log_level = settings.LOG_LEVEL.upper()
    
    config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "default": {
                "format": "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                "datefmt": "%Y-%m-%d %H:%M:%S",
            },
            "detailed": {
                "format": "%(asctime)s [%(levelname)s] [%(process)d] %(name)s:%(lineno)d - %(message)s",
                "datefmt": "%Y-%m-%d %H:%M:%S",
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "default",
                "level": log_level,
                "stream": "ext://sys.stdout",
            },
        },
        "root": {
            "handlers": ["console"],
            "level": log_level,
        },
        "loggers": {
            # Application loggers
            "app": {
                "level": log_level,
                "propagate": True,
            },
            # Reduce noise from uvicorn
            "uvicorn": {
                "level": "INFO",
                "propagate": True,
            },
            "uvicorn.access": {
                "level": "INFO",
                "propagate": False,
                "handlers": ["console"],
            },
            "uvicorn.error": {
                "level": "INFO",
                "propagate": True,
            },
        },
    }
    
    # Add file handler if enabled
    if enable_file_logging:
        log_file = get_log_file_path()
        max_bytes = settings.LOG_MAX_BYTES
        backup_count = settings.LOG_BACKUP_COUNT
        
        config["handlers"]["file"] = {
            "class": "logging.handlers.RotatingFileHandler",
            "formatter": "detailed",
            "level": log_level,
            "filename": log_file,
            "maxBytes": max_bytes,
            "backupCount": backup_count,
            "encoding": "utf-8",
        }
        
        # Add file handler to root and app loggers
        config["root"]["handlers"].append("file")
        
        # Also log uvicorn access logs to file in production
        if "uvicorn.access" in config["loggers"]:
            config["loggers"]["uvicorn.access"]["handlers"].append("file")
    
    return config


DEFAULT_LOGGING = get_logging_config(enable_file_logging=False)


def configure_logging(config: dict | None = None, enable_file_logging: bool | None = None) -> None:
    """Configure logging for the application.

    Args:
        config: A dictConfig-style mapping. If None, generates configuration automatically.
        enable_file_logging: Whether to enable file logging. If None, auto-detects.
    """
    if config is None:
        config = get_logging_config(enable_file_logging=enable_file_logging)
    
    dictConfig(config)
    
    # Log the configuration
    import logging
    logger = logging.getLogger("app.core.logging")
    handlers = [h.__class__.__name__ for h in logging.getLogger().handlers]
    logger.info(f"Logging configured with handlers: {', '.join(handlers)}")
    
    if enable_file_logging or (enable_file_logging is None and any("File" in h for h in handlers)):
        log_file = get_log_file_path()
        logger.info(f"File logging enabled: {log_file}")

