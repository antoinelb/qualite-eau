from typing import Literal, Self

import numpy as np
import polars as pl

from . import base


class Model(base.Model):
    def __init__(
        self, by: list[Literal["station", "month"]] = ["station"]
    ) -> None:
        schema = {"ss (mg/l)": pl.Float64}
        if "station" in by:
            schema = {**schema, "no_station": pl.String}
        if "month" in by:
            schema = {**schema, "month": pl.Int64}
        self._means = pl.DataFrame(schema=schema)
        self._features = []
        self._global_mean = 0.0

    def train(self, data: pl.DataFrame) -> Self:
        self._global_mean = data["ss (mg/l)"].mean()
        if self._means.columns != ["ss (mg/l)"]:
            if "month" in self._means.columns:
                data = data.with_columns(
                    pl.col("date").dt.month().alias("month")
                )
            self._means = data.group_by(
                self._means.drop("ss (mg/l)").columns
            ).agg(pl.col("ss (mg/l)").mean())
        self._features = data.drop("ss (mg/l)").columns
        return self

    def predict(self, data: pl.DataFrame | np.ndarray) -> np.ndarray:
        if self._means.columns == ["ss (mg/l)"]:
            return np.array([self._global_mean] * data.shape[0])
        else:
            if isinstance(data, np.ndarray):
                data = pl.DataFrame(data, schema=self._features)
            if "month" in self._means.columns:
                data = data.with_columns(
                    pl.col("date").dt.month().alias("month")
                )
            return (
                data.with_row_index()
                .select("index", *self._means.drop("ss (mg/l)").columns)
                .join(
                    self._means,
                    on=self._means.drop("ss (mg/l)").columns,
                    how="left",
                )
                .select("index", "ss (mg/l)")
                .fill_null(self._global_mean)
                .sort("index")["ss (mg/l)"]
                .to_numpy()
            )
