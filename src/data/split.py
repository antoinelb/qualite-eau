import math
from pathlib import Path
from typing import Literal, assert_never

import polars as pl
import pydantic
import ruamel.yaml

from src import utils
from src.utils.print import done_print, load_print

#########
# types #
#########


class Config(pydantic.BaseModel):
    split_by: Literal["station", "time"] = "time"
    p_test: float = 0.1
    seed: int = 0
    hash: str = ""

    _set_seed = utils.validators.set_seed_if_missing("seed")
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
        "if the data should be split by station or by year",
        "split_by",
    )
    config_.yaml_add_eol_comment(
        "proportion of the data to put in the test set",
        "p_test",
    )
    config_.yaml_add_eol_comment(
        "random seed to use (set to 0 to have new seed)", "seed"
    )
    return config_


def split_data(
    config: Config,
    data: pl.DataFrame,
    *,
    data_dir: Path,
    prev_hash: str,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    load_print("Splitting data...", echo=echo, indent=echo_indent)

    path = data_dir / f"split_data_{prev_hash}{config.hash}.ipc"

    if path.exists():
        data = pl.read_ipc(path)

    else:
        if config.split_by == "station":
            stations = (
                data.select("no_station")
                .unique()
                .sample(fraction=1, shuffle=True, seed=config.seed)
            )
            n_test = math.floor(stations.shape[0] * config.p_test)
            stations = stations.with_columns(
                pl.Series(
                    "dataset",
                    ["train"] * (stations.shape[0] - n_test)
                    + ["test"] * n_test,
                )
            )
            data = data.join(stations, on="no_station")
        elif config.split_by == "time":
            data = data.with_columns(pl.col("date").dt.year().alias("year"))
            years = data.select("year").unique().sort("year")
            n_test = math.floor(years.shape[0] * config.p_test)
            years = years.with_columns(
                pl.Series(
                    "dataset",
                    ["train"] * (years.shape[0] - n_test) + ["test"] * n_test,
                )
            )
            data = data.join(years, on="year").drop("year")
        else:
            assert_never(config.split_by)

        data.write_ipc(path)

    done_print("Split data.", echo=echo, indent=echo_indent)

    return data
