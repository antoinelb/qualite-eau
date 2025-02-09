from typing import Self

import numpy as np
import polars as pl
from sklearn.linear_model import LinearRegression

from . import base


class Model(base.Model):
    def __init__(self) -> None:
        super().__init__()
        self._model = LinearRegression()
        self._coefficients = pl.DataFrame()

    def train(self, inputs: pl.DataFrame, labels: pl.DataFrame) -> Self:
        inputs_ = self.select_features(inputs).to_numpy()
        labels_ = labels.to_numpy()
        self._model.fit(inputs_, labels_)
        self._coefficients = pl.concat(
            [
                pl.DataFrame(
                    {"feature": self.select_features(inputs).columns}
                ),
                pl.DataFrame(self._model.coef_.T, schema=labels.columns),
            ],
            how="horizontal",
        )
        return self

    def predict(self, inputs: pl.DataFrame | np.ndarray) -> np.ndarray:
        if isinstance(inputs, pl.DataFrame):
            inputs = inputs.select(
                self._coefficients["feature"].to_list()
            ).to_numpy()
        return self._model.predict(inputs)

    @property
    def coefficients(self) -> pl.DataFrame:
        return self._coefficients
