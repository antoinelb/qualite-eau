import hashlib
from typing import Any

############
# external #
############


def hash_config(config: dict[str, Any], prev_hash: str = "") -> str:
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
