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
        inputs = data.drop(*self._exclude, "ss (mg/l)").to_numpy()
        labels = data["ss (mg/l)"].to_numpy()
        self._model.fit(inputs, labels)
        features = data.drop(*self._exclude, "ss (mg/l)").columns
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

    def predict(self, data: pl.DataFrame) -> np.ndarray:
        return self._model.predict(
            data.drop(*self._exclude, "ss (mg/l)").to_numpy()
        )

    @property
    def coefficients(self) -> pl.DataFrame:
        return self._coefficients
