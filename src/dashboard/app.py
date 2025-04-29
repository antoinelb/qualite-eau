from pathlib import Path

import uvicorn
from starlette.applications import Starlette

from src.experiment import read_config

from . import api, config
from .logging import init_logging, logger

"""
Main application module for the water quality dashboard.

This module provides functions for creating and running the dashboard web application,
including server configuration and route setup.
"""

############
# external #
############


def create_app() -> Starlette:
    """
    Create and configure the Starlette application instance.
    
    This function initializes logging, loads the default configuration,
    and creates a Starlette application with the appropriate routes.
    
    Returns
    -------
    Starlette
        Configured Starlette application instance
    """
    init_logging()

    config_ = read_config(config.DEFAULT_CONFIG)

    app = Starlette(
        debug=config.DEBUG,
        routes=api.get_routes(config_),
    )

    logger.info("App started.")
    if config.DEBUG:
        logger.warning("Running in debug mode.")

    return app


def run_server() -> None:
    """
    Run the dashboard server.
    
    This function starts the Uvicorn server with the configured settings
    for host, port, and reload behavior. It also initializes logging and
    sets the appropriate log level based on debug mode.
    """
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
