from typing import Literal, Self

import numpy as np
import polars as pl

from . import base


class Model(base.Model):
    def __init__(
        self, by: list[Literal["station", "month"]] = ["station"]
    ) -> None:
        self._means = pl.DataFrame()
        self._by = by
        self._global_means = pl.DataFrame()
        self._features: list[str] = []

    def train(self, inputs: pl.DataFrame, labels: pl.DataFrame) -> Self:
        self._features = inputs.columns
        self._global_means = labels.mean().rename(
            {col: f"{col}_global" for col in labels.columns}
        )
        if self._by != []:
            data = pl.concat(
                [
                    inputs.select(
                        pl.col("no_station").alias("station"),
                        pl.col("date").dt.month().alias("month"),
                    ),
                    labels,
                ],
                how="horizontal",
            )
            self._means = data.group_by(self._by).agg(
                pl.exclude("station", "month").mean()
            )
        return self

    def predict(self, inputs: pl.DataFrame | np.ndarray) -> np.ndarray:
        if self._by == []:
            return np.repeat(
                self._global_means.to_numpy(), inputs.shape[0], axis=0
            )
        else:
            if isinstance(inputs, np.ndarray):
                inputs = pl.DataFrame(inputs, schema=self._features)
            inputs = inputs.select(
                pl.col("no_station").alias("station"),
                pl.col("date").dt.month().alias("month"),
            )
            return (
                inputs.join(self._means, on=self._by)
                .join(self._global_means, how="cross")
                .with_columns(
                    [
                        pl.when(pl.col(col).is_null())
                        .then(pl.col(f"{col}_global"))
                        .otherwise(pl.col(col))
                        .alias(col)
                        for col in self._means.drop(self._by).columns
                    ]
                )
                .drop("station", "month", *self._global_means.columns)
                .to_numpy()
            )
