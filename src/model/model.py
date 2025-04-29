from pathlib import Path
from typing import Any, Literal, Self

import numpy as np
import polars as pl
import pydantic
import ruamel.yaml

from src import utils
from src.utils.print import done_print, load_print

from .utils import MODELS, default_model, get_module

"""
Core model framework for water quality prediction.

This module defines the base Model class and configuration that all specific
model implementations inherit from, along with utility functions for model creation,
configuration management, and serialization.
"""

#########
# types #
#########


class Config(pydantic.BaseModel):
    type: Literal[MODELS] = default_model  # type: ignore
    seed: int = 0
    hash: str = ""

    _set_seed = utils.validators.set_seed_if_missing("seed")
    _hash_config = utils.validators.hash_config()


class Model:
    def __init__(self, config: Config) -> None:
        """
        Initialize the model with configuration.
        
        Parameters
        ----------
        config : Config
            Configuration for the model
            
        Raises
        ------
        NotImplementedError
            This is an abstract method that must be implemented by subclasses
        """
        raise NotImplementedError()

    def train(self, inputs: pl.DataFrame, labels: pl.DataFrame) -> Self:
        """
        Train the model on the given inputs and labels.
        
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
            
        Raises
        ------
        NotImplementedError
            This is an abstract method that must be implemented by subclasses
        """
        raise NotImplementedError()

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
            
        Raises
        ------
        NotImplementedError
            This is an abstract method that must be implemented by subclasses
        """
        raise NotImplementedError()

    def save(self, data_dir: Path, prev_hash: str) -> None:
        """
        Save the model to disk.
        
        Parameters
        ----------
        data_dir : Path
            Directory to save the model in
        prev_hash : str
            Hash from previous pipeline steps
            
        Raises
        ------
        NotImplementedError
            This is an abstract method that must be implemented by subclasses
        """
        raise NotImplementedError()

    def read(self, data_dir: Path, prev_hash: str) -> Self:
        """
        Read the model from disk.
        
        Parameters
        ----------
        data_dir : Path
            Directory to read the model from
        prev_hash : str
            Hash from previous pipeline steps
            
        Returns
        -------
        Self
            The loaded model
            
        Raises
        ------
        NotImplementedError
            This is an abstract method that must be implemented by subclasses
        """
        raise NotImplementedError()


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
        
    Raises
    ------
    NotImplementedError
        If the module doesn't implement add_comments
    """
    module = get_module(config.type)
    try:
        config_ = module.add_comments(config)  # type: ignore
    except AttributeError as exc:
        raise NotImplementedError() from exc
    config_.yaml_add_eol_comment(
        f"type of model ({', '.join(MODELS)})",
        "type",
    )
    config_.yaml_add_eol_comment(
        "random seed to use (set to 0 to have new seed)", "seed"
    )
    config_.yaml_add_eol_comment(
        "hash of the config (automatically modified)", "hash"
    )
    return config_


def parse_config(
    config: dict[str, Any] | pydantic.BaseModel | None = None,
) -> Config:
    """
    Parse and validate the model configuration.
    
    Parameters
    ----------
    config : dict[str, Any] | pydantic.BaseModel | None, default=None
        Configuration to parse. If None, default configuration is used
        
    Returns
    -------
    Config
        Validated configuration object
        
    Raises
    ------
    NotImplementedError
        If the module doesn't have a Config class
    """
    if config is None:
        config = {}
    elif isinstance(config, pydantic.BaseModel):
        config = config.model_dump()
    module = get_module(config.get("type", default_model))
    try:
        return module.Config(**config)  # type: ignore
    except AttributeError as exc:
        raise NotImplementedError() from exc


def get_model(
    config: Config,
    train_data: tuple[pl.DataFrame, pl.DataFrame],
    *,
    data_dir: Path,
    prev_hash: str,
    echo: bool = True,
    echo_indent: int = 0,
) -> Model:
    """
    Get a model instance, either by loading from cache or creating a new one.
    
    Parameters
    ----------
    config : Config
        Model configuration
    train_data : tuple[pl.DataFrame, pl.DataFrame]
        Tuple of (inputs, labels) for training if needed
    data_dir : Path
        Directory to load/save model
    prev_hash : str
        Hash from previous pipeline steps
    echo : bool, default=True
        Whether to print progress messages
    echo_indent : int, default=0
        Indentation level for progress messages
        
    Returns
    -------
    Model
        Model instance, either loaded from cache or newly trained
    """
    data_dir = data_dir / "model"
    data_dir.mkdir(parents=True, exist_ok=True)

    load_print(
        "Running model pipeline...", echo=echo, indent=echo_indent, end="\n"
    )

    module = get_module(config.type)
    model = module.Model(config)  # type: ignore

    try:
        model = model.read(data_dir, prev_hash)
        done_print(
            "Ran model pipeline using cache.",
            echo=echo,
            indent=echo_indent,
            overwrite_n_extra_lines=1,
        )
    except FileNotFoundError:
        train_inputs, train_labels = train_data
        load_print("Training model...", echo=echo, indent=echo_indent + 2)
        model = model.train(train_inputs, train_labels)
        done_print("Trained model.", echo=echo, indent=echo_indent + 2)
        load_print("Saving model...", echo=echo, indent=echo_indent + 2)
        model.save(data_dir, prev_hash)
        done_print("Saved model.", echo=echo, indent=echo_indent + 2)
        done_print(
            "Ran model pipeline.",
            echo=echo,
            indent=echo_indent,
            overwrite_n_extra_lines=3,
        )

    return model
