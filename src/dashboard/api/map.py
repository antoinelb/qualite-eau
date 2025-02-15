import functools

import plotly.graph_objects as go
import polars as pl
from starlette.requests import Request
from starlette.responses import HTMLResponse, PlainTextResponse, Response
from starlette.routing import BaseRoute, Mount, Route
from starlette.staticfiles import StaticFiles

from src.dashboard.utils.api import JSONResponse
from src.data import Data

############
# external #
############


def get_routes(data: Data) -> list[BaseRoute]:
    return [
        Route(
            "/",
            endpoint=functools.partial(_get_data, data=data),
            methods=["GET"],
        ),
    ]


############
# internal #
############


def _get_data(_: Request, data: Data) -> Response:
    return JSONResponse(
        data["quality"]
        .select(pl.col("no_station").alias("station"), "lat", "long")
        .unique()
        .to_dicts()
    )
