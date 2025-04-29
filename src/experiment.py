import shutil
from pathlib import Path

import polars as pl
import pydantic
import ruamel.yaml

from src import utils
from src.utils.print import done_print, load_print

from . import analysis as analysis_
from . import data as data_
from . import model as model_
from . import preprocess as preprocess_

#########
# types #
#########


class Config(pydantic.BaseModel):
    name: str
    experiment: str = "dev"
    hash: str = ""
    data: data_.Config = data_.Config()
    preprocess: preprocess_.Config = preprocess_.Config()
    model: pydantic.SerializeAsAny[model_.Config] = model_.parse_config()
    analysis: analysis_.Config = analysis_.Config()

    _parse_model = utils.validators.parse_config("model", model_.parse_config)
    _hash_config = utils.validators.hash_config()


############
# external #
############


def read_config(path: Path | str) -> Config:
    """
    Reads the config in `path`, converting it and validating it to a Config object.

    Parameters
    ----------
    path : Path | str
        Path with the config written in yaml

    Returns
    -------
    Config
        Config object
    """

    if isinstance(path, str):
        path = Path(path)
    yaml = ruamel.yaml.YAML()
    config = yaml.load(path)
    config["name"] = path.stem
    return Config(**config)


def save_config(config: Config, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    config_ = _add_comments(config)
    del config_["name"]
    yaml = ruamel.yaml.YAML()
    yaml.dump(config_, path)


def run_experiment(
    config: Config,
    data_dir: Path,
    *,
    run_explainability: bool = False,
    echo: bool = True,
) -> tuple[
    tuple[pl.DataFrame, pl.DataFrame],
    preprocess_.Preprocess,
    model_.Model,
    pl.DataFrame,
]:
    """
    Runs all steps of the experiment parametrized by `config`.

    Parameters
    ----------
    config : Config
        Config object containing all parameters of the experiment
    data_dir : Path
        Directory where to save the data, models and results
    run_explainability : bool (default : False)
        If shap global explainability should be run
    echo : bool (default : True)
        If messages should be printed to the terminal

    Returns
    -------
    tuple[pl.DataFrame, pl.DataFrame]
        Train and test data
    Preprocess
        Object to perform preprocessing or reverse it
    Model
        Model used to predict wanted labels
    pl.DataFrame
        Results
    """
    if echo:
        print(
            f"\033[1m\033[95m[-] Running experiment {config.name}\033[0m".ljust(
                shutil.get_terminal_size().columns
            )
        )

    experiment_dir = (
        data_dir
        / "experiments"
        / config.experiment
        / f"{config.name}_{config.hash}"
    )
    experiment_dir.mkdir(parents=True, exist_ok=True)
    ruamel.yaml.YAML().dump(config.model_dump(), experiment_dir / "config.yml")

    data = data_.read_data(config.data, data_dir, echo=echo, echo_indent=2)
    train_data = data.filter(pl.col("dataset") == "train").drop("dataset")
    test_data = data.filter(pl.col("dataset") == "test").drop("dataset")

    load_print(
        "Running preprocessing pipeline...", echo=echo, indent=2, end="\n"
    )
    preprocess = preprocess_.Preprocess(
        config.preprocess,
        train_data,
        data_dir=data_dir,
        prev_hash=config.data.hash,
    )
    train_inputs, train_labels = preprocess(
        train_data, cache_name="train", is_test=False
    )
    done_print(
        "Ran preprocessing pipeline.",
        echo=echo,
        indent=2,
        overwrite_n_extra_lines=1,
    )

    model = model_.get_model(
        config.model,
        (train_inputs, train_labels),
        data_dir=data_dir,
        prev_hash=f"{config.data.hash}_{config.preprocess.hash}",
        echo=echo,
        echo_indent=2,
    )

    evaluation = analysis_.analyse_model(
        config.analysis,
        model,
        preprocess,
        train_data,
        test_data,
        data_dir=experiment_dir,
        run_explainability=run_explainability,
        echo=echo,
        echo_indent=2,
    )

    return (train_data, test_data), preprocess, model, evaluation


############
# internal #
############


def _add_comments(config: Config) -> ruamel.yaml.CommentedMap:
    config_ = ruamel.yaml.CommentedMap(config.model_dump())
    config_.yaml_add_eol_comment("name of the experiment", "experiment")
    config_.yaml_add_eol_comment(
        "hash of the config (automatically modified)", "hash"
    )
    config_["data"] = data_.add_comments(config.data)
    config_["preprocess"] = preprocess_.add_comments(config.preprocess)
    config_["model"] = model_.add_comments(config.model)
    config_["analysis"] = analysis_.add_comments(config.analysis)
    return config_
