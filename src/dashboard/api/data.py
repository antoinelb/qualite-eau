import functools

import polars as pl
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import BaseRoute, Route

from src import utils
from src.data import read_data
from src.experiment import Config

from .utils import JSONResponse, with_query_string_params

############
# external #
############


def get_routes(config: Config) -> list[BaseRoute]:
    return [
        Route(
            "/map",
            endpoint=functools.partial(_get_map_data, config=config),
            methods=["GET"],
        ),
        Route(
            "/timeline",
            endpoint=functools.partial(_get_timeline_data, config=config),
            methods=["GET"],
        ),
    ]


############
# internal #
############


async def _get_map_data(_: Request, config: Config) -> Response:
    data = read_data(config.data, data_dir=utils.paths.data_dir)
    return JSONResponse(
        data.select(pl.col("station_id").alias("station"), "lat", "long")
        .unique()
        .to_dicts()
    )


@with_query_string_params(args=["station"])
async def _get_timeline_data(
    _: Request, config: Config, station: str
) -> Response:
    data = read_data(config.data, data_dir=utils.paths.data_dir)
    data = data.filter(pl.col("station_id") == station)
    return JSONResponse(data.to_dicts())
