from pathlib import Path

from starlette.config import Config

"""
Configuration module for the water quality dashboard.

This module loads configuration settings from environment variables or .env file
for the dashboard application, including debug mode, host, port, and default
configuration file path.
"""

config = Config(".env")

DEBUG = config("DEBUG", cast=bool, default=False)
RELOAD = config("RELOAD", cast=bool, default=False)
HOST = config("HOST", default="127.0.0.1")
PORT = config("PORT", cast=int, default=8000)
DEFAULT_CONFIG = config(
    "DEFAULT_CONFIG",
    cast=Path,
    default=Path(__file__).parent / ".." / ".." / "config" / "dev.yml",
)
