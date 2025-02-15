from pathlib import Path

import uvicorn
from starlette.applications import Starlette

from src.data import read_data

from . import api, config
from .logging import init_logging, logger

############
# external #
############


def create_app() -> Starlette:
    init_logging()

    data = read_data(data_dir=Path(__file__).parent / ".." / ".." / "data")

    app = Starlette(
        debug=config.DEBUG,
        routes=api.get_routes(data),
    )

    logger.info("App started.")
    if config.DEBUG:
        logger.warning("Running in debug mode.")

    return app


def run_server() -> None:
    init_logging()

    logger.info(
        f"Starting app in {'debug' if config.DEBUG else 'production'} mode "
        f"on port {config.PORT}"
    )

    uvicorn.run(
        "src.dashboard.app:create_app",
        factory=True,
        host=config.HOST,
        port=config.PORT,
        reload=config.RELOAD,
        reload_dirs=str((Path(__file__).parent / "..").absolute()),
        log_level="debug" if config.DEBUG else "info",
        access_log=True,
    )
