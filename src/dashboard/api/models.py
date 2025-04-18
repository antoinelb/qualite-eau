import polars as pl
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import BaseRoute, Route

from src import utils
from src.analysis import read_all_evaluations
from src.experiment import Config

from .utils import JSONResponse, with_query_string_params

############
# external #
############


def get_routes(config: Config) -> list[BaseRoute]:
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


async def _get_performance_data(_: Request) -> Response:
    experiments = read_all_evaluations(data_dir=utils.paths.data_dir)
    data = [
        {
            "config": config["name"],
            "model": config["model"]["type"],
            "global": results,
            "by": results_by,
        }
        for config, results, results_by in experiments
    ]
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
