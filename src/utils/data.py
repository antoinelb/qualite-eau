import re
from pathlib import Path

import polars as pl


def read_legend(*, data_dir: Path | str) -> dict[str, str]:
    if isinstance(data_dir, str):
        data_dir = Path(data_dir)
    path = data_dir / "quality" / "legende.csv"
    data = pl.read_csv(path)
    return dict(zip(data["abbreviation"].str.to_lowercase(), data["nom"]))


def convert_name(col: str, *, legend: dict[str, str]) -> str:
    match = re.match(r"^([a-z0-9\-]+)(?: \(([^\)]+)\))?$", col)

    if match is None:
        return col

    if match.group(1) in legend:
        name = legend[match.group(1)]
    else:
        return col

    if match.group(2) is not None:
        unit = match.group(2)
        return f"{name} ({unit})"
    else:
        return col
