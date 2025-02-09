from typing import Self

import numpy as np
import polars as pl

from . import base


class Model(base.Model):
    def __init__(self) -> None:
        self._indices: list[int] = []
        self._global_means: list[float] = []

    def train(self, inputs: pl.DataFrame, labels: pl.DataFrame) -> Self:
        self._global_means = labels.mean().to_numpy().reshape(-1).tolist()
        self._indices = [
            inputs.columns.index(f"{col}_prec") for col in labels.columns
        ]
        return self

    def predict(self, inputs: pl.DataFrame | np.ndarray) -> np.ndarray:
        if isinstance(inputs, pl.DataFrame):
            inputs = inputs.to_numpy()
        predictions: list[np.ndarray] = []
        for idx, mean in zip(self._indices, self._global_means, strict=True):
            predictions.append(inputs[:, idx].astype(np.float64))
            predictions[-1][np.isnan(predictions[-1])] = mean
        return np.stack(predictions, axis=1)
