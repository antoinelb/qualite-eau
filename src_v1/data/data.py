import math
from datetime import datetime
from pathlib import Path
from typing import Literal, TypedDict, assert_never, cast

import polars as pl

from src.utils.config import hash_config
from src.utils.data import NumericType
from src.utils.print import done_print, load_print

from .flow import read_flow_data
from .quality import read_quality_data
from .weather import read_weather_data

#########
# types #
#########


class Data(TypedDict):
    quality: pl.DataFrame
    flow: pl.DataFrame
    weather: pl.DataFrame


############
# external #
############


def read_data(*, data_dir: Path | str, echo: bool = True) -> tuple[Data, str]:
    if isinstance(data_dir, str):
        data_dir = Path(data_dir)
    data_dir = data_dir / "raw"

    quality_data, quality_hash = read_quality_data(
        data_dir=data_dir, echo=echo
    )
    flow_data, flow_hash = read_flow_data(
        quality_data, data_dir=data_dir, echo=echo
    )
    weather_data, weather_hash = read_weather_data(
        quality_data, data_dir=data_dir, echo=echo
    )

    hash_ = hash_config(
        {"quality": quality_hash, "flow": flow_hash, "weather": weather_hash}
    )

    data = cast(
        Data,
        {
            "quality": quality_data,
            "flow": flow_data,
            "weather": weather_data,
        },
    )

    return data, hash_


def join_data(
    data: Data,
    *,
    data_dir: Path | str,
    prev_hash: str,
    needed_features: list[str] = ["ss (mg/l)"],
    date_range: tuple[str, str] = ("2014-01-01", "2024-12-31"),
    max_null: float = 0.2,
    null_strategy: str = "previous",
    temporal_aggregation: list[str] = ["max_5", "mean_5", "min_5"],
) -> tuple[pl.DataFrame, str]:
    if isinstance(data_dir, str):
        data_dir = Path(data_dir)

    load_print("Joining data...")

    hash_ = hash_config(
        {
            "needed_features": needed_features,
            "date_range": date_range,
            "max_null": max_null,
            "null_strategy": null_strategy,
            "temporal_aggregation": temporal_aggregation,
        },
        prev_hash=prev_hash,
    )

    path = data_dir / f"data_{hash_}.ipc"

    if path.exists():
        data_ = pl.read_ipc(path)
    else:
        data = _filter_dates(data, date_range=date_range)
        data = _select_needed_features(data, needed_features=needed_features)
        data = {
            "quality": _select_columns(data["quality"], max_null=max_null),
            "flow": _select_columns(data["flow"], max_null=max_null),
            "weather": _select_columns(data["weather"], max_null=max_null),
        }
        data = {
            "quality": _fill_null(
                data["quality"], null_strategy=null_strategy
            ),
            "flow": _fill_null(data["flow"], null_strategy=null_strategy),
            "weather": _fill_null(
                data["weather"], null_strategy=null_strategy
            ),
        }

        data_ = _join_quality_and_flow(
            data["quality"],
            data["flow"],
            temporal_aggregation=temporal_aggregation,
        )
        data_ = _join_quality_and_weather(
            data_,
            data["weather"],
            temporal_aggregation=temporal_aggregation,
        )

        data_ = data_.sort("station_id", "date")

        data_.write_ipc(path)

    done_print("Joined data.")

    return data_, hash_


def split_data(
    data: pl.DataFrame,
    *,
    data_dir: Path | str,
    prev_hash: str,
    split_by: Literal["station", "time"] = "time",
    p_test: float = 0.1,
    seed: int = 0,
) -> tuple[pl.DataFrame, pl.DataFrame, str]:
    if isinstance(data_dir, str):
        data_dir = Path(data_dir)

    load_print("Splitting data...")

    hash_ = hash_config(
        {
            "split_by": split_by,
            "p_test": p_test,
            "seed": seed,
        },
        prev_hash=prev_hash,
    )

    path = data_dir / f"split_data_{hash_}.ipc"

    if path.exists():
        data = pl.read_ipc(path)

    else:
        if split_by == "station":
            stations = (
                data.select("no_station")
                .unique()
                .sample(fraction=1, shuffle=True, seed=seed)
            )
            n_test = math.floor(stations.shape[0] * p_test)
            stations = stations.with_columns(
                pl.Series(
                    "dataset",
                    ["train"] * (stations.shape[0] - n_test)
                    + ["test"] * n_test,
                )
            )
            data = data.join(stations, on="no_station")
        elif split_by == "time":
            data = data.with_columns(pl.col("date").dt.year().alias("year"))
            years = data.select("year").unique().sort("year")
            n_test = math.floor(years.shape[0] * p_test)
            years = years.with_columns(
                pl.Series(
                    "dataset",
                    ["train"] * (years.shape[0] - n_test) + ["test"] * n_test,
                )
            )
            data = data.join(years, on="year").drop("year")
        else:
            assert_never(split_by)

        data.write_ipc(path)

    done_print("Split data.")

    return (
        data.filter(pl.col("dataset") == "train").drop("dataset"),
        data.filter(pl.col("dataset") == "test").drop("dataset"),
        hash_,
    )


############
# internal #
############


def _filter_dates(data: Data, *, date_range: tuple[str, str]) -> Data:
    return {
        "quality": data["quality"].filter(
            pl.col("date").is_between(
                datetime.strptime(date_range[0], "%Y-%m-%d"),
                datetime.strptime(date_range[1], "%Y-%m-%d"),
            )
        ),
        "flow": data["flow"].filter(
            pl.col("date").is_between(
                datetime.strptime(date_range[0], "%Y-%m-%d"),
                datetime.strptime(date_range[1], "%Y-%m-%d"),
            )
        ),
        "weather": data["weather"].filter(
            pl.col("date").is_between(
                datetime.strptime(date_range[0], "%Y-%m-%d"),
                datetime.strptime(date_range[1], "%Y-%m-%d"),
            )
        ),
    }


def _select_needed_features(data: Data, *, needed_features: list[str]) -> Data:
    quality = data["quality"].filter(
        pl.all_horizontal(pl.col(needed_features).is_not_null())
    )
    flow = data["flow"].join(
        quality.select("station_id").unique(), on="station_id"
    )
    weather = data["weather"].join(
        quality.select("station_id").unique(), on="station_id"
    )
    return {"quality": quality, "flow": flow, "weather": weather}


def _select_columns(data: pl.DataFrame, max_null: float) -> pl.DataFrame:
    to_keep = (
        data.select(pl.all().is_null().mean())
        .transpose(include_header=True, column_names=["p_null"])
        .filter(pl.col("p_null") <= max_null)
    )
    return data.select([col for col in to_keep["column"]])


def _fill_null(data: pl.DataFrame, *, null_strategy: str) -> pl.DataFrame:
    if null_strategy == "previous":
        return data.fill_null(strategy="forward").drop_nulls()
    elif null_strategy.startswith("mean"):
        return data.with_columns(
            pl.when(pl.col(NumericType).is_null())
            .then(
                pl.col(NumericType)
                .rolling_mean(int(null_strategy.split("_")[1]), min_samples=0)
                .over("no_station")
            )
            .otherwise(pl.exclude("no_station", "date", "lat", "long"))
        )
    elif null_strategy.startswith("median"):
        return data.with_columns(
            pl.when(pl.col(NumericType).is_null())
            .then(
                pl.col(NumericType)
                .rolling_median(
                    int(null_strategy.split("_")[1]), min_samples=0
                )
                .over("no_station")
            )
            .otherwise(pl.col(NumericType))
        )
    else:
        raise ValueError()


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
        .drop_nulls()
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
