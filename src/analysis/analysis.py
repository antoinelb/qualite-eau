from pathlib import Path
from typing import get_args

import polars as pl
import pydantic
import ruamel.yaml

from src import utils
from src.model import Model
from src.preprocess import Preprocess
from src.utils.print import done_print, load_print

from .evaluation import METRIC, SPLIT_BY, evaluate


class Config(pydantic.BaseModel):
    hash: str = ""
    metrics: list[METRIC] = ["rmse"]
    split_by: list[SPLIT_BY] = []

    _hash_config = utils.validators.hash_config()


############
# external #
############


def add_comments(config: Config) -> ruamel.yaml.CommentedMap:
    config_ = ruamel.yaml.CommentedMap(config.model_dump())
    config_.yaml_add_eol_comment(
        "hash of the config (automatically modified)", "hash"
    )
    config_.yaml_add_eol_comment(
        f"list of metrics to compute ({', '.join(get_args(METRIC))})",
        "metrics",
    )
    config_.yaml_add_eol_comment(
        "list of features to compute metrics by in addition to "
        + f"global metrics ({', '.join(get_args(SPLIT_BY))})",
        "split_by",
    )
    return config_


def analyse_model(
    config: Config,
    model: Model,
    preprocess: Preprocess,
    train_data: tuple[pl.DataFrame, pl.DataFrame],
    test_data: tuple[pl.DataFrame, pl.DataFrame],
    *,
    data_dir: Path,
    skip_cache: bool = False,
    echo: bool = True,
    echo_indent: int = 0,
) -> None:
    load_print(
        "Running analysis pipeline...", echo=echo, indent=echo_indent, end="\n"
    )

    evaluate(
        model,
        preprocess,
        train_data,
        test_data,
        metrics=config.metrics,
        split_by=config.split_by,
        data_dir=data_dir,
        skip_cache=skip_cache,
        echo=echo,
        echo_indent=echo_indent + 2,
    )

    done_print(
        "Ran analysis pipeline.",
        echo=echo,
        indent=echo_indent,
        overwrite_n_extra_lines=2,
    )
