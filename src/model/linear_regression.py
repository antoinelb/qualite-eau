from pathlib import Path
from typing import Self

import joblib
import numpy as np
import polars as pl
import ruamel.yaml
from sklearn.linear_model import LinearRegression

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
        self._models: dict[str, LinearRegression] = {}
        self._feature_names: list[str] = []
        self._label_names: list[str] = []

    def train(self, inputs: pl.DataFrame, labels: pl.DataFrame) -> Self:
        inputs = inputs.drop("station_id", "date", strict=False)
        self._feature_names = inputs.columns
        self._label_names = labels.columns
        for label in labels.columns:
            model = LinearRegression()
            model.fit(
                inputs.drop(label, strict=False).to_numpy(),
                labels[label].to_numpy(),
            )
            self._models[label] = model
        return self

    def predict(
        self,
        inputs: pl.DataFrame | np.ndarray,
        *,
        as_dataframe: bool = False,
        label: str | None = None,
    ) -> np.ndarray | pl.DataFrame:
        if isinstance(inputs, np.ndarray):
            inputs = pl.DataFrame(inputs, schema=self._feature_names)
        inputs = inputs.drop("station_id", "date", strict=False)
        if label is None:
            predictions = np.column_stack(
                [
                    model.predict(inputs.drop(label_, strict=False).to_numpy())
                    for label_, model in self._models.items()
                ]
            )
            label_names = self._label_names
        else:
            predictions = self._models[label].predict(
                inputs.drop(label, strict=False).to_numpy()
            )
            label_names = [label]

        if as_dataframe:
            return pl.DataFrame(predictions, schema=label_names)
        else:
            return predictions

    def save(self, data_dir: Path, prev_hash: str) -> None:
        data_dir = (
            data_dir / "linear_regression" / f"{prev_hash}_{self._config.hash}"
        )
        data_dir.mkdir(parents=True, exist_ok=True)
        with open(data_dir / "feature_names.txt", "w") as f:
            f.write("\n".join(self._feature_names))
        with open(data_dir / "label_names.txt", "w") as f:
            f.write("\n".join(self._label_names))
        for label, model in self._models.items():
            label = label.replace("/", "_")
            joblib.dump(model, data_dir / f"model_{label}.joblib")

    def read(self, data_dir: Path, prev_hash: str) -> Self:
        data_dir = (
            data_dir / "linear_regression" / f"{prev_hash}_{self._config.hash}"
        )
        with open(data_dir / "feature_names.txt") as f:
            self._feature_names = [name.strip() for name in f]
        with open(data_dir / "label_names.txt") as f:
            self._label_names = [name.strip() for name in f]
        for label in self._label_names:
            label = label.replace("/", "_")
            self._models[label.replace("_", "/")] = joblib.load(
                data_dir / f"model_{label}.joblib"
            )
        return self

    def get_feature_importance(self) -> pl.DataFrame:
        return pl.concat(
            [
                pl.DataFrame(
                    {
                        "feature": self._feature_names,
                        "importance": model.coef_,
                        "label": [label] * len(self._feature_names),
                    }
                )
                for label, model in self._models.items()
            ]
        )


############
# external #
############


def add_comments(config: Config) -> ruamel.yaml.CommentedMap:
    config_ = ruamel.yaml.CommentedMap(config.model_dump())
    return config_
