from typing import Self

import numpy as np
import polars as pl

from . import base


class Model(base.Model):
    def __init__(self) -> None:
        self._train_data = pl.DataFrame(
            schema={"no_station": pl.String, "date": pl.Date}
        )
        self._global_mean = 0.0

    def train(self, data: pl.DataFrame) -> Self:
        self._train_data = data.select("no_station", "date", "ss (mg/l)")
        self._global_mean = data["ss (mg/l)"].mean()
        return self

    def predict(self, data: pl.DataFrame) -> np.ndarray:
        return (
            pl.concat(
                [
                    data.select(
                        "no_station", "date", "ss (mg/l)"
                    ).with_columns(pl.lit(True).alias("predict")),
                    self._train_data.with_columns(
                        pl.lit(False).alias("predict")
                    ),
                ]
            )
            .with_row_index()
            .sort("no_station", "date")
            .with_columns(pl.col("ss (mg/l)").shift().over("no_station"))
            .filter(pl.col("predict"))
            .sort("index")["ss (mg/l)"]
            .fill_null(self._global_mean)
            .to_numpy()
        )
