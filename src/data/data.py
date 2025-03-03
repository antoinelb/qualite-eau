from pathlib import Path
from typing import TypedDict, cast

import plotly.graph_objects as go
import polars as pl
import pyproj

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


def read_data(*, data_dir: Path | str, max_distance: int = 50) -> Data:
    if isinstance(data_dir, str):
        data_dir = Path(data_dir)

    quality_data = read_quality_data(data_dir=data_dir)
    flow_data = read_flow_data(quality_data, data_dir=data_dir)
    weather_data = read_weather_data(quality_data, data_dir=data_dir)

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
