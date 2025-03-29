import importlib
from pathlib import Path
from types import ModuleType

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
    try:
        return importlib.import_module(
            f"src.model.{type_}",
        )
    except ModuleNotFoundError as exc:
        raise NotImplementedError(f"There is no model type {type_}.") from exc
