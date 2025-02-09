from typing import Self

import numpy as np
import polars as pl


class Model:
    def __init__(self) -> None:
        self._exclude = ["no_station", "date"]

    def select_features(self, inputs: pl.DataFrame) -> pl.DataFrame:
        return inputs.drop(self._exclude, strict=False)

    def fit(self, inputs: pl.DataFrame, labels: pl.DataFrame) -> Self:
        raise NotImplementedError()

    def predict(self, inputs: pl.DataFrame) -> np.ndarray:
        raise NotImplementedError()
