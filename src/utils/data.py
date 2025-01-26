import re
from pathlib import Path

import polars as pl

#########
# types #
#########

NumericType = [
    pl.Decimal,
    pl.Float32,
    pl.Float64,
    pl.Int8,
    pl.Int16,
    pl.Int32,
    pl.Int64,
    pl.Int128,
    pl.UInt8,
    pl.UInt16,
    pl.UInt32,
    pl.UInt64,
]

############
# external #
############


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


def show_missing(data: pl.DataFrame) -> None:
    missing = (
        data.select(pl.all().is_null().mean())
        .transpose(include_header=True, column_names=["p_null"])
        .with_columns((pl.col("p_null") * 100).round(2))
    )
    max_len = max(len(c) + len(f"{p:.2f}") for c, p in missing.iter_rows())
    for col, p_null in missing.iter_rows():
        print(
            "{} : {}{:.2f}%".format(
                col, " " * (max_len - len(col) - len(f"{p_null:.2f}")), p_null
            )
        )
