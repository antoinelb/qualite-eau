from datetime import datetime
from pathlib import Path

import polars as pl

from src.data import Data

############
# external #
############


def preprocess_data(
    data: Data,
    *,
    data_dir: str | Path,
    needed_features: list[str] = ["ss (mg/l)"],
    date_range: tuple[str, str] = ("2014-01-01", "2024-12-31"),
    max_missing: float = 0.2,
) -> pl.DataFrame:
    data = _select_stations(data, needed_features, date_range)
    data = {
        "quality": _select_columns(data["quality"], max_missing),
        "flow": _select_columns(data["flow"], max_missing),
        "weather": _select_columns(data["weather"], max_missing),
    }

    return data


############
# internal #
############


def _select_stations(
    data: Data,
    needed_features: list[str],
    date_range: tuple[str, str],
) -> Data:
    data = {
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
            pl.col("local_date").is_between(
                datetime.strptime(date_range[0], "%Y-%m-%d"),
                datetime.strptime(date_range[1], "%Y-%m-%d"),
            )
        ),
    }

    stations = (
        data["quality"]
        .filter(pl.all_horizontal(pl.col(needed_features).is_not_null()))
        .group_by("no_station")
        .agg([pl.col(col).is_not_null().all() for col in needed_features])
        .filter(pl.all_horizontal(pl.exclude("no_station")))
        .select("no_station")
    )

    data = {
        "quality": stations.join(data["quality"], on="no_station"),
        "flow": stations.join(data["flow"], on="no_station"),
        "weather": stations.join(data["weather"], on="no_station"),
    }

    return data


def _select_columns(data: pl.DataFrame, max_missing: float) -> pl.DataFrame:
    missing = (
        data.select(pl.all().is_null().sum() / pl.len())
        .transpose(include_header=True, column_names=["p_null"])
        .filter(pl.col("p_null") <= max_missing)
    )
    return data.select([col for col in missing["column"]])
