import typer

from . import dashboard, data, utils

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
