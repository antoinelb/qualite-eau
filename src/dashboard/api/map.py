import polars as pl
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import BaseRoute, Route

from src import utils
from src.data import read_quality_data

from .utils import JSONResponse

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


def _get_data(_: Request) -> Response:
    data, _ = read_quality_data(data_dir=utils.paths.data_dir, echo=True)
    return JSONResponse(
        data.select(pl.col("station_id").alias("station"), "lat", "long")
        .unique()
        .to_dicts()
    )
