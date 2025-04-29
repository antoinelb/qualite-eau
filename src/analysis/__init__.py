"""
Analysis module for water quality prediction models.

This module provides functionality for analyzing model performance, evaluating predictions,
and generating insights from water quality prediction models. It includes tools for model
evaluation, feature importance analysis, and result aggregation.
"""

__all__ = [
    "Config",
    "add_comments",
    "analyse_model",
    "read_all_evaluations",
    "read_all_feature_importance",
]

from .analysis import (
    Config,
    add_comments,
    analyse_model,
    read_all_evaluations,
    read_all_feature_importance,
)
