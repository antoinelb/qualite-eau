"""
Data module for water quality analysis.

This module provides functionality for loading, processing, and managing water quality data,
including quality metrics, flow data, weather data, and data joining/splitting operations.
"""

__all__ = [
    "Config",
    "add_comments",
    "read_data",
]

from .data import Config, add_comments, read_data
