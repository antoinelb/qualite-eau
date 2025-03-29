from pathlib import Path

import typer

from src.utils.print import done_print

from . import dashboard, data, experiment, utils

############
# external #
############


def run_cli() -> None:
    cli = _init_cli()
    cli()


############
# internal #
############


def _init_cli() -> typer.Typer:
    cli = typer.Typer(
        context_settings={"help_option_names": ["-h", "--help"]},
        pretty_exceptions_enable=False,
        pretty_exceptions_show_locals=False,
        add_completion=False,
    )
    cli.command("download")(_download)
    cli.command("d", hidden=True)(_download)
    cli.command("run")(_run)
    cli.command("r", hidden=True)(_run)
    cli.command("create")(_create_or_update)
    cli.command("c", hidden=True)(_create_or_update)
    return cli


def _run() -> None:
    """
    (r) Runs the dashboard
    """
    dashboard.run_server()


def _download() -> None:
    """
    (d) Downloads the data.
    """
    data.read_data(data_dir=utils.paths.data_dir)


def _create_or_update(
    file: str = typer.Argument(
        ...,
        help="Config file to create or update (a .yml extension will be added "
        "if missing)",
    )
) -> None:
    """
    (c) Creates or updates experiment an config file with defaults.
    """
    file = f"{file}.yml" if not file.endswith(".yml") else file
    path = Path(file)
    try:
        config = experiment.read_config(path)
        experiment.save_config(config, path)
        done_print(f"Updated config {file}.")
    except FileNotFoundError:
        config = experiment.Config(name=path.stem)
        experiment.save_config(config, path)
        done_print(f"Created config {file}.")
