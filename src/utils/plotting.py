from typing import cast

import numpy as np
import plotly.graph_objects as go
import plotly.io
import polars as pl
import scipy.stats as st

#########
# types #
#########


colours = [
    "#fd7f6f",
    "#7eb0d5",
    "#b2e061",
    "#bd7ebe",
    "#ffb55a",
    "#ffee65",
    "#beb9db",
    "#fdcce5",
    "#8bd3c7",
]


template = {
    "layout": go.Layout(
        {
            "title": {
                "xanchor": "center",
                "x": 0.5,
            },
            "font": {
                "color": "rgb(230,230,230)",
            },
            "xaxis": {
                "gridcolor": "#2A3459",
                "linecolor": "rgb(230,230,230)",
                "automargin": True,
            },
            "yaxis": {
                "gridcolor": "#2A3459",
                "linecolor": "rgb(230,230,230)",
                "automargin": True,
            },
            "paper_bgcolor": "#212946",
            "plot_bgcolor": "#212946",
            "colorway": colours,
            "legend_traceorder": "normal",
        }
    )
}

############
# external #
############


def init_plotting() -> None:  # pragma: no cover
    plotly.io.templates["custom"] = go.layout.Template(template)
    plotly.io.templates.default = "custom"


def convert_colour(
    colour: str, *, opacity: float = 1
) -> str:  # pragma: no cover
    colour = colour.lstrip("#")
    return (
        "rgba("
        + ",".join(str(int(colour[i : i + 2], 16)) for i in (0, 2, 4))
        + f",{opacity})"
    )


def plot_distribution(
    data: pl.DataFrame,
    col: str,
    *,
    title: str | None = None,
    show_missing: bool = True,
    xlim: tuple[float, float] | None = None,
) -> go.Figure:
    if isinstance(data[col].dtype, (pl.String, pl.Date, pl.Datetime)) or (
        isinstance(data[col].dtype, (pl.Int64, pl.Int32, pl.UInt32, pl.UInt64))
        and data[col].n_unique() < 20
    ):
        return _plot_discrete_distribution(
            data, col, title=title, show_missing=show_missing
        )
    else:
        return _plot_continuous_distribution(
            data, col, title=title, show_missing=show_missing, xlim=xlim
        )


############
# internal #
############


def _plot_discrete_distribution(
    data: pl.DataFrame,
    col: str,
    *,
    title: str | None,
    show_missing: bool,
) -> go.Figure:
    if title is None:
        title = f"Distribution de {col}"

    p_null = cast(float, data[col].is_null().mean())
    data = data.filter(~pl.col(col).is_null())

    data = (
        data.group_by(col)
        .count()
        .with_columns(
            (pl.col("count") / pl.col("count").sum()).alias("proportion")
        )
    )

    if isinstance(data[col].dtype, pl.String):
        data = data.sort("count", descending=True)
    else:
        data = data.sort(col)

    if data.shape[0] < 10:
        plot = go.Bar(
            x=data[col],
            y=data["proportion"],
            text=data["count"],
            textposition="outside",
        )
    else:
        plot = go.Bar(
            x=data[col],
            y=data["proportion"],
        )

    if isinstance(data[col].dtype, (pl.Date, pl.Datetime)):
        xaxis = {
            "title": col,
        }
    else:
        xaxis = {
            "title": col,
            "type": "category",
        }

    return go.Figure(
        plot,
        {
            "title_text": title,
            "yaxis_title": "Proportion",
            "xaxis": xaxis,
            "annotations": (
                [
                    {
                        "showarrow": False,
                        "x": 1,
                        "xref": "paper",
                        "y": 1,
                        "yref": "paper",
                        "text": f"Proportion de valeurs manquantes: {p_null*100:.2f}%",
                    }
                ]
                if show_missing
                else []
            ),
        },
    )


def _plot_continuous_distribution(
    data: pl.DataFrame,
    col: str,
    *,
    title: str | None,
    show_missing: bool,
    xlim: tuple[float, float] | None,
) -> go.Figure:
    if title is None:
        title = f"Distribution de {col}"

    p_null = cast(float, data[col].is_null().mean())
    data = data.filter(~pl.col(col).is_null())

    if xlim is None:
        x = np.linspace(
            cast(float, data[col].min()),
            cast(float, data[col].max()),
            50,
        )
    else:
        x = np.linspace(xlim[0], xlim[1], 50)

    return go.Figure(
        go.Scatter(
            x=x,
            y=st.gaussian_kde(data[col].to_numpy())(x),
            fill="tozeroy",
        ),
        {
            "title_text": title,
            "yaxis_title": "Densité",
            "xaxis_title": col,
            "annotations": (
                [
                    {
                        "showarrow": False,
                        "x": 1,
                        "xref": "paper",
                        "y": 1,
                        "yref": "paper",
                        "text": f"Proportion de valeurs manquantes: {p_null*100:.2f}%",
                    }
                ]
                if show_missing
                else []
            ),
        },
    )
