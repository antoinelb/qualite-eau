import math
from typing import Literal

import polars as pl

from src.utils.print import done_print, load_print

############
# external #
############


def preprocess_data(
    data: pl.DataFrame,
    split_by: Literal["station", "time"] = "time",
    p_test: float = 0.1,
    seed: int = 0,
    normalise_by: str | None = None,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    load_print("Preprocessing data...")
    data = _split_data(data, split_by=split_by, p_test=p_test, seed=seed)
    data = _convert_date(data)
    data = _normalise_data(data, by=normalise_by)
    done_print("Preprocessed data.")

    return (
        data.filter(pl.col("dataset") == "train").drop("dataset"),
        data.filter(pl.col("dataset") == "test").drop("dataset"),
    )


############
# internal #
############


def _split_data(
    data: pl.DataFrame,
    *,
    split_by: Literal["station", "time"],
    p_test: float,
    seed: int,
) -> pl.DataFrame:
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
                ["train"] * (stations.shape[0] - n_test) + ["test"] * n_test,
            )
        )
        return data.join(stations, on="no_station")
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
        return data.join(years, on="year").drop("year")
    else:
        raise ValueError()


def _convert_date(data: pl.DataFrame) -> pl.DataFrame:
    return (
        data.with_columns(
            (
                (
                    pl.col("date") - pl.col("date").dt.replace(month=1, day=1)
                ).dt.total_days()
                / pl.when(pl.col("date").dt.is_leap_year())
                .then(366)
                .otherwise(365)
                * 2
                * math.pi
            ).alias("jour")
        )
        .with_columns(
            pl.col("jour").cos().alias("jour_cos"),
            pl.col("jour").sin().alias("jour_sin"),
        )
        .drop("jour")
    )


def _normalise_data(data: pl.DataFrame, *, by: str | None) -> pl.DataFrame:
    exclude_cols = ["no_station", "date", "dataset", "jour_cos", "jour_sin"]
    global_agg = data.filter(pl.col("dataset") == "train").select(
        pl.exclude(exclude_cols)
        .mean()
        .name.map(lambda col: f"{col}_global_mean"),
        pl.exclude(exclude_cols)
        .std(ddof=0)
        .name.map(lambda col: f"{col}_global_std"),
    )
    if by is None:
        return (
            data.with_columns(pl.lit(1).alias("index"))
            .join(
                global_agg.with_columns(pl.lit(1).alias("index")), on="index"
            )
            .with_columns(
                [
                    (pl.col(col) - pl.col(f"{col}_global_mean"))
                    / pl.col(f"{col}_global_std")
                    for col in data.drop(exclude_cols).columns
                ]
            )
            .drop("index", *global_agg.columns)
        )
    else:
        agg = data.filter(pl.col("dataset") == "train").select(
            pl.exclude(exclude_cols)
            .mean()
            .over("no_station")
            .name.map(lambda col: f"{col}_mean"),
            pl.exclude(exclude_cols)
            .std(ddof=0)
            .over("no_station")
            .name.map(lambda col: f"{col}_std"),
        )
        return (
            data.join(agg, on="no_station", how="left")
            .with_columns(pl.lit(1).alias("index"))
            .join(
                global_agg.with_columns(pl.lit(1).alias("index"), on="index")
            )
            .with_columns(
                [
                    (
                        pl.col(col)
                        - pl.when(pl.col(f"{col}_mean").is_null())
                        .then(pl.col(f"{col}_global_mean"))
                        .otherwise(pl.col(f"{col}_mean"))
                    )
                    / pl.when(pl.col(f"{col}_std").is_null())
                    .then(pl.col(f"{col}_global_std"))
                    .otherwise(pl.col(f"{col}_std"))
                    for col in data.drop(exclude_cols).columns
                ]
            )
            .drop("index", *global_agg.columns, *agg.columns)
        )
