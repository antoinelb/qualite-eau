from pathlib import Path
from typing import Any, get_args

import polars as pl
import pydantic
import ruamel.yaml

from src import utils
from src.model import Model
from src.preprocess import Preprocess
from src.utils.print import done_print, load_print

from .evaluation import (
    METRIC,
    SPLIT_BY,
    compute_local_feature_importance,
    evaluate,
)


class Config(pydantic.BaseModel):
    hash: str = ""
    seed: int = 0
    metrics: list[METRIC] = ["rmse"]
    split_by: list[SPLIT_BY] = []
    shap_n_samples: int = 200
    shap_n_means: int = 10

    _set_seed = utils.validators.set_seed_if_missing("seed")
    _hash_config = utils.validators.hash_config()


############
# external #
############


def add_comments(config: Config) -> ruamel.yaml.CommentedMap:
    config_ = ruamel.yaml.CommentedMap(config.model_dump())
    config_.yaml_add_eol_comment(
        "hash of the config (automatically modified)", "hash"
    )
    config_.yaml_add_eol_comment(
        "random seed to use (set to 0 to have new seed)", "seed"
    )
    config_.yaml_add_eol_comment(
        f"list of metrics to compute ({', '.join(get_args(METRIC))})",
        "metrics",
    )
    config_.yaml_add_eol_comment(
        "list of features to compute metrics by in addition to "
        + f"global metrics ({', '.join(get_args(SPLIT_BY))})",
        "split_by",
    )
    config_.yaml_add_eol_comment(
        "for how many rows to compute shap values",
        "shap_n_samples",
    )
    config_.yaml_add_eol_comment(
        "how to split the training space when computing shap values",
        "shap_n_means",
    )
    return config_


def analyse_model(
    config: Config,
    model: Model,
    preprocess: Preprocess,
    train_data: pl.DataFrame,
    test_data: pl.DataFrame,
    *,
    data_dir: Path,
    run_explainability: bool = False,
    skip_cache: bool = False,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    load_print(
        "Running analysis pipeline...", echo=echo, indent=echo_indent, end="\n"
    )

    evaluation, used_cache = evaluate(
        model,
        preprocess,
        train_data,
        test_data,
        metrics=config.metrics,
        split_by=config.split_by,
        data_dir=data_dir,
        skip_cache=skip_cache,
        echo=echo,
        echo_indent=echo_indent + 2,
    )
    if run_explainability:
        compute_local_feature_importance(
            model,
            preprocess,
            train_data,
            test_data,
            data_dir=data_dir,
            n_samples=config.shap_n_samples,
            n_means=config.shap_n_means,
            seed=config.seed,
            echo=echo,
            echo_indent=echo_indent + 2,
        )

    if used_cache:
        done_print(
            "Ran analysis pipeline using cache.",
            echo=echo,
            indent=echo_indent,
            overwrite_n_extra_lines=1,
        )
    else:
        done_print(
            "Ran analysis pipeline.",
            echo=echo,
            indent=echo_indent,
            overwrite_n_extra_lines=2,
        )

    return evaluation


def read_all_evaluations(
    data_dir: Path,
) -> list[tuple[dict[str, Any], pl.DataFrame, dict[str, pl.DataFrame]]]:
    data_dir = data_dir / "experiments"
    experiments = [_read_evaluation(path) for path in data_dir.glob("*/*")]
    return experiments


def read_all_feature_importance(
    data_dir: Path,
) -> list[tuple[dict[str, Any], pl.DataFrame]]:
    data_dir = data_dir / "experiments"
    importance = [
        _read_feature_importance(path) for path in data_dir.glob("*/*")
    ]
    return [
        (config, importance_)
        for config, importance_ in importance
        if importance_ is not None
    ]


############
# internal #
############


def _read_evaluation(
    path: Path,
) -> tuple[dict[str, Any], pl.DataFrame, dict[str, pl.DataFrame]]:
    yaml = ruamel.yaml.YAML()
    config = yaml.load(path / "config.yml")
    config["name"] = path.stem

    results = pl.read_csv(path / "evaluation.csv")
    results_by = {
        file.stem.split("_")[-1]: pl.read_csv(
            file, infer_schema_length=100_000
        )
        for file in path.glob("evaluation_*.csv")
    }

    return config, results, results_by


def _read_feature_importance(
    path: Path,
) -> tuple[dict[str, Any], pl.DataFrame | None]:
    yaml = ruamel.yaml.YAML()
    config = yaml.load(path / "config.yml")
    config["name"] = path.stem

    if (path / "shap_values.csv").exists():
        importance = pl.read_csv(path / "shap_values.csv")
    else:
        importance = None

    return config, importance
