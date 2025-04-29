"""
Dashboard module for water quality analysis visualization.

This module provides a web-based dashboard for visualizing water quality data,
model predictions, and analysis results. It includes interactive components
for exploring the data and model performance.
"""

__all__ = [
    "run_server",
]

from .app import run_server
