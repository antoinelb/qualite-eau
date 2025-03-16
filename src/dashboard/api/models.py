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
            "/performance",
            endpoint=_get_performance_data,
            methods=["GET"],
        ),
        Route(
            "/explainability",
            endpoint=_get_explainability_data,
            methods=["GET"],
        ),
    ]


############
# internal #
############


@with_query_string_params(args=["station"])
async def _get_performance_data(_: Request, station: str) -> Response:
    data = pl.DataFrame(
        {
            "model": ["linear_regression", "mean", "last"],
            "rmse": [0.5, 0.4, 0.3],
            "station_rmse": [0.6, 0.5, 0.4],
        }
    )
    return JSONResponse(data)


@with_query_string_params(args=["model"])
async def _get_explainability_data(_: Request, model: str) -> Response:
    data = pl.DataFrame(
        {
            "feature": ["a", "b", "c"],
            "importance": [1, -2, 3],
            "value": [-1, 1, -1],
        }
    )
    return JSONResponse(data)
