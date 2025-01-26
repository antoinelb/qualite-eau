import urllib.request
import warnings
import zipfile
from pathlib import Path

import geopandas as gpd
import polars as pl
import shapely

from src.utils.print import done_print, load_print, load_progress

warnings.filterwarnings(
    action="ignore", category=UserWarning, module=".*fsspec.*"
)

############
# external #
############


def read_flow_data(
    quality_data: pl.DataFrame,
    *,
    data_dir: Path | str,
    s3: tuple[str, dict[str, str]] | None = None,
) -> pl.DataFrame:
    if isinstance(data_dir, str):
        data_dir = Path(data_dir)

    data_dir = data_dir / "flow"

    path = data_dir / "flow.ipc"
    s3_path = "data/flow.ipc"

    if path.exists():
        data = pl.read_ipc(path)

    elif s3 is not None:
        try:
            load_print("Reading data from s3...")
            data = pl.read_ipc(s3[0].format(s3_path), storage_options=s3[1])
        except TypeError:
            data = _read_data(quality_data, data_dir=data_dir)
            load_print("Writing data to s3...")
            data.write_ipc(s3[0].format(s3_path), storage_options=s3[1])
        load_print("Writing data...")
        data.write_ipc(path)
        data.write_csv(path.parent / f"{path.stem}.csv")
    else:
        data = _read_data(quality_data, data_dir=data_dir)
        load_print("Writing data...")
        data.write_ipc(path)
        data.write_csv(path.parent / f"{path.stem}.csv")

    done_print("Read flow data.")

    return data


############
# internal #
############


def _read_data(quality_data: pl.DataFrame, *, data_dir: Path) -> pl.DataFrame:
    segments = _read_river_segments(data_dir)
    segments = _determine_needed_segment_ids(
        quality_data, segments, data_dir=data_dir
    )
    return _read_segments_data(segments, data_dir=data_dir)


def _read_river_segments(data_dir: Path) -> pl.DataFrame:
    url = "https://www.donneesquebec.ca/recherche/dataset/8bc217ff-d25d-4f55-a9a7-ada3df4b29a7/resource/f3264c11-1fc3-4748-a46b-ecbe61a19681/download/atlashydroclimatique_2022.zip"

    data_dir.mkdir(exist_ok=True)

    zip_file = data_dir / "segments.zip"
    if not zip_file.exists():
        load_print("Downloading segments zip file...")
        urllib.request.urlretrieve(url, zip_file)
        done_print("Downloaded segments zip file.")

    shp_path = data_dir / "AtlasHydroclimatique_2022.shp"
    if not shp_path.exists():
        load_print("Extracting segments shp file...")
        with zipfile.ZipFile(zip_file) as f:
            f.extractall(data_dir)
        done_print("Extracted segments shp file.")

    load_print("Reading segments...")
    geom_data = gpd.read_file(shp_path)
    data = pl.from_pandas(geom_data.drop(columns="geometry")).with_columns(
        pl.Series("geometry", geom_data["geometry"].tolist())
    )
    done_print("Read segments.")

    return data


def _determine_needed_segment_ids(
    quality_data: pl.DataFrame, segments: pl.DataFrame, *, data_dir: Path
) -> pl.DataFrame:
    path = data_dir / "filtered_segments.ipc"
    if path.exists():
        return pl.read_ipc(path)
    else:
        stations = quality_data.select("no_station", "lat", "long").unique()
        points = [
            (row["no_station"], shapely.Point(row["long"], row["lat"]))
            for row in stations.iter_rows(named=True)
        ]
        distances = pl.DataFrame(
            [
                {
                    "no_station": station,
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
        distances = distances.group_by("no_station").agg(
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
    segments: pl.DataFrame, *, data_dir: Path
) -> pl.DataFrame:
    path = data_dir / "segments_data.ipc"
    if path.exists():
        return pl.read_ipc(path)
    else:
        segments_data_ = pl.concat(
            [
                _read_segment_data(segment)
                for segment in load_progress(
                    segments["segment"], "Reading segments data..."
                )
            ]
        )
        load_print("Writing segments data...")
        data = segments.join(segments_data_, on="segment")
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
