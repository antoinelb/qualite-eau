from datetime import datetime
from pathlib import Path

import polars as pl
import pydantic
import ruamel.yaml

from src import utils
from src.utils.data import NumericType
from src.utils.print import done_print, load_print

#########
# types #
#########


class Config(pydantic.BaseModel):
    needed_features: list[str] = ["ss (mg/l)"]
    date_range: tuple[str, str] = ("2014-01-01", "2024-12-31")
    temporal_aggregation: list[str] = ["max_5", "mean_5", "min_5"]
    hash: str = ""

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
        "features needed to keep the row in the data",
        "needed_features",
    )
    config_.yaml_add_eol_comment(
        "tuple of start and end date in format YYYY-mm-dd",
        "date_range",
    )
    config_.yaml_add_eol_comment(
        "how to create flow and weather features by aggregating previous daily values for each monthly quality points. Format is `fct`_`number of days` and each element of the list is an added feature",
        "temporal_aggregation",
    )
    return config_


def join_data(
    config: Config,
    quality: pl.DataFrame,
    flow: pl.DataFrame,
    weather: pl.DataFrame,
    *,
    data_dir: Path,
    prev_hash: str,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    load_print("Joining data...", echo=echo, indent=echo_indent)

    path = data_dir / f"joined_data_{prev_hash}{config.hash}.ipc"

    if path.exists():
        data = pl.read_ipc(path)
    else:
        quality = _filter_dates(quality, date_range=config.date_range)
        flow = _filter_dates(flow, date_range=config.date_range)
        weather = _filter_dates(weather, date_range=config.date_range)

        quality, flow, weather = _select_needed_features(
            quality,
            flow,
            weather,
            needed_features=config.needed_features,
        )

        data = _join_quality_and_flow(
            quality,
            flow,
            temporal_aggregation=config.temporal_aggregation,
        )
        data = _join_quality_and_weather(
            data,
            weather,
            temporal_aggregation=config.temporal_aggregation,
        )

        data = data.sort("station_id", "date")

        data.write_ipc(path)

    done_print("Joined data.", echo=echo, indent=echo_indent)

    return data


############
# internal #
############


def _filter_dates(
    data: pl.DataFrame, *, date_range: tuple[str, str]
) -> pl.DataFrame:
    return data.filter(
        pl.col("date").is_between(
            datetime.strptime(date_range[0], "%Y-%m-%d"),
            datetime.strptime(date_range[1], "%Y-%m-%d"),
        )
    )


def _select_needed_features(
    quality: pl.DataFrame,
    flow: pl.DataFrame,
    weather: pl.DataFrame,
    *,
    needed_features: list[str],
) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    quality = quality.filter(
        pl.all_horizontal(pl.col(needed_features).is_not_null())
    )
    flow = flow.join(quality.select("station_id").unique(), on="station_id")
    weather = weather.join(
        quality.select("station_id").unique(), on="station_id"
    )
    return quality, flow, weather


def _join_quality_and_flow(
    quality: pl.DataFrame,
    flow: pl.DataFrame,
    *,
    temporal_aggregation: list[str],
) -> pl.DataFrame:
    quality = (
        quality.select(
            "station_id",
            "date",
            "lat",
            "long",
            pl.col(NumericType).exclude("lat", "long"),
        )
        .sort("station_id", "date")
        .with_columns(
            pl.col(NumericType)
            .exclude("lat", "long")
            .shift()
            .over("station_id")
            .name.map(lambda name: f"{name}_prec"),
        )
        .filter(~pl.col("station_id").is_null() & ~pl.col("date").is_null())
    )
    flow = (
        flow.select(
            "station_id",
            "date",
            "superficie_bassin_versant",
            pl.col("25e_perc").alias("debit_25e_perc"),
            pl.col("50e_perc").alias("debit_50e_perc"),
            pl.col("75e_perc").alias("debit_75e_perc"),
        )
        .sort("station_id", "date")
        .with_columns(
            pl.col(r"^debit_.+$")
            .shift()
            .over("station_id")
            .name.map(lambda name: f"{name}_jour_prec")
        )
        .with_columns(
            *(
                _aggregate_data(pl.col(r"^debit_.+$"), method)
                for method in temporal_aggregation
            ),
        )
        .select(
            "station_id",
            "date",
            "superficie_bassin_versant",
            pl.col(r"^.+_\d+$"),
        )
    )
    return quality.join(flow, on=["station_id", "date"])


def _join_quality_and_weather(
    quality: pl.DataFrame,
    weather: pl.DataFrame,
    *,
    temporal_aggregation: list[str],
) -> pl.DataFrame:
    quality = quality.select(
        "station_id",
        "date",
        "lat",
        "long",
        pl.col(NumericType).exclude("lat", "long"),
    )
    weather = (
        weather.select(
            "station_id",
            "date",
            pl.col(NumericType).exclude("station_id"),
        )
        .sort("station_id", "date")
        .with_columns(
            pl.exclude("station_id", "date")
            .shift()
            .over("station_id")
            .name.map(lambda name: f"{name}_jour_prec")
        )
        .with_columns(
            *(
                _aggregate_data(pl.exclude("station_id", "date"), method)
                for method in temporal_aggregation
            ),
        )
        .select(
            "station_id",
            "date",
            pl.col(r"^.+_\d+$"),
        )
    )

    return quality.join(weather, on=["station_id", "date"])


def _aggregate_data(col: pl.Expr, method: str) -> pl.Expr:
    if method.startswith("max"):
        col = col.rolling_max(int(method.split("_")[1]), min_samples=0)
    elif method.startswith("mean"):
        col = col.rolling_mean(int(method.split("_")[1]), min_samples=0)
    elif method.startswith("min"):
        col = col.rolling_min(int(method.split("_")[1]), min_samples=0)
    else:
        raise ValueError()
    return col.name.map(lambda name: f"{name}_{method}")
