import math
from pathlib import Path
from typing import Literal, assert_never

import polars as pl
import pydantic
import ruamel.yaml

from src import utils
from src.utils.data import NumericType

#########
# types #
#########


class Config(pydantic.BaseModel):
    labels: list = [
        "cf (ufc/100 ml)",
        "cod (mg/l)",
        "cond (µs/cm)",
        "nh3 (mg n/l)",
        "nox (mg n/l)",
        "ntot (mg n/l)",
        "p-t-per (mg/l)",
        "ph (ph)",
        "ss (mg/l)",
        "turb (utn)",
    ]
    max_null: float = 0.2
    null_strategy: str = "previous"
    normalise_by: Literal["month", "station", "station_month"] | None = None
    use_current_features: bool = False
    max_extreme_value: float | None = 3.0

    hash: str = ""

    _hash_config = utils.validators.hash_config()


class Preprocess:
    def __init__(
        self,
        config: Config,
        data: pl.DataFrame,
        *,
        data_dir: Path,
        prev_hash: str,
    ) -> None:
        self._hash = f"{prev_hash}_{config.hash}"
        self._data_dir = data_dir / "preprocess" / self._hash
        self._data_dir.mkdir(exist_ok=True, parents=True)

        self._labels = config.labels
        self._max_null = config.max_null
        self._null_strategy = config.null_strategy
        self._use_current_features = config.use_current_features
        self._max_extreme_value = config.max_extreme_value

        data = _select_columns(data, max_null=self._max_null)
        data = _fill_null(data, null_strategy=self._null_strategy)
        self._normalise_params = _get_normalise_params(
            data, by=config.normalise_by
        )

    def __call__(
        self,
        data: pl.DataFrame,
        *,
        is_test: bool,
        cache_name: str = "",
        skip_cache: bool = False,
    ) -> tuple[pl.DataFrame, pl.DataFrame]:
        if cache_name:
            path = self._data_dir / f"{cache_name}.ipc"
        else:
            path = None

        if path and path.exists() and not skip_cache:
            data = pl.read_ipc(path)
        else:
            data = _select_columns(data, max_null=self._max_null)
            data = _fill_null(data, null_strategy=self._null_strategy)
            data = _convert_date(data)
            if not self._use_current_features:
                data = data.select(
                    [
                        col
                        for col in data.columns
                        if "_prec" in col
                        or col
                        in (
                            "station_id",
                            "date",
                            "jour_cos",
                            "jour_sin",
                            *self._labels,
                        )
                    ]
                )
            data = _normalise(data, params=self._normalise_params)
            data = _replace_extreme_values(
                data,
                max_=self._max_extreme_value,
                labels=self._labels,
                is_test=is_test,
            )
            if path:
                data.write_ipc(path)
        inputs = data.drop(self._labels)
        labels = data.select(self._labels)
        return inputs, labels

    @property
    def hash(self) -> str:
        return self._hash

    def reverse(self, data: pl.DataFrame) -> pl.DataFrame:
        data = data.drop("jour_cos", "jour_sin", strict=False)
        data = _reverse_normalise(data, params=self._normalise_params).select(
            data.columns
        )
        return data


############
# external #
############


def add_comments(config: Config) -> ruamel.yaml.CommentedMap:
    config_ = ruamel.yaml.CommentedMap(config.model_dump())
    config_.yaml_add_eol_comment(
        "hash of the config (automatically modified)", "hash"
    )
    config_.yaml_add_eol_comment(
        "list of features to be considered as labels (each label will be used as a feature when predicting other labels)",
        "labels",
    )
    config_.yaml_add_eol_comment(
        "maximum proportion of nulls to keep a feature",
        "max_null",
    )
    config_.yaml_add_eol_comment(
        "strategy to input remaining null values (previous to use previous non null value, mean_`n` to use the mean of the previous n values, median_`n` to use the median of the previous n values)",
        "null_strategy",
    )
    config_.yaml_add_eol_comment(
        "feature on which to normalise (null, month, station, station_month)",
        "normalise_by",
    )
    config_.yaml_add_eol_comment(
        "if the features at the same timestep as the label should be used to predict it",
        "use_current_features",
    )
    config_.yaml_add_eol_comment(
        "maximum number of standard deviations from the median",
        "max_extreme_value",
    )
    return config_


############
# internal #
############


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


def _get_normalise_params(
    data: pl.DataFrame,
    *,
    by: Literal["month", "station", "station_month"] | None,
) -> pl.DataFrame:
    exclude_cols = ["station_id", "date", "jour_cos", "jour_sin"]
    global_agg = data.select(
        pl.exclude(exclude_cols)
        .mean()
        .name.map(lambda col: f"{col}_global_mean"),
        pl.exclude(exclude_cols)
        .std(ddof=0)
        .name.map(lambda col: f"{col}_global_std"),
    )
    if by is not None:
        data = data.with_columns(pl.col("date").dt.month().alias("month"))
        if by == "month":
            by_ = ["month"]
        elif by == "station":
            by_ = ["station_id"]
        elif by == "station_month":
            by_ = ["month", "station_id"]
        else:
            assert_never(by)
        agg = data.select(
            pl.exclude(exclude_cols)
            .mean()
            .over(by_)
            .name.map(lambda col: f"{col}_mean"),
            pl.exclude(exclude_cols)
            .std(ddof=0)
            .over(by_)
            .name.map(lambda col: f"{col}_std"),
        ).drop("month")
        return agg.join(global_agg, how="cross")
    else:
        return global_agg


def _normalise(data: pl.DataFrame, *, params: pl.DataFrame) -> pl.DataFrame:
    by = list(
        {
            col
            for col in params.columns
            if not col.endswith("_mean") and not col.endswith("_std")
        }
    )
    features = list(
        {
            col.replace("_global_mean", "")
            for col in params.columns
            if col.endswith("global_mean")
            and col.replace("_global_mean", "") in data.columns
        }
    )
    other_features = ["station_id", "date", "jour_cos", "jour_sin"]
    if by:
        return (
            data.with_columns(pl.col("date").dt.month().alias("month"))
            .join(params, on=by, how="left")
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
                    for col in features
                ]
            )
            .select(*other_features, *by, *features)
            .drop("month", strict=False)
        )
    else:
        return (
            data.join(params, how="cross")
            .with_columns(
                [
                    (pl.col(col) - pl.col(f"{col}_global_mean"))
                    / pl.col(f"{col}_global_std")
                    for col in features
                ]
            )
            .select(*other_features, *features)
        )


def _replace_extreme_values(
    data: pl.DataFrame, *, max_: float | None, labels: list[str], is_test: bool
) -> pl.DataFrame:
    if max_ is None:
        return data
    else:
        cols = data.select(pl.col(NumericType)).columns
        if is_test:
            cols = [col for col in cols if col not in labels]
        return (
            data.with_columns(
                pl.col(cols).median().name.map(lambda col: f"{col}_median"),
                pl.col(cols).std(ddof=0).name.map(lambda col: f"{col}_std"),
            )
            .with_columns(
                [
                    pl.col(col).clip(
                        pl.col(f"{col}_median") - max_ * pl.col(f"{col}_std"),
                        pl.col(f"{col}_median") + max_ * pl.col(f"{col}_std"),
                    )
                    for col in cols
                ]
            )
            .drop(
                *[f"{col}_median" for col in cols],
                *[f"{col}_std" for col in cols],
            )
        )


def _reverse_normalise(
    data: pl.DataFrame, *, params: pl.DataFrame
) -> pl.DataFrame:
    by = list(
        {
            col
            for col in params.columns
            if not col.endswith("_mean") and not col.endswith("_std")
        }
    )
    features = list(
        {
            col.replace("_global_mean", "")
            for col in params.columns
            if col.endswith("global_mean")
            and col.replace("_global_mean", "") in data.columns
        }
    )
    if by:
        return (
            data.with_columns(pl.col("date").dt.month().alias("month"))
            .join(params, on=by, how="left")
            .with_columns(
                [
                    pl.col(col)
                    * pl.when(pl.col(f"{col}_std").is_null())
                    .then(pl.col(f"{col}_global_std"))
                    .otherwise(pl.col(f"{col}_std"))
                    + pl.when(pl.col(f"{col}_mean").is_null())
                    .then(pl.col(f"{col}_global_mean"))
                    .otherwise(pl.col(f"{col}_mean"))
                    for col in features
                ]
            )
            .drop("month", strict=False)
        )
    else:
        return data.join(params, how="cross").with_columns(
            [
                pl.col(col) * pl.col(f"{col}_global_std")
                + pl.col(f"{col}_global_mean")
                for col in features
            ]
        )
