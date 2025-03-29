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


# def compute_global_feature_importance(
#     train_data: pl.DataFrame,
#     test_data: pl.DataFrame,
#     preprocess: Preprocess,
#     model: Model,
#     *,
#     n_sample: int = 200,
#     n_means: int = 10,
#     seed: int = 0,
# ) -> pl.DataFrame:
#     test_data = test_data.sample(n=n_sample, seed=seed)
#     return compute_local_feature_importance(
#         train_data, test_data, preprocess, model, n_means=n_means
#     )
#     # return (
#     #     local_importance.group_by("feature")
#     #     .agg(pl.col("importance").abs().mean())
#     #     .with_columns(pl.col("importance") / pl.col("importance").sum())
#     #     .sort("importance", descending=True)
#     # )


# def compute_local_feature_importance(
#     train_data: pl.DataFrame,
#     test_data: pl.DataFrame,
#     preprocess: Preprocess,
#     model: Model,
#     *,
#     n_means: int = 10,
# ) -> pl.DataFrame:
#     if isinstance(model, (last.Model, mean.Model)):
#         raise TypeError(
#             "L'importance des variables ne peut être calculé pour les modèles last et mean."
#         )
#     train_inputs = model.select_features(
#         preprocess(train_data.drop("ss (mg/l)", strict=False))
#     )
#     test_inputs = model.select_features(
#         preprocess(test_data.drop("ss (mg/l)", strict=False))
#     )

#     explainer = shap.KernelExplainer(
#         model.predict, shap.kmeans(train_inputs.to_numpy(), n_means).data
#     )
#     shap_values = explainer.shap_values(test_inputs.to_numpy(), nsamples=500)
#     importance = pl.concat(
#         [
#             test_data.select("no_station", "date"),
#             pl.DataFrame(shap_values, schema=train_inputs.columns),
#         ],
#         how="horizontal",
#     ).unpivot(
#         index=["no_station", "date"],
#         variable_name="feature",
#         value_name="importance",
#     )
#     return (
#         test_data.unpivot(
#             index=["no_station", "date"],
#             variable_name="feature",
#             value_name="value",
#         )
#         .join(
#             preprocess(test_data).unpivot(
#                 index=["no_station", "date"],
#                 variable_name="feature",
#                 value_name="preprocessed_value",
#             ),
#             on=["no_station", "date", "feature"],
#         )
#         .join(importance, on=["no_station", "date", "feature"])
#         .sort(
#             "no_station",
#             "date",
#             pl.col("importance").abs(),
#             descending=[False, False, True],
#         )
#     )


# def plot_beeswarm(data: pl.DataFrame, n_features: int = 20) -> go.Figure:
#     features = (
#         data.group_by("feature")
#         .agg(pl.col("importance").abs().mean())
#         .sort("importance")
#         .tail(n_features)["feature"]
#     )
#     data = data.filter(pl.col("feature").is_in(features))
#     return go.Figure(
#         go.Scatter(
#             x=data["importance"],
#             y=data["feature"],
#             marker={
#                 "color": data["preprocessed_value"],
#                 "colorscale": "bluered",
#                 "showscale": True,
#                 "colorbar": {
#                     "title": {
#                         "text": "Feature value",
#                         "side": "right",
#                     },
#                     "tickvals": [
#                         data["preprocessed_value"].min(),
#                         data["preprocessed_value"].max(),
#                     ],
#                     "ticktext": ["low", "high"],
#                 },
#             },
#             text=data["value"],
#             mode="markers",
#         ),
#         {
#             "height": 40 * data["feature"].n_unique(),
#             "yaxis": {
#                 "autorange": "reversed",
#                 "showgrid": False,
#             },
#             "xaxis": {
#                 "title": "SHAP value (impact on model output)",
#                 "showgrid": False,
#             },
#             "shapes": [
#                 {
#                     "type": "line",
#                     "x0": 0,
#                     "x1": 0,
#                     "xref": "x",
#                     "y0": 0,
#                     "y1": 1,
#                     "yref": "paper",
#                     "line_color": "rgb(230,230,230)",
#                     "line_width": 1,
#                     "layer": "below",
#                 }
#             ],
#         },
#     )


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
