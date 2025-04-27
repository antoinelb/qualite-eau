from pathlib import Path
from typing import Any, Literal, Self

import numpy as np
import polars as pl
import pydantic
import ruamel.yaml

from src import utils
from src.utils.print import done_print, load_print

from .utils import MODELS, default_model, get_module

#########
# types #
#########


class Config(pydantic.BaseModel):
    type: Literal[MODELS] = default_model  # type: ignore
    seed: int = 0
    hash: str = ""

    _set_seed = utils.validators.set_seed_if_missing("seed")
    _hash_config = utils.validators.hash_config()


class Model:
    def __init__(self, config: Config) -> None:
        raise NotImplementedError()

    def train(self, inputs: pl.DataFrame, labels: pl.DataFrame) -> Self:
        raise NotImplementedError()

    def predict(
        self,
        inputs: pl.DataFrame | np.ndarray,
        *,
        as_dataframe: bool = False,
        label: str | None = None,
    ) -> np.ndarray | pl.DataFrame:
        raise NotImplementedError()

    def save(self, data_dir: Path, prev_hash: str) -> None:
        raise NotImplementedError()

    def read(self, data_dir: Path, prev_hash: str) -> Self:
        raise NotImplementedError()


############
# external #
############


def add_comments(config: Config) -> ruamel.yaml.CommentedMap:
    module = get_module(config.type)
    try:
        config_ = module.add_comments(config)  # type: ignore
    except AttributeError as exc:
        raise NotImplementedError() from exc
    config_.yaml_add_eol_comment(
        f"type of model ({', '.join(MODELS)})",
        "type",
    )
    config_.yaml_add_eol_comment(
        "random seed to use (set to 0 to have new seed)", "seed"
    )
    config_.yaml_add_eol_comment(
        "hash of the config (automatically modified)", "hash"
    )
    return config_


def parse_config(
    config: dict[str, Any] | pydantic.BaseModel | None = None,
) -> Config:
    if config is None:
        config = {}
    elif isinstance(config, pydantic.BaseModel):
        config = config.model_dump()
    module = get_module(config.get("type", default_model))
    try:
        return module.Config(**config)  # type: ignore
    except AttributeError as exc:
        raise NotImplementedError() from exc


def get_model(
    config: Config,
    train_data: tuple[pl.DataFrame, pl.DataFrame],
    *,
    data_dir: Path,
    prev_hash: str,
    echo: bool = True,
    echo_indent: int = 0,
) -> Model:
    data_dir = data_dir / "model"
    data_dir.mkdir(parents=True, exist_ok=True)

    load_print(
        "Running model pipeline...", echo=echo, indent=echo_indent, end="\n"
    )

    module = get_module(config.type)
    model = module.Model(config)  # type: ignore

    try:
        model = model.read(data_dir, prev_hash)
        done_print(
            "Ran model pipeline using cache.",
            echo=echo,
            indent=echo_indent,
            overwrite_n_extra_lines=1,
        )
    except FileNotFoundError:
        train_inputs, train_labels = train_data
        load_print("Training model...", echo=echo, indent=echo_indent + 2)
        model = model.train(train_inputs, train_labels)
        done_print("Trained model.", echo=echo, indent=echo_indent + 2)
        load_print("Saving model...", echo=echo, indent=echo_indent + 2)
        model.save(data_dir, prev_hash)
        done_print("Saved model.", echo=echo, indent=echo_indent + 2)
        done_print(
            "Ran model pipeline.",
            echo=echo,
            indent=echo_indent,
            overwrite_n_extra_lines=3,
        )

    return model
