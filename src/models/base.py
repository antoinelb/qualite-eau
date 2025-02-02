from typing import Self

import numpy as np
import polars as pl


class Model:
    def __init__(self) -> None:
        self._exclude = ["no_station", "date"]

    def select_features(self, data: pl.DataFrame) -> pl.DataFrame:
        return data.drop("no_station", "date", strict=False)

    def fit(self, data: pl.DataFrame) -> Self:
        raise NotImplementedError()

    def predict(self, data: pl.DataFrame) -> np.ndarray:
        raise NotImplementedError()
