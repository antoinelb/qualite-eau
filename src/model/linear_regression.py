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

"""
Linear Regression model implementation for water quality prediction.

This module provides a linear regression model implementation that can be used
to predict water quality parameters based on various input features.
"""

#########
# types #
#########


class Config(BaseConfig):
    """
    Configuration for the Linear Regression model.
    
    This class extends the base model configuration with linear regression specific settings.
    """
    _set_type = utils.validators.set_field("type", Path(__file__).stem)


class Model(BaseModel):
    """
    Linear Regression model implementation.
    
    This class implements the Model interface using scikit-learn's LinearRegression
    for water quality parameter prediction.
    """
    def __init__(self, config: Config) -> None:
        """
        Initialize the Linear Regression model with configuration.
        
        Parameters
        ----------
        config : Config
            Configuration for the linear regression model
        """
        self._config = config
        self._models: dict[str, LinearRegression] = {}
        self._feature_names: list[str] = []
        self._label_names: list[str] = []

    def train(self, inputs: pl.DataFrame, labels: pl.DataFrame) -> Self:
        """
        Train the linear regression model on the given inputs and labels.
        
        Creates a separate linear regression model for each label column,
        using all other columns as features.
        
        Parameters
        ----------
        inputs : pl.DataFrame
            Input features for training
        labels : pl.DataFrame
            Target labels for training
            
        Returns
        -------
        Self
            The trained model
        """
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
        """
        Make predictions using the trained model.
        
        Parameters
        ----------
        inputs : pl.DataFrame | np.ndarray
            Input features for prediction
        as_dataframe : bool, default=False
            Whether to return predictions as a DataFrame
        label : str | None, default=None
            If provided, predict only the specified label
            
        Returns
        -------
        np.ndarray | pl.DataFrame
            Predictions, as array or DataFrame depending on as_dataframe
        """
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
        """
        Save the trained model to disk.
        
        Parameters
        ----------
        data_dir : Path
            Directory to save the model in
        prev_hash : str
            Hash from previous pipeline steps to include in the path
        """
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
        """
        Read the model from disk.
        
        Parameters
        ----------
        data_dir : Path
            Directory to read the model from
        prev_hash : str
            Hash from previous pipeline steps to include in the path
            
        Returns
        -------
        Self
            The loaded model
        """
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
        """
        Get feature importance based on model coefficients.
        
        Returns
        -------
        pl.DataFrame
            DataFrame containing feature names, importance values, and corresponding labels
        """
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
    """
    Add comments to the configuration for better readability when saved to YAML.
    
    Parameters
    ----------
    config : Config
        Configuration object to add comments to
        
    Returns
    -------
    ruamel.yaml.CommentedMap
        Configuration with added comments
    """
    config_ = ruamel.yaml.CommentedMap(config.model_dump())
    return config_
