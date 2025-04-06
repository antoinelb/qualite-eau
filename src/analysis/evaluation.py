from pathlib import Path
from typing import Literal, get_args

import polars as pl
import pydantic
import ruamel.yaml

from src import utils
from src.model import Model
from src.preprocess import Preprocess
from src.utils.print import done_print, load_print

#########
# types #
#########

METRIC = Literal["rmse", "mae"]
SPLIT_BY = Literal["station", "year", "month"]

############
# external #
############


def evaluate(
    model: Model,
    preprocess: Preprocess,
    train_data: tuple[pl.DataFrame, pl.DataFrame],
    test_data: tuple[pl.DataFrame, pl.DataFrame],
    *,
    metrics: list[METRIC],
    split_by: list[SPLIT_BY],
    data_dir: Path,
    skip_cache: bool = False,
    echo: bool = True,
    echo_indent: int = 0,
) -> None:
    path = data_dir / "evaluation.csv"
    if skip_cache or not path.exists():
        load_print("Evaluating model...", echo=echo, indent=echo_indent)
        print()
        train_results = pl.concat(
            [
                _evaluate(
                    model,
                    preprocess,
                    train_data,
                    metrics=metrics,
                    split_by=_split_by,
                ).with_columns(
                    pl.lit("train").alias("dataset"),
                    pl.lit(_split_by).alias("by"),
                )
                for _split_by in [None, *split_by]
            ]
        )

        done_print("Evaluated model...", echo=echo, indent=echo_indent)


############
# internal #
############


def _evaluate(
    model: Model,
    preprocess: Preprocess,
    data: tuple[pl.DataFrame, pl.DataFrame],
    *,
    metrics: list[METRIC],
    split_by: SPLIT_BY | None = None,
) -> pl.DataFrame:
    inputs, labels = data
    predictions = model.predict(inputs, as_dataframe=True)
    print(predictions)
    return predictions
