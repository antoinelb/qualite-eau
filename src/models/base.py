from typing import Self

import numpy as np
import polars as pl


class Model:
    def __init__(self) -> None:
        self._exclude = ["no_station", "date"]

    def fit(self, data: pl.DataFrame) -> Self:
        raise NotImplementedError()

    def predict(self, data: pl.DataFrame) -> np.ndarray:
        raise NotImplementedError()

    def evaluate(self, data: pl.DataFrame) -> float:
        labels = data["ss (mg/l)"].to_numpy()
        predictions = self.predict(data)
        return float(np.sqrt(np.mean((labels - predictions) ** 2)))
