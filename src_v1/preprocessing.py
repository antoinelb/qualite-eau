import math
from pathlib import Path

import polars as pl

from src.utils.config import hash_config

#########
# types #
#########


class Preprocess:
    def __init__(
        self,
        data: pl.DataFrame,
        *,
        data_dir: Path | str,
        prev_hash: str,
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
        ],
        normalise_by: str | None = None,
        use_current_features: bool = False,
    ) -> None:
        if not isinstance(data_dir, Path):
            data_dir = Path(data_dir)
        self._hash = hash_config(
            {
                "normalise_by": normalise_by,
                "use_current_features": use_current_features,
            },
            prev_hash=prev_hash,
        )
        self._data_dir = data_dir / "preprocess" / self._hash
        self._data_dir.mkdir(exist_ok=True, parents=True)
        self._labels = labels
        self._normalise_params = _get_normalise_params(data, by=normalise_by)
        self._use_current_features = use_current_features

    def __call__(
        self, data: pl.DataFrame, *, hash_: str = "", skip_cache: bool = False
    ) -> tuple[pl.DataFrame, pl.DataFrame]:
        if hash_:
            path = self._data_dir / f"{hash_}.ipc"
        else:
            path = None
        if path and path.exists() and not skip_cache:
            data = pl.read_ipc(path)
        else:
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
# internal #
############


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
    data: pl.DataFrame, *, by: str | None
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
        agg = data.select(
            pl.exclude(exclude_cols)
            .mean()
            .over(by)
            .name.map(lambda col: f"{col}_mean"),
            pl.exclude(exclude_cols)
            .std(ddof=0)
            .over(by)
            .name.map(lambda col: f"{col}_std"),
        )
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
    if by:
        return (
            data.join(params, on=by, how="left")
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
            .select(*by, *features)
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
            .select(features)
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
        return data.join(params, on=by, how="left").with_columns(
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
    else:
        return data.join(params, how="cross").with_columns(
            [
                pl.col(col) * pl.col(f"{col}_global_std")
                + pl.col(f"{col}_global_mean")
                for col in features
            ]
        )
