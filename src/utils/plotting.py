import plotly.graph_objects as go
import plotly.io

"""
Utility module for plotting and visualization.

This module provides functions and variables for consistent plotting
across the project, including a custom dark theme template, color schemes,
and helper functions for working with colors.
"""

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
    """
    Initialize the plotting environment with a custom template.
    
    Sets the default plotly template to a custom dark theme defined in the template variable.
    """
    plotly.io.templates["custom"] = go.layout.Template(template)
    plotly.io.templates.default = "custom"


def convert_colour(
    colour: str, *, opacity: float = 1
) -> str:  # pragma: no cover
    """
    Convert a hex color to an rgba color string with specified opacity.
    
    Parameters
    ----------
    colour : str
        Hex color string (e.g., "#fd7f6f")
    opacity : float, default 1
        Opacity value between 0 and 1
        
    Returns
    -------
    str
        RGBA color string (e.g., "rgba(253,127,111,1)")
    """
    colour = colour.lstrip("#")
    return (
        "rgba("
        + ",".join(str(int(colour[i : i + 2], 16)) for i in (0, 2, 4))
        + f",{opacity})"
    )
