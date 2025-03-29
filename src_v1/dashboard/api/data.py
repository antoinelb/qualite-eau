import polars as pl
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import BaseRoute, Route

from src import utils
from src.data import read_data, read_quality_data

from .utils import JSONResponse, with_query_string_params

############
# external #
############


def get_routes() -> list[BaseRoute]:
    return [
        Route(
            "/map",
            endpoint=_get_map_data,
            methods=["GET"],
        ),
        Route(
            "/timeline",
            endpoint=_get_timeline_data,
            methods=["GET"],
        ),
    ]


############
# internal #
############


async def _get_map_data(_: Request) -> Response:
    data, __ = read_quality_data(
        data_dir=utils.paths.data_dir / "raw", echo=True
    )
    return JSONResponse(
        data.select(pl.col("station_id").alias("station"), "lat", "long")
        .unique()
        .to_dicts()
    )


@with_query_string_params(args=["station"])
async def _get_timeline_data(_: Request, station: str) -> Response:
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
