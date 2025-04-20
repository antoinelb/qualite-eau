import plotly.graph_objects as go
import plotly.io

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
