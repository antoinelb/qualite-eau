from pathlib import Path
from typing import Self

import numpy as np
import polars as pl
import skops.io
from sklearn.linear_model import LinearRegression

from . import base


class Model(base.Model):
    def __init__(
        self,
        *,
        data_dir: str | Path,
        prev_hash: str,
        skip_cache: bool = False,
    ) -> None:
        super().__init__(
            "linear_regression", data_dir=data_dir, prev_hash=prev_hash
        )
        self._model = LinearRegression()
        self._coefficients = pl.DataFrame()

        if self._data_dir and self._data_dir.exists():
            self._read()

    def _save(self) -> None:
        if self._data_dir:
            skops.io.dump(self._model, self._data_dir / "model.skops")
            self._coefficients.write_ipc(self._data_dir / "coefficients.ipc")

    def _read(self) -> None:
        if self._data_dir:
            model_path = self._data_dir / "model.skops"
            coefficients_path = self._data_dir / "coefficients.ipc"
            if model_path.exists() and coefficients_path.exists():
                self._model = skops.io.load(model_path)
                self._coefficients = pl.read_ipc(coefficients_path)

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
        if self._data_dir:
            self._save()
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

    @property
    def trained(self) -> bool:
        return not self._coefficients.is_empty()
