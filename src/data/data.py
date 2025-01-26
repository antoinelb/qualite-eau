import uuid
from pathlib import Path
from typing import TypedDict, cast

import boto3
import plotly.graph_objects as go
import polars as pl
import pyproj

from src import utils

from .flow import read_flow_data
from .quality import read_quality_data
from .weather import read_weather_data

#########
# types #
#########


class Data(TypedDict):
    quality: pl.DataFrame
    flow: pl.DataFrame
    weather: pl.DataFrame


############
# external #
############


def read_data(
    *, data_dir: Path | str, max_distance: int = 50, use_s3: bool = True
) -> Data:
    if isinstance(data_dir, str):
        data_dir = Path(data_dir)

    if use_s3 and utils.paths.check_internet_connection():
        try:
            s3 = _get_s3_bucket()
        except FileNotFoundError:
            s3 = None
    else:
        s3 = None

    quality_data = read_quality_data(data_dir=data_dir, s3=s3)
    flow_data = read_flow_data(quality_data, data_dir=data_dir, s3=s3)
    weather_data = read_weather_data(quality_data, data_dir=data_dir, s3=s3)

    data = cast(
        Data,
        {
            "quality": quality_data,
            "flow": flow_data,
            "weather": weather_data,
        },
    )
    data = _select_stations(data, max_distance=max_distance)

    return data


def plot_stations(data: pl.DataFrame | Data) -> go.Figure:
    if isinstance(data, pl.DataFrame):
        return go.Figure(
            go.Scattermap(
                lat=data["lat"],
                lon=data["long"],
                mode="markers",
                marker=go.scattermap.Marker(
                    size=5,
                    color="blue",
                ),
            ),
            {
                "title": {
                    "text": f"Stations (n = {data.shape[0]})",
                    "x": 0.5,
                    "yanchor": "top",
                },
                "hovermode": "closest",
                "template": "plotly_dark",
                "height": 500,
                "map": {
                    "bearing": 0,
                    "center": go.layout.map.Center(
                        lat=47,
                        lon=-71,
                    ),
                    "pitch": 0,
                    "zoom": 4,
                    "style": "dark",
                },
            },
        )
    else:
        quality = data["quality"].select("no_station", "lat", "long").unique()
        weather = data["weather"].select("station_id", "lat", "long").unique()
        return go.Figure(
            [
                go.Scattermap(
                    lat=quality["lat"],
                    lon=quality["long"],
                    mode="markers",
                    marker=go.scattermap.Marker(
                        size=5,
                        color="blue",
                    ),
                    name=f"Stations de qualité (n={quality.shape[0]})",
                ),
                go.Scattermap(
                    lat=weather["lat"],
                    lon=weather["long"],
                    mode="markers",
                    marker=go.scattermap.Marker(
                        size=5,
                        color="orange",
                    ),
                    name=f"Stations de météo (n={weather.shape[0]})",
                ),
            ],
            {
                "hovermode": "closest",
                "template": "plotly_dark",
                "height": 500,
                "map": {
                    "bearing": 0,
                    "center": go.layout.map.Center(
                        lat=47,
                        lon=-71,
                    ),
                    "pitch": 0,
                    "zoom": 4,
                    "style": "dark",
                },
            },
        )


############
# internal #
############


def _get_s3_bucket() -> tuple[str, dict[str, str]]:
    credentials = _get_s3_credentials()
    session = boto3.Session(
        aws_access_key_id=credentials["aws_access_key_id"],
        aws_secret_access_key=credentials["aws_secret_access_key"],
    )
    s3 = session.client("s3", endpoint_url="https://s3.valeria.science")

    try:
        bucket = next(
            bucket for bucket in s3.list_buckets()["Buckets"] if bucket
        )
    except StopIteration:
        name = f"qualite-eau-{uuid.uuid4()}"
        bucket = s3.create_bucket(Bucket=name)

    path = f"s3://{bucket['Name']}/{{}}"  # type: ignore

    return path, credentials


def _get_s3_credentials() -> dict[str, str]:
    env_file = utils.paths.root_dir / ".env"
    if not env_file.exists():
        raise FileNotFoundError(
            "Un fichier .env doit exister à la racine du dossier avec les "
            + "variables AWS_SERVER_PUBLIC_KEY et AWS_SERVER_SECRET_KEY."
        )
    with open(env_file) as f:
        config = {
            line.split("=")[0].strip(): line.split("=")[1].strip()
            for line in f
        }
    try:
        return {
            "aws_access_key_id": config["AWS_SERVER_PUBLIC_KEY"],
            "aws_secret_access_key": config["AWS_SERVER_SECRET_KEY"],
            "aws_endpoint_url": "https://s3.valeria.science",
        }
    except KeyError:
        raise FileNotFoundError(
            "Un fichier .env doit exister à la racine du dossier avec les "
            + "variables AWS_SERVER_PUBLIC_KEY et AWS_SERVER_SECRET_KEY."
        )


def _select_stations(data: Data, *, max_distance: int) -> Data:
    quality = data["quality"].select("no_station", "lat", "long").unique()
    weather = data["weather"].select("station_id", "lat", "long").unique()

    geod = pyproj.Geod(ellps="WGS84")
    distances = pl.DataFrame(
        [
            {
                "no_station": quality_row["no_station"],
                "station_id": weather_row["station_id"],
                "distance": geod.inv(
                    quality_row["long"],
                    quality_row["lat"],
                    weather_row["long"],
                    weather_row["lat"],
                )[2],
            }
            for quality_row in quality.iter_rows(named=True)
            for weather_row in weather.iter_rows(named=True)
        ]
    )

    quality = (
        distances.group_by("no_station")
        .agg(pl.col("distance").min())
        .filter(pl.col("distance") <= max_distance * 1000)
    )
    weather = (
        distances.group_by("station_id")
        .agg(pl.col("distance").min())
        .filter(pl.col("distance") <= max_distance * 1000)
    )

    return {
        "quality": data["quality"].join(
            quality.select("no_station"), on="no_station"
        ),
        "flow": data["flow"].join(
            quality.select("no_station"), on="no_station"
        ),
        "weather": data["weather"].join(
            weather.select("station_id"), on="station_id"
        ),
    }
