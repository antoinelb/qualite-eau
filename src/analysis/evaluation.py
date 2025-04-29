import functools
from pathlib import Path
from typing import Literal, cast

import numpy as np
import polars as pl
import shap

from src.model import Model, last, mean
from src.preprocess import Preprocess
from src.utils.print import done_print, load_print, load_progress

"""
Evaluation module for water quality prediction models.

This module provides functions for evaluating model performance using various metrics
and computing feature importance using SHAP. It supports both global evaluation and
evaluation split by various attributes like station, year, or month.
"""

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
    train_data: pl.DataFrame,
    test_data: pl.DataFrame,
    *,
    metrics: list[METRIC],
    split_by: list[SPLIT_BY],
    data_dir: Path,
    skip_cache: bool = False,
    echo: bool = True,
    echo_indent: int = 0,
) -> tuple[pl.DataFrame, bool]:
    """
    Evaluate a model on train and test data with specified metrics.
    
    Parameters
    ----------
    model : Model
        Trained model to evaluate
    preprocess : Preprocess
        Preprocessing object
    train_data : pl.DataFrame
        Training data
    test_data : pl.DataFrame
        Test data
    metrics : list[METRIC]
        List of metrics to compute
    split_by : list[SPLIT_BY]
        List of features to compute metrics by
    data_dir : Path
        Directory to save evaluation results
    skip_cache : bool, default=False
        Whether to skip using cached results
    echo : bool, default=True
        Whether to print progress messages
    echo_indent : int, default=0
        Indentation level for progress messages
        
    Returns
    -------
    tuple[pl.DataFrame, bool]
        Tuple containing (evaluation results, whether cache was used)
    """
    paths = [
        data_dir / "evaluation.csv",
        *[data_dir / f"evaluation_{by}.csv" for by in split_by],
    ]
    if skip_cache or not all(path.exists() for path in paths):
        load_print("Evaluating model...", echo=echo, indent=echo_indent)
        results = pl.concat(
            [
                _evaluate(
                    model,
                    preprocess,
                    train_data,
                    metrics=metrics,
                    split_by=None,
                    is_test=False,
                ).with_columns(
                    pl.lit("train").alias("dataset"),
                ),
                _evaluate(
                    model,
                    preprocess,
                    test_data,
                    metrics=metrics,
                    split_by=None,
                    is_test=True,
                ).with_columns(
                    pl.lit("test").alias("dataset"),
                ),
            ]
        )
        results.write_csv(paths[0])
        for path, by in zip(paths[1:], split_by, strict=True):
            by_results = pl.concat(
                [
                    _evaluate(
                        model,
                        preprocess,
                        train_data,
                        metrics=metrics,
                        split_by=by,
                        is_test=False,
                    ).with_columns(
                        pl.lit("train").alias("dataset"),
                    ),
                    _evaluate(
                        model,
                        preprocess,
                        test_data,
                        metrics=metrics,
                        split_by=by,
                        is_test=True,
                    ).with_columns(
                        pl.lit("test").alias("dataset"),
                    ),
                ]
            )
            by_results.write_csv(path)

        done_print("Evaluated model...", echo=echo, indent=echo_indent)
        return results, False

    else:
        return pl.read_csv(paths[0]), True


def compute_local_feature_importance(
    model: Model,
    preprocess: Preprocess,
    train_data: pl.DataFrame,
    test_data: pl.DataFrame,
    *,
    data_dir: Path,
    n_samples: int = 200,
    n_means: int = 10,
    seed: int = 0,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    """
    Compute local feature importance using SHAP.
    
    Parameters
    ----------
    model : Model
        Trained model to analyze
    preprocess : Preprocess
        Preprocessing object
    train_data : pl.DataFrame
        Training data
    test_data : pl.DataFrame
        Test data
    data_dir : Path
        Directory to save feature importance results
    n_samples : int, default=200
        Number of samples to use from test data
    n_means : int, default=10
        Number of clusters to use for background data
    seed : int, default=0
        Random seed for reproducibility
    echo : bool, default=True
        Whether to print progress messages
    echo_indent : int, default=0
        Indentation level for progress messages
        
    Returns
    -------
    pl.DataFrame
        DataFrame with feature importance values
        
    Raises
    ------
    TypeError
        If model is not compatible with SHAP analysis
    """
    if isinstance(model, (last.Model, mean.Model)):
        raise TypeError(
            "L'importance des variables ne peut être calculé pour les modèles last et mean."
        )

    path = data_dir / "shap_values.csv"

    if path.exists():
        return pl.read_csv(path)
    else:
        train_inputs_, train_labels = preprocess(train_data, is_test=False)
        test_inputs, _ = preprocess(
            test_data.sample(n=n_samples, seed=seed), is_test=True
        )
        train_inputs = shap.kmeans(
            train_inputs_.drop("station_id", "date").to_numpy(), n_means
        ).data

        importance_ = [
            _compute_local_feature_importance_for_label(
                label, model, preprocess, train_inputs, test_inputs
            )
            for label in load_progress(
                train_labels.columns,
                "Computing local feature importance...",
                echo=echo,
                indent=echo_indent,
            )
        ]
        importance = pl.concat(
            [
                importance_[0],
                *[
                    i.drop("station_id", "date", "feature")
                    for i in importance_[1:]
                ],
            ],
            how="horizontal",
        )
        importance.write_csv(path)
        done_print("Computed local feature importance.")
        return importance


############
# internal #
############


def _evaluate(
    model: Model,
    preprocess: Preprocess,
    data: pl.DataFrame,
    *,
    metrics: list[METRIC],
    split_by: SPLIT_BY | None,
    is_test: bool,
) -> pl.DataFrame:
    """
    Evaluate a model on a dataset with specified metrics.
    
    Parameters
    ----------
    model : Model
        Trained model to evaluate
    preprocess : Preprocess
        Preprocessing object
    data : pl.DataFrame
        Data to evaluate on
    metrics : list[METRIC]
        List of metrics to compute
    split_by : SPLIT_BY | None
        Feature to compute metrics by, or None for global metrics
    is_test : bool
        Whether this is test data
        
    Returns
    -------
    pl.DataFrame
        DataFrame with evaluation results
    """
    inputs, labels_norm = preprocess(
        data, cache_name="test" if is_test else "train", is_test=is_test
    )
    labels_norm = pl.concat(
        [data.select("station_id", "date"), labels_norm], how="horizontal"
    )

    predictions_norm = cast(
        pl.DataFrame, model.predict(inputs, as_dataframe=True)
    )
    predictions = preprocess.reverse(predictions_norm)

    results = pl.concat(
        [
            _compute_metrics(
                predictions,
                data.select(
                    "station_id",
                    "date",
                    *predictions.columns,
                ),
                features=predictions.columns,
                metrics=metrics,
                by=split_by,
            ).with_columns(pl.lit(False).alias("normalised")),
            _compute_metrics(
                predictions_norm,
                labels_norm,
                features=predictions.columns,
                metrics=metrics,
                by=split_by,
            ).with_columns(pl.lit(True).alias("normalised")),
        ],
    )

    return results


def _compute_metrics(
    predictions: pl.DataFrame,
    labels: pl.DataFrame,
    *,
    features: list[str],
    metrics: list[METRIC],
    by: SPLIT_BY | None = None,
) -> pl.DataFrame:
    """
    Compute specified metrics between predictions and labels.
    
    Parameters
    ----------
    predictions : pl.DataFrame
        Predictions from the model
    labels : pl.DataFrame
        Actual label values
    features : list[str]
        List of features to compute metrics for
    metrics : list[METRIC]
        List of metrics to compute
    by : SPLIT_BY | None, default=None
        Feature to group by when computing metrics, or None for global metrics
        
    Returns
    -------
    pl.DataFrame
        DataFrame with computed metrics
    """
    metrics_ = {
        "rmse": _rmse,
        "mae": _mae,
    }
    data = (
        pl.concat(
            [
                labels.rename({"station_id": "station"})
                .with_columns(
                    pl.col("date").dt.year().alias("year"),
                    pl.col("date").dt.month().alias("month"),
                )
                .drop("date"),
                predictions.rename({col: f"{col}_pred" for col in features}),
            ],
            how="horizontal",
        )
        .with_columns(
            [pl.col(col) - pl.col(f"{col}_pred") for col in features]
        )
        .drop([f"{col}_pred" for col in features])
    )
    if by is None:
        return pl.concat(
            [
                data.select(
                    [metrics_[metric](pl.col(col)) for col in features]
                )
                for metric in metrics
            ]
        ).transpose(
            include_header=True,
            header_name="feature",
            column_names=metrics,
        )
    else:
        return pl.concat(
            [
                data.group_by(by)
                .agg(metrics_[metric](pl.col(col)) for col in features)
                .unpivot(index=by, variable_name="feature", value_name=metric)
                .drop(*([by, "feature"] if i != 0 else []))
                for i, metric in enumerate(metrics)
            ],
            how="horizontal",
        )


def _rmse(diff: pl.Expr) -> pl.Expr:
    return diff.pow(2).mean().sqrt()


def _mae(diff: pl.Expr) -> pl.Expr:
    return diff.abs().mean()


def _compute_local_feature_importance_for_label(
    label: str,
    model: Model,
    preprocess: Preprocess,
    train_inputs: np.ndarray,
    test_inputs: pl.DataFrame,
) -> pl.DataFrame:
    """
    Compute SHAP feature importance for a specific label.
    
    Parameters
    ----------
    label : str
        Label name to compute importance for
    model : Model
        Trained model to analyze
    preprocess : Preprocess
        Preprocessing object
    train_inputs : np.ndarray
        Training data inputs (used as background data for SHAP)
    test_inputs : pl.DataFrame
        Test data inputs to compute importance for
        
    Returns
    -------
    pl.DataFrame
        DataFrame with feature importance values for the label
    """
    explainer = shap.KernelExplainer(
        functools.partial(model.predict, label=label), train_inputs
    )
    shap_values = explainer.shap_values(
        test_inputs.drop("station_id", "date").to_numpy(),
        nsamples=500,
        silent=True,
    )

    importance = pl.concat(
        [
            test_inputs.select("station_id", "date"),
            pl.DataFrame(
                shap_values,
                schema=test_inputs.drop("station_id", "date").columns,
            ),
        ],
        how="horizontal",
    ).unpivot(
        index=["station_id", "date"],
        variable_name="feature",
        value_name=f"{label}_importance",
    )

    return test_inputs.unpivot(
        index=["station_id", "date"],
        variable_name="feature",
        value_name=f"{label}_value",
    ).join(importance, on=["station_id", "date", "feature"])
