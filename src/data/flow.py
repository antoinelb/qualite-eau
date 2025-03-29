import urllib.request
import zipfile
from pathlib import Path

import geopandas as gpd
import polars as pl
import shapely

from src.utils.print import done_print, load_print, load_progress

############
# external #
############


def read_flow_data(
    quality_data: pl.DataFrame,
    *,
    data_dir: Path,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    data_dir = data_dir / "flow"
    data_dir.mkdir(exist_ok=True)

    path = data_dir / "flow.ipc"

    if path.exists():
        data = pl.read_ipc(path)
    else:
        data = _read_data(
            quality_data, data_dir=data_dir, echo=echo, echo_indent=echo_indent
        )
        load_print("Writing data...", echo=echo, indent=echo_indent)
        data.write_ipc(path)
        data.write_csv(path.parent / f"{path.stem}.csv")

    done_print("Read flow data.", echo=echo, indent=echo_indent)

    return data


############
# internal #
############


def _read_data(
    quality_data: pl.DataFrame,
    *,
    data_dir: Path,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    segments = _read_river_segments(
        data_dir, echo=echo, echo_indent=echo_indent
    )
    segments = _determine_needed_segment_ids(
        quality_data, segments, data_dir=data_dir
    )
    return _read_segments_data(
        segments, data_dir=data_dir, echo=echo, echo_indent=echo_indent
    ).drop("distance", "lat_troncon", "long_troncon")


def _read_river_segments(
    data_dir: Path, *, echo: bool = True, echo_indent: int = 0
) -> pl.DataFrame:
    url = "https://www.donneesquebec.ca/recherche/dataset/8bc217ff-d25d-4f55-a9a7-ada3df4b29a7/resource/f3264c11-1fc3-4748-a46b-ecbe61a19681/download/atlashydroclimatique_2022.zip"

    data_dir.mkdir(exist_ok=True)

    zip_file = data_dir / "segments.zip"
    if not zip_file.exists():
        load_print(
            "Downloading segments zip file...", echo=echo, indent=echo_indent
        )
        urllib.request.urlretrieve(url, zip_file)

    shp_path = data_dir / "AtlasHydroclimatique_2022.shp"
    if not shp_path.exists():
        load_print(
            "Extracting segments shp file...", echo=echo, indent=echo_indent
        )
        with zipfile.ZipFile(zip_file) as f:
            f.extractall(data_dir)

    load_print("Reading segments...", echo=echo, indent=echo_indent)
    geom_data = gpd.read_file(shp_path)
    data = pl.from_pandas(geom_data.drop(columns="geometry")).with_columns(
        pl.Series("geometry", geom_data["geometry"].tolist())
    )

    return data


def _determine_needed_segment_ids(
    quality_data: pl.DataFrame, segments: pl.DataFrame, *, data_dir: Path
) -> pl.DataFrame:
    path = data_dir / "filtered_segments.ipc"
    if path.exists():
        return pl.read_ipc(path)
    else:
        stations = quality_data.select("station_id", "lat", "long").unique()
        points = [
            (row["station_id"], shapely.Point(row["long"], row["lat"]))
            for row in stations.iter_rows(named=True)
        ]
        distances = pl.DataFrame(
            [
                {
                    "station_id": station,
                    "segment": row["TRONCON"],
                    "distance": row["geometry"].distance(point),
                }
                for station, point in load_progress(
                    points,
                    "Computing distances between river segments and stations...",
                )
                for row in segments.iter_rows(named=True)
            ]
        )
        distances = distances.group_by("station_id").agg(
            pl.all().sort_by("distance").first()
        )
        data = distances.join(
            segments.select(
                pl.col("TRONCON").alias("segment"),
                pl.col("SUPERFICIE").alias("superficie_bassin_versant"),
                pl.col("LATITUDE").alias("lat_troncon"),
                pl.col("LONGITUDE").alias("long_troncon"),
                pl.col("BVPRIMAIRE").alias("bassin_versant"),
            ),
            on="segment",
        )
        data.write_ipc(path)
        return data


def _read_segments_data(
    segments: pl.DataFrame,
    *,
    data_dir: Path,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    path = data_dir / "segments_data.ipc"
    if path.exists():
        return pl.read_ipc(path)
    else:
        segments_data_ = pl.concat(
            [
                _read_segment_data(segment)
                for segment in load_progress(
                    segments["segment"],
                    "Reading segments data...",
                    echo=echo,
                    indent=echo_indent,
                )
            ]
        )
        load_print("Writing segments data...", echo=echo, indent=echo_indent)
        data = segments.join(segments_data_, on="segment").rename(
            {"segment": "flow_id"}
        )
        data.write_ipc(path)
        return data


def _read_segment_data(segment: str) -> pl.DataFrame:
    try:
        return pl.read_csv(
            f"https://www.cehq.gouv.qc.ca/atlas-hydroclimatique/portrait/troncons/{segment}.csv",
            has_header=False,
            skip_rows=19,
            encoding="latin1",
            schema={
                "date": pl.Date,
                "25e_perc": pl.Float64,
                "50e_perc": pl.Float64,
                "75e_perc": pl.Float64,
            },
        ).with_columns(pl.lit(segment).alias("segment"))
    except urllib.request.HTTPError:
        return pl.DataFrame(
            schema={
                "date": pl.Date,
                "25e_perc": pl.Float64,
                "50e_perc": pl.Float64,
                "75e_perc": pl.Float64,
                "segment": pl.String,
            }
        )
