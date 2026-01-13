#!/usr/bin/env python3
"""Test script to verify logging configuration.

This script tests both console and file logging to ensure the centralized
logging system is working correctly.
"""
import os
import sys
import logging
from pathlib import Path

# Add app directory to path
sys.path.insert(0, str(Path(__file__).parent))

# Set environment for testing
os.environ["LOG_TO_FILE"] = "true"
os.environ["LOG_LEVEL"] = "DEBUG"

from app.core.logging import configure_logging, get_log_file_path

def test_logging():
    """Test the logging configuration."""
    print("=" * 60)
    print("Testing Centralized Logging Configuration")
    print("=" * 60)
    
    # Configure logging with file output enabled
    configure_logging(enable_file_logging=True)
    
    # Get log file path
    log_file = get_log_file_path()
    print(f"\n✓ Log file path: {log_file}")
    print(f"✓ Log file exists: {Path(log_file).exists()}")
    
    # Create test loggers
    loggers = {
        "app": logging.getLogger("app"),
        "app.api.data": logging.getLogger("app.api.data"),
        "app.access": logging.getLogger("app.access"),
        "app.oauth.service": logging.getLogger("app.oauth.service"),
    }
    
    print(f"\n✓ Created {len(loggers)} test loggers")
    
    # Test different log levels
    print("\nTesting log levels (check console and log file):")
    print("-" * 60)
    
    for name, logger in loggers.items():
        print(f"\nLogger: {name}")
        logger.debug(f"[{name}] DEBUG level test message")
        logger.info(f"[{name}] INFO level test message")
        logger.warning(f"[{name}] WARNING level test message")
        logger.error(f"[{name}] ERROR level test message")
    
    # Test exception logging
    print("\nTesting exception logging:")
    print("-" * 60)
    try:
        raise ValueError("This is a test exception")
    except Exception as e:
        loggers["app"].exception("Caught test exception")
    
    # Check log file content
    if Path(log_file).exists():
        print(f"\n✓ Log file created successfully")
        print(f"✓ Log file size: {Path(log_file).stat().st_size} bytes")
        
        print("\nLast 10 lines from log file:")
        print("-" * 60)
        with open(log_file, "r") as f:
            lines = f.readlines()
            for line in lines[-10:]:
                print(line.rstrip())
    else:
        print(f"\n✗ Log file not found: {log_file}")
    
    print("\n" + "=" * 60)
    print("Logging test complete!")
    print("=" * 60)

if __name__ == "__main__":
    test_logging()
