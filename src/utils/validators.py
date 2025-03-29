import hashlib
import random
from typing import Any, Callable

import pydantic

############
# external #
############


def hash_config(ignore: list[str] = []) -> Callable[..., Any]:
    def fct_(model: pydantic.BaseModel) -> pydantic.BaseModel:
        model.hash = _hash_config(  # pyright: ignore
            {
                key: val
                for key, val in model.model_dump().items()
                if key not in ignore
            },
            model.hash,  # pyright: ignore
        )
        return model

    return pydantic.model_validator(mode="after")(fct_)  # pyright: ignore


def parse_config(field: str, fct: Callable) -> Callable:  # pyright: ignore
    def fct_(
        cls: type[pydantic.BaseModel],  # pyright: ignore
        val: dict[str, Any] | pydantic.BaseModel | None,
    ) -> pydantic.BaseModel:
        if isinstance(val, pydantic.BaseModel):
            return val
        elif val is None:
            return fct()  # pyright: ignore
        else:
            return fct(val)  # pyright: ignore

    return pydantic.field_validator(field, mode="before")(fct_)


def set_field(field: str, value: Any) -> Callable:  # pyright: ignore
    def fct_(
        cls: type[pydantic.BaseModel], val: Any  # pyright: ignore
    ) -> Any:
        return value

    return pydantic.field_validator(field, mode="before")(fct_)


def set_seed_if_missing(field: str) -> Callable:  # pyright: ignore
    def fct_(val: int) -> int:
        if val == 0:
            return random.randint(0, 100_000)  # nosec
        else:
            return val

    return pydantic.field_validator(field, mode="before")(fct_)


def verify_between(  # pyright: ignore
    field: str, low: float, high: float, inclusive: bool = True
) -> Callable:  # pyright: ignore
    if high < low:
        raise ValueError("The upper limit can't be lower than the lower one.")
    if low == high and not inclusive:
        raise ValueError(
            "The lower limit can't be equal to the higher one "
            + "if not inclusive."
        )

    def fct_(
        cls: type[pydantic.BaseModel], val: float  # pyright: ignore
    ) -> float:
        if inclusive:
            if not low <= val <= high:
                raise ValueError(
                    f"The value of `{field}` must be in [{low}, {high}]."
                )
        else:
            if not low <= val < high:
                raise ValueError(
                    f"The value of `{field}` must be in [{low}, {high})."
                )
        return val

    return pydantic.field_validator(field, mode="before")(fct_)


def verify_greater(  # pyright: ignore
    field: str, n: int, equal: bool = False
) -> Callable:  # pyright: ignore
    def fct_(
        cls: type[pydantic.BaseModel], val: float  # type: ignore
    ) -> float:
        if equal:
            if val < n:
                raise ValueError(
                    f"The value of `{field}` must be greater or equal to {n}."
                )
        else:
            if val <= n:
                raise ValueError(
                    f"The value of `{field}` must be greater than {n}."
                )
        return val

    return pydantic.field_validator(field, mode="before")(fct_)


############
# internal #
############


def _hash_config(config: dict[str, Any], prev_hash: str = "") -> str:
    prev_hash_ = prev_hash.split("_")
    config = _prepare_config_for_hashing(config)
    hash_ = hashlib.sha256(str(config).encode()).hexdigest()[:8]
    if len(prev_hash_) == 2:
        return f"{hash_}_{prev_hash_[1]}"
    else:
        return hash_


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
