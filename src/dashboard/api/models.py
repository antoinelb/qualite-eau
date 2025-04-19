from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import BaseRoute, Route

from src import utils
from src.analysis import read_all_evaluations, read_all_feature_importance
from src.experiment import Config

from .utils import JSONResponse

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


async def _get_explainability_data(_: Request) -> Response:
    importance = read_all_feature_importance(data_dir=utils.paths.data_dir)
    data = [
        {
            "config": config["name"],
            "model": config["model"]["type"],
            "importance": importance_,
        }
        for config, importance_ in importance
    ]
    return JSONResponse(data)
