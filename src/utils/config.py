import hashlib
from typing import Any

"""
Utility module for configuration management.

This module provides functions for working with configuration dictionaries,
including hashing configurations for tracking and caching purposes.
"""

############
# external #
############


def hash_config(config: dict[str, Any], prev_hash: str = "") -> str:
    """
    Compute a hash for a configuration dictionary.
    
    Parameters
    ----------
    config : dict[str, Any]
        Configuration dictionary to hash
    prev_hash : str, default ""
        Previous hash to incorporate into the new hash
        
    Returns
    -------
    str
        Hash string for the configuration
    """
    prev_hash_ = prev_hash.split("_")
    config = _prepare_config_for_hashing(config)
    hash_ = hashlib.sha256(str(config).encode()).hexdigest()[:8]
    if len(prev_hash_) == 2:
        return f"{hash_}_{prev_hash_[1]}"
    else:
        return hash_


############
# internal #
############


def _prepare_config_for_hashing(config: Any) -> Any:
    """
    Prepare a configuration object for hashing by sorting keys and filtering.
    
    Parameters
    ----------
    config : Any
        Configuration object to prepare
        
    Returns
    -------
    Any
        Prepared configuration object with consistent ordering
    """
    if isinstance(config, dict):
        return {
            key: _prepare_config_for_hashing(config[key])
            for key in sorted(config)
            if key != "hash"
        }
    elif isinstance(config, list):
        return [_prepare_config_for_hashing(x) for x in config]
    else:
        return config
