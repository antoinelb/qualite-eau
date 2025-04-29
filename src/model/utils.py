import importlib
from pathlib import Path
from types import ModuleType

"""
Utility functions for model discovery and management.

This module provides utility functions for dynamically discovering and importing
model implementations, as well as defining constants used throughout the model module.
"""

#########
# types #
#########


MODELS = tuple(
    file.stem
    for file in Path(__file__).parent.glob("*.py")
    if file.stem not in ("__init__", "model", "utils")
)

default_model = "linear_regression"

############
# external #
############


def get_module(type_: str) -> ModuleType:
    """
    Get the module for a specific model type.
    
    Parameters
    ----------
    type_ : str
        Name of the model type to import
        
    Returns
    -------
    ModuleType
        Imported module for the specified model type
        
    Raises
    ------
    NotImplementedError
        If the model type doesn't exist
    """
    try:
        return importlib.import_module(
            f"src.model.{type_}",
        )
    except ModuleNotFoundError as exc:
        raise NotImplementedError(f"There is no model type {type_}.") from exc
