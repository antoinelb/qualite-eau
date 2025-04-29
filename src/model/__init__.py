"""
Model module for the water quality prediction project.

This module provides the interfaces and implementations for various predictive models
used in water quality prediction, including configuration, model creation, and evaluation.
"""

__all__ = [
    "Config",
    "Model",
    "add_comments",
    "get_model",
    "parse_config",
]

from .model import Config, Model, add_comments, get_model, parse_config
