from typing import Self

import numpy as np
import polars as pl

from . import base


class Model(base.Model):
    def __init__(self) -> None:
        self._train_data = pl.DataFrame(
            schema={"no_station": pl.String, "date": pl.Date}
        )
        self._idx = 0
        self._global_mean = 0.0

    def train(self, data: pl.DataFrame) -> Self:
        self._global_mean = data["ss (mg/l)"].mean()
        self._idx = data.drop("ss (mg/l)").columns.index("ss (mg/l)_prec")
        return self

    def predict(self, data: pl.DataFrame | np.ndarray) -> np.ndarray:
        if isinstance(data, pl.DataFrame):
            data = data.drop("ss (mg/l)", strict=False).to_numpy()
        predictions = data[:, self._idx].astype(np.float64).reshape(-1)
        predictions[np.isnan(predictions)] = self._global_mean
        return predictions
