from typing import Self

import numpy as np
import polars as pl
from sklearn.linear_model import LinearRegression

from . import base


class Model(base.Model):
    def __init__(self) -> None:
        super().__init__()
        self._model = LinearRegression()
        self._coefficients = pl.DataFrame(
            schema={"feature": pl.String, "coefficient": pl.Float64}
        )

    def train(self, data: pl.DataFrame) -> Self:
        inputs = self.select_features(data).drop("ss (mg/l)").to_numpy()
        labels = data["ss (mg/l)"].to_numpy()
        self._model.fit(inputs, labels)
        features = self.select_features(data).drop("ss (mg/l)").columns
        self._coefficients = (
            pl.DataFrame(
                {
                    "feature": features,
                    "importance": self._model.coef_,
                }
            )
            .with_columns(
                pl.col("importance") / pl.col("importance").abs().sum()
            )
            .sort(pl.col("importance").abs(), descending=True)
        )
        return self

    def predict(self, data: pl.DataFrame | np.ndarray) -> np.ndarray:
        if isinstance(data, pl.DataFrame):
            data = data.select(
                [
                    col
                    for col in data.columns
                    if col in self._coefficients["feature"].to_list()
                ]
            ).to_numpy()
        return self._model.predict(data)

    @property
    def coefficients(self) -> pl.DataFrame:
        return self._coefficients
