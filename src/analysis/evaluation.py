from pathlib import Path
from typing import Literal, cast

import polars as pl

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
    train_data: pl.DataFrame,
    test_data: pl.DataFrame,
    *,
    metrics: list[METRIC],
    split_by: list[SPLIT_BY],
    data_dir: Path,
    skip_cache: bool = False,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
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
                ).with_columns(
                    pl.lit("train").alias("dataset"),
                ),
                _evaluate(
                    model,
                    preprocess,
                    test_data,
                    metrics=metrics,
                    split_by=None,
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
                    ).with_columns(
                        pl.lit("train").alias("dataset"),
                    ),
                    _evaluate(
                        model,
                        preprocess,
                        test_data,
                        metrics=metrics,
                        split_by=by,
                    ).with_columns(
                        pl.lit("test").alias("dataset"),
                    ),
                ]
            )
            by_results.write_csv(path)

        done_print("Evaluated model...", echo=echo, indent=echo_indent)
        return results

    else:
        return pl.read_csv(paths[0])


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
) -> pl.DataFrame:
    inputs, labels_norm = preprocess(data)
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
