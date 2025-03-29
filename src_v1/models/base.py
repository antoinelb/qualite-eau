from pathlib import Path
from typing import Self

import numpy as np
import polars as pl

from src.preprocessing import Preprocess


class Model:
    def __init__(
        self, type: str, *, data_dir: str | Path, prev_hash: str
    ) -> None:
        self._exclude = ["station", "date"]
        if not isinstance(data_dir, Path):
            data_dir = Path(data_dir)
        self._data_dir = data_dir / "models" / "linear_regression" / prev_hash
        self._data_dir.mkdir(exist_ok=True, parents=True)

    def select_features(self, inputs: pl.DataFrame) -> pl.DataFrame:
        return inputs.drop(self._exclude, strict=False)

    def fit(self, inputs: pl.DataFrame, labels: pl.DataFrame) -> Self:
        raise NotImplementedError()

    def predict(self, inputs: pl.DataFrame) -> np.ndarray:
        raise NotImplementedError()

    def evaluate(
        self,
        preprocess: Preprocess,
        train_data: pl.DataFrame,
        test_data: pl.DataFrame,
    ) -> pl.DataFrame:
        train_inputs, train_labels = preprocess(train_data, hash_="train")
        test_inputs, test_labels = preprocess(test_data, hash_="test")

        train_labels = preprocess.reverse(train_labels)
        test_labels = preprocess.reverse(test_labels)

        train_predictions = preprocess.reverse(
            pl.DataFrame(
                self.predict(train_inputs), schema=train_labels.columns
            )
        ).rename({col: f"{col}_pred" for col in train_labels.columns})
        test_predictions = preprocess.reverse(
            pl.DataFrame(self.predict(test_inputs), schema=test_labels.columns)
        ).rename({col: f"{col}_pred" for col in test_labels.columns})

        evaluation = pl.concat(
            [
                pl.concat(
                    [
                        train_data.select("station_id", "date"),
                        train_labels,
                        train_predictions,
                    ],
                    how="horizontal",
                ).with_columns(pl.lit("train").alias("dataset")),
                pl.concat(
                    [
                        test_data.select("station_id", "date"),
                        test_labels,
                        test_predictions,
                    ],
                    how="horizontal",
                ).with_columns(pl.lit("test").alias("dataset")),
            ]
        ).with_columns(
            [
                (pl.col(col) - pl.col(f"{col}_pred")).alias(f"{col}_diff")
                for col in train_labels.columns
            ]
        )

        if self._data_dir:
            evaluation.write_ipc(self._data_dir / "evaluation.ipc")

        return evaluation.group_by("dataset").agg(
            (pl.col("^.+_diff$") ** 2).mean().sqrt()
        )

    def read_evaluation(self) -> pl.DataFrame | None:
        path = self._data_dir / "evaluation.ipc"
        if path.exists():
            return pl.read_ipc(path)
        else:
            return None

    @property
    def trained(self) -> bool:
        raise NotImplementedError()

    @property
    def evaluated(self) -> bool:
        return (
            self._data_dir is not None
            and (self._data_dir / "evaluation.ipc").exists()
        )
