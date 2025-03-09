import polars as pl
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import BaseRoute, Route

from src import utils
from src.data import read_data

from .utils import JSONResponse, with_query_string_params

############
# external #
############


def get_routes() -> list[BaseRoute]:
    return [
        Route(
            "/",
            endpoint=_get_data,
            methods=["GET"],
        ),
    ]


############
# internal #
############


@with_query_string_params(args=["station"])
async def _get_data(_: Request, station: str) -> Response:
    data, __ = read_data(data_dir=utils.paths.data_dir, echo=True)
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
