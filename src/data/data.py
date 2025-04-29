from pathlib import Path

import polars as pl
import pydantic
import ruamel.yaml

from src import utils
from src.utils.print import done_print, load_print

from . import flow as flow_
from . import join as join_
from . import quality as quality_
from . import split as split_
from . import weather as weather_

"""
Main data management module for water quality analysis.

This module orchestrates the complete data pipeline, including reading quality,
flow, and weather data, joining different data sources, and splitting the data
into training and test sets based on configuration parameters.
"""

#########
# types #
#########


class Config(pydantic.BaseModel):
    """
    Configuration for the data pipeline.
    
    This class contains nested configurations for weather data processing,
    data joining, and data splitting, as well as a hash for caching.
    """
    weather: weather_.Config = weather_.Config()
    join: join_.Config = join_.Config()
    split: split_.Config = split_.Config()
    hash: str = ""

    _hash_config = utils.validators.hash_config()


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
    config_.yaml_add_eol_comment(
        "hash of the config (automatically modified)", "hash"
    )
    config_["weather"] = weather_.add_comments(config.weather)
    config_["join"] = join_.add_comments(config.join)
    config_["split"] = split_.add_comments(config.split)
    return config_


def read_data(
    config: Config,
    data_dir: Path,
    *,
    skip_cache: bool = False,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    """
    Read and process data based on configuration.
    
    This function handles the complete data pipeline, including reading raw data,
    joining different data sources, and splitting the data into train and test sets.
    
    Parameters
    ----------
    config : Config
        Data configuration
    data_dir : Path
        Root directory for data
    skip_cache : bool, default=False
        Whether to skip using cached data
    echo : bool, default=True
        Whether to print progress messages
    echo_indent : int, default=0
        Indentation level for progress messages
        
    Returns
    -------
    pl.DataFrame
        Processed DataFrame ready for model training and evaluation
    """
    data_dir = data_dir / "data"
    data_dir.mkdir(exist_ok=True)

    load_print(
        "Running data pipeline...", echo=echo, indent=echo_indent, end="\n"
    )

    cache_path = data_dir / f"data_{config.hash}.ipc"
    if cache_path.exists() and not skip_cache:
        load_print("Reading cached data...", echo=echo, indent=echo_indent)
        data = pl.read_ipc(cache_path)
        done_print(
            "Ran data pipeline using cache.",
            echo=echo,
            indent=echo_indent,
            overwrite_n_extra_lines=1,
        )
        return data

    else:
        quality, flow, weather = _read_data(
            config,
            data_dir,
            skip_cache=skip_cache,
            echo=echo,
            echo_indent=echo_indent + 2,
        )
        data = join_.join_data(
            config.join,
            quality,
            flow,
            weather,
            data_dir=data_dir,
            prev_hash=config.weather.hash,
            echo=echo,
            echo_indent=echo_indent + 2,
        )
        data = split_.split_data(
            config.split,
            data,
            data_dir=data_dir,
            prev_hash=f"{config.weather.hash}{config.join.hash}",
        )
        data.write_ipc(cache_path)
        done_print(
            "Ran data pipeline.",
            echo=echo,
            indent=echo_indent,
            overwrite_n_extra_lines=6,
        )
        return data


############
# internal #
############


def _read_data(
    config: Config,
    data_dir: Path,
    *,
    skip_cache: bool = False,
    echo: bool = True,
    echo_indent: int = 0,
) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """
    Read raw data from different sources.
    
    Parameters
    ----------
    config : Config
        Data configuration
    data_dir : Path
        Root directory for data
    skip_cache : bool, default=False
        Whether to skip using cached data
    echo : bool, default=True
        Whether to print progress messages
    echo_indent : int, default=0
        Indentation level for progress messages
        
    Returns
    -------
    tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]
        Tuple containing (quality_data, flow_data, weather_data)
    """
    quality_data = quality_.read_quality_data(
        data_dir=data_dir, echo=echo, echo_indent=echo_indent
    )
    flow_data = flow_.read_flow_data(
        quality_data, data_dir=data_dir, echo=echo, echo_indent=echo_indent
    )
    weather_data = weather_.read_weather_data(
        config.weather,
        quality_data,
        data_dir=data_dir,
        echo=echo,
        echo_indent=echo_indent,
    )
    return quality_data, flow_data, weather_data
