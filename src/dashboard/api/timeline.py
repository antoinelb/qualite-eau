import functools

import plotly.graph_objects as go
import polars as pl
from starlette.requests import Request
from starlette.responses import HTMLResponse, PlainTextResponse, Response
from starlette.routing import BaseRoute, Mount, Route
from starlette.staticfiles import StaticFiles

from src.dashboard.utils.api import JSONResponse, with_query_string_params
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


@with_query_string_params(args=["station"])
async def _get_data(_: Request, data: Data, station: str) -> Response:
    quality = data["quality"].filter(pl.col("station_id") == station)
    flow = data["flow"].filter(pl.col("station_id") == station)
    weather = data["weather"].filter(pl.col("station_id") == station)
    return JSONResponse(
        {
            "quality": quality.to_dicts(),
            "flow": flow.to_dicts(),
            "weather": weather.to_dicts(),
        }
    )
