from pathlib import Path

import numpy as np
import plotly.graph_objects as go
import polars as pl
import shap

from .models import Model, last, mean
from .preprocessing import Preprocess

############
# external #
############


def evaluate(
    train_data: pl.DataFrame,
    test_data: pl.DataFrame,
    preprocess: Preprocess,
    model: Model,
    *,
    data_dir: str | Path,
) -> pl.DataFrame:
    if not isinstance(data_dir, Path):
        data_dir = Path(data_dir)

    train_inputs, train_labels = preprocess(train_data)
    test_inputs, test_labels = preprocess(test_data)

    return pl.DataFrame(
        [
            {
                "model": name,
                **{
                    f"train_{col}": result
                    for col, result in _evaluate(
                        train_inputs, train_labels, preprocess, model
                    ).items()
                },
                **{
                    f"test_{col}": result
                    for col, result in _evaluate(
                        test_inputs, test_labels, preprocess, model
                    ).items()
                },
            }
            for name, model in models.items()
        ]
    )


############
# internal #
############


def _evaluate(
    inputs: pl.DataFrame,
    labels: pl.DataFrame,
    preprocess: Preprocess,
    model: Model,
) -> dict[str, float]:
    return (
        pl.concat(
            [
                labels,
                preprocess.reverse(
                    pl.DataFrame(model.predict(inputs), schema=labels.columns)
                ).rename({col: f"{col}_pred" for col in labels.columns}),
            ],
            how="horizontal",
        )
        .with_columns(
            [
                ((pl.col(col) - pl.col(f"{col}_pred")) ** 2)
                .mean()
                .sqrt()
                .alias(col)
                for col in labels.columns
            ]
        )
        .select(labels.columns)
        .to_dicts()[0]
    )
