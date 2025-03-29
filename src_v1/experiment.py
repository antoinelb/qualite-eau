from pathlib import Path
from typing import Any, Callable

import pydantic
import ruamel.yaml

from src import utils

from . import models
from .data import join_data, read_data, split_data
from .preprocessing import Preprocess

#########
# types #
#########


class Config(pydantic.BaseModel):
    name: str
    hash: str = ""

    _hash_config: Callable[..., Any] = utils.validators.hash_config()


############
# external #
############


def run_experiment(data_dir: str | Path) -> None:
    if not isinstance(data_dir, Path):
        data_dir = Path(data_dir)

    data_, hash_ = read_data(data_dir=data_dir)
    data, hash_ = join_data(data_, data_dir=data_dir, prev_hash=hash_)
    train_data, test_data, hash_ = split_data(
        data, data_dir=data_dir, prev_hash=hash_
    )

    preprocess = Preprocess(train_data, data_dir=data_dir, prev_hash=hash_)
    train_inputs, train_labels = preprocess(train_data, hash_="train")

    models_ = {
        "linear_regression": models.linear_regression.Model(
            data_dir=data_dir, prev_hash=preprocess.hash
        ),
    }

    for model in models_.values():
        if not model.trained:
            model = model.train(train_inputs, train_labels)
        if not model.evaluated:
            _ = model.evaluate(preprocess, train_data, test_data)

    return {name: model.read_evaluation() for name, model in models_.items()}


def read_config(path: Path | str) -> Config:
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


############
# internal #
############


def _add_comments(config: Config) -> ruamel.yaml.CommentedMap:
    config_ = ruamel.yaml.CommentedMap(config.model_dump())
    config_.yaml_add_eol_comment("name of the experiment", "experiment")
    config_.yaml_add_eol_comment(
        "hash of the config (automatically modified)", "hash"
    )
    return config_
