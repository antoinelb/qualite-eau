from pathlib import Path
from typing import Literal, Self

import numpy as np
import polars as pl
import ruamel.yaml

from src import utils

from .model import Config as BaseConfig
from .model import Model as BaseModel

#########
# types #
#########


class Config(BaseConfig):
    by: list[Literal["station", "month"]] = ["station"]

    _set_type = utils.validators.set_field("type", Path(__file__).stem)


class Model(BaseModel):
    def __init__(self, config: Config) -> None:
        self._config = config
        self._means = pl.DataFrame()
        self._global_means = pl.DataFrame()
        self._feature_names: list[str] = []
        self._label_names: list[str] = []

    def train(self, inputs: pl.DataFrame, labels: pl.DataFrame) -> Self:
        self._feature_names = inputs.columns
        self._label_names = labels.columns
        self._global_means = labels.mean().rename(
            {col: f"{col}_global" for col in labels.columns}
        )
        if self._config.by:
            data = pl.concat(
                [
                    inputs.select(
                        pl.col("station_id").alias("station"),
                        pl.col("date").dt.month().alias("month"),
                    ),
                    labels,
                ],
                how="horizontal",
            )
            self._means = data.group_by(self._config.by).agg(
                pl.exclude("station", "month").mean()
            )
        return self

    def predict(
        self, inputs: pl.DataFrame | np.ndarray, *, as_dataframe: bool = False
    ) -> np.ndarray | pl.DataFrame:
        if self._config.by:
            if isinstance(inputs, np.ndarray):
                inputs = pl.DataFrame(inputs, schema=self._feature_names)
            predictions = (
                inputs.select(
                    pl.col("station_id").alias("station"),
                    pl.col("date").dt.month().alias("month"),
                )
                .join(self._means, on=list(self._config.by))
                .join(self._global_means, how="cross")
                .with_columns(
                    [
                        pl.when(pl.col(col).is_null())
                        .then(pl.col(f"{col}_global"))
                        .otherwise(pl.col(col))
                        .alias(col)
                        for col in self._means.drop(self._config.by).columns
                    ]
                )
                .drop("station", "month", *self._global_means.columns)
                .to_numpy()
            )
        else:
            predictions = np.repeat(
                self._global_means.to_numpy(), inputs.shape[0], axis=0
            )
        if as_dataframe:
            return pl.DataFrame(predictions, schema=self._label_names)
        else:
            return predictions

    def save(self, data_dir: Path, prev_hash: str) -> None:
        data_dir = data_dir / "mean" / f"{prev_hash}_{self._config.hash}"
        data_dir.mkdir(parents=True, exist_ok=True)
        with open(data_dir / "feature_names.txt", "w") as f:
            f.write("\n".join(self._feature_names))
        with open(data_dir / "label_names.txt", "w") as f:
            f.write("\n".join(self._label_names))
        self._global_means.write_ipc(data_dir / "global_means.ipc")
        self._means.write_ipc(data_dir / "means.ipc")

    def read(self, data_dir: Path, prev_hash: str) -> Self:
        data_dir = data_dir / "mean" / f"{prev_hash}_{self._config.hash}"
        with open(data_dir / "feature_names.txt") as f:
            self._feature_names = [name.strip() for name in f]
        with open(data_dir / "label_names.txt") as f:
            self._label_names = [name.strip() for name in f]
        self._global_means = pl.read_ipc(data_dir / "global_means.ipc")
        self._means = pl.read_ipc(data_dir / "means.ipc")
        return self


############
# external #
############


def add_comments(config: Config) -> ruamel.yaml.CommentedMap:
    config_ = ruamel.yaml.CommentedMap(config.model_dump())
    config_.yaml_add_eol_comment(
        "on which features to group by the means", "by"
    )
    return config_
