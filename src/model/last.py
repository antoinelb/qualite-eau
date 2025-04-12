import json
from pathlib import Path
from typing import Self, cast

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
    _set_type = utils.validators.set_field("type", Path(__file__).stem)


class Model(BaseModel):
    def __init__(self, config: Config) -> None:
        self._config = config
        self._indices: list[int] = []
        self._global_means: list[float] = []
        self._label_names: list[str] = []

    def train(self, inputs: pl.DataFrame, labels: pl.DataFrame) -> Self:
        self._label_names = labels.columns
        self._global_means = cast(
            list[float], labels.mean().to_numpy().reshape(-1).tolist()
        )
        self._indices = [
            inputs.columns.index(f"{col}_prec") for col in labels.columns
        ]
        return self

    def predict(
        self, inputs: pl.DataFrame | np.ndarray, *, as_dataframe: bool = False
    ) -> np.ndarray | pl.DataFrame:
        if isinstance(inputs, pl.DataFrame):
            inputs = inputs.to_numpy()
        predictions_: list[np.ndarray] = []
        for idx, mean in zip(self._indices, self._global_means, strict=True):
            predictions_.append(inputs[:, idx].astype(np.float64))
            predictions_[-1][np.isnan(predictions_[-1])] = mean
        predictions = np.stack(predictions_, axis=1)

        if as_dataframe:
            return pl.DataFrame(predictions, schema=self._label_names)
        else:
            return predictions

    def save(self, data_dir: Path, prev_hash: str) -> None:
        data_dir = data_dir / "last" / f"{prev_hash}_{self._config.hash}"
        data_dir.mkdir(parents=True, exist_ok=True)
        with open(data_dir / "params.json", "w") as f:
            json.dump(
                {
                    "label_names": self._label_names,
                    "indices": self._indices,
                    "global_means": self._global_means,
                },
                f,
            )

    def read(self, data_dir: Path, prev_hash: str) -> Self:
        data_dir = data_dir / "last" / f"{prev_hash}_{self._config.hash}"
        with open(data_dir / "params.json") as f:
            params = json.load(f)
        self._label_names = params["label_names"]
        self._indices = params["indices"]
        self._global_means = params["global_means"]
        return self


############
# external #
############


def add_comments(config: Config) -> ruamel.yaml.CommentedMap:
    config_ = ruamel.yaml.CommentedMap(config.model_dump())
    return config_
