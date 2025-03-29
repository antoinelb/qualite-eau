from pathlib import Path

import httpx
import polars as pl
import pydantic
import pyproj
import ruamel.yaml

from src import utils
from src.utils.config import hash_config
from src.utils.print import done_print, load_print, load_progress

#########
# types #
#########


class Config(pydantic.BaseModel):
    needed_features: list[str] = [
        "max_temperature",
        "min_temperature",
        "mean_temperature",
        "total_precipitation",
    ]
    max_missing: float = 0.2
    lat_diff: float = 1
    long_diff: float = 2
    max_distance: int = 50
    hash: str = ""

    _hash_config = utils.validators.hash_config()


############
# external #
############


def add_comments(config: Config) -> ruamel.yaml.CommentedMap:
    config_ = ruamel.yaml.CommentedMap(config.model_dump())
    config_.yaml_add_eol_comment(
        "features needed under a certain missing threshold for the weather station to be considered",
        "needed_features",
    )
    config_.yaml_add_eol_comment(
        "maximum missing threshold for needed features for the weather station to be considered",
        "max_missing",
    )
    config_.yaml_add_eol_comment(
        "added latitude on each side of Quebec to consider weather stations",
        "lat_diff",
    )
    config_.yaml_add_eol_comment(
        "added longitude on each side of Quebec to consider weather stations",
        "long_diff",
    )
    config_.yaml_add_eol_comment(
        "maximum distance from a quality station for the weather station to be considered",
        "max_distance",
    )
    config_.yaml_add_eol_comment(
        "hash of the config (automatically modified)", "hash"
    )
    return config_


def read_weather_data(
    config: Config,
    quality_data: pl.DataFrame,
    *,
    data_dir: Path,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    data_dir = data_dir / "weather"
    data_dir.mkdir(exist_ok=True)

    path = data_dir / f"weather_{config.hash}.ipc"

    if path.exists():
        data = pl.read_ipc(path)
    else:
        data = _read_data(
            config,
            quality_data,
            data_dir=data_dir,
            echo=echo,
            echo_indent=echo_indent,
        )
        load_print("Writing data...", echo=echo, indent=echo_indent)
        data.write_ipc(path)
        data.write_csv(path.parent / f"{path.stem}.csv")

    done_print("Read weather data.", echo=echo, indent=echo_indent)

    return data


############
# internal #
############


def _read_data(
    config: Config,
    quality_data: pl.DataFrame,
    *,
    data_dir: Path,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    date_range = (
        (
            quality_data.select(pl.col("date").dt.offset_by("-30d"))["date"]
            .min()
            .strftime("%Y-%m-%d 00:00:00")  # type: ignore
        ),
        (
            quality_data["date"]
            .max()
            .strftime("%Y-%m-%d 00:00:00")  # type: ignore
        ),
    )
    lat_range = (
        quality_data["lat"].min() - config.lat_diff,  # type: ignore
        quality_data["lat"].max() + config.lat_diff,  # type: ignore
    )
    long_range = (
        quality_data["long"].min() - config.long_diff,  # type: ignore
        quality_data["long"].max() + config.long_diff,  # type: ignore
    )

    stations, hash_ = _get_stations(
        data_dir=data_dir,
        date_range=date_range,
        lat_range=lat_range,
        long_range=long_range,
        echo=echo,
        echo_indent=echo_indent,
    )
    data = _get_temporal_data(
        stations,
        date_range,
        data_dir=data_dir,
        prev_hash=hash_,
        echo=echo,
        echo_indent=echo_indent,
    )
    data = _select_stations(
        data,
        needed_features=config.needed_features,
        max_missing=config.max_missing,
    )
    data = _aggregate_data(
        quality_data,
        data,
        max_distance=config.max_distance,
        echo=echo,
        echo_indent=echo_indent,
    )
    return data


def _get_stations(
    *,
    data_dir: Path,
    date_range: tuple[str, str],
    lat_range: tuple[float, float],
    long_range: tuple[float, float],
    echo: bool = True,
    echo_indent: int = 0,
) -> tuple[pl.DataFrame, str]:
    hash_ = hash_config(
        {
            "date_range": date_range,
            "lat_range": lat_range,
            "long_range": long_range,
        }
    )
    path = data_dir / f"stations_{hash_}.ipc"

    if path.exists():
        return pl.read_ipc(path), hash_
    else:
        load_print("Reading stations...", echo=echo, indent=echo_indent)
        url = "https://api.weather.gc.ca/collections/climate-stations/items?f=json&lang=en-CA&limit=10000&additionalProp1=%7B%7D&skipGeometry=false&offset=0"
        resp = httpx.get(url)
        data = (
            pl.DataFrame(
                [row["properties"] for row in resp.json()["features"]]
            )
            .filter(
                (pl.col("DLY_FIRST_DATE") <= date_range[0])
                & (pl.col("DLY_LAST_DATE") >= date_range[1])
            )
            .select(
                pl.col("STN_ID").alias("weather_id"),
                pl.col("STATION_NAME").alias("station_name"),
                pl.col("LATITUDE").alias("lat") / 10**7,
                pl.col("LONGITUDE").alias("long") / 10**7,
            )
            .filter(
                (pl.col("lat").is_between(*lat_range))
                & (pl.col("long").is_between(*long_range))
            )
        )
        data.write_ipc(path)
        return data, hash_


def _get_temporal_data(
    stations: pl.DataFrame,
    date_range: tuple[str, str],
    *,
    data_dir: Path,
    prev_hash: str,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    path = data_dir / f"temporal_data_{prev_hash}.ipc"
    if path.exists():
        return pl.read_ipc(path)
    else:
        data = pl.concat(
            [
                _get_station_temporal_data(station, date_range)
                for station in load_progress(
                    stations["station_name"],
                    "Reading station data...",
                    echo=echo,
                    indent=echo_indent,
                )
            ]
        )
        data = data.join(stations, on="station_name")
        data.write_ipc(path)
        return data


def _get_station_temporal_data(
    station: int, date_range: tuple[str, str]
) -> pl.DataFrame:
    date_range_ = "{}/{}".format(
        "T".join(date_range[0].split(" ")) + "Z",
        "T".join(date_range[1].split(" ")) + "Z",
    )
    url = "https://api.weather.gc.ca/collections/climate-daily/items?f=json&lang=en-CA&limit=10000&properties=LOCAL_DATE,MAX_REL_HUMIDITY,MAX_TEMPERATURE,MEAN_TEMPERATURE,MIN_REL_HUMIDITY,MIN_TEMPERATURE,SNOW_ON_GROUND,SPEED_MAX_GUST,TOTAL_PRECIPITATION,TOTAL_RAIN,TOTAL_SNOW,STATION_NAME&additionalProp1=%7B%7D&skipGeometry=true&offset=0&datetime={}&STATION_NAME={}".format(
        date_range_.replace(":", "%3A").replace("/", "%2F"),
        str(station).replace(" ", "%20"),
    )
    resp = httpx.get(url, timeout=120)
    data = pl.DataFrame(
        [row["properties"] for row in resp.json()["features"]],
        schema={
            "STATION_NAME": pl.String,
            "LOCAL_DATE": pl.String,
            "MAX_REL_HUMIDITY": pl.Float64,
            "MIN_REL_HUMIDITY": pl.Float64,
            "MAX_TEMPERATURE": pl.Float64,
            "MIN_TEMPERATURE": pl.Float64,
            "MEAN_TEMPERATURE": pl.Float64,
            "SNOW_ON_GROUND": pl.Float64,
            "SPEED_MAX_GUST": pl.Float64,
            "TOTAL_SNOW": pl.Float64,
            "TOTAL_PRECIPITATION": pl.Float64,
            "TOTAL_RAIN": pl.Float64,
        },
    ).with_columns(
        pl.col("LOCAL_DATE").str.strptime(pl.Date, "%Y-%m-%d %H:%M:%S"),
    )
    data.columns = [c.lower() for c in data.columns]
    return data


def _select_stations(
    stations: pl.DataFrame, *, needed_features: list[str], max_missing: float
) -> pl.DataFrame:
    null = stations.group_by("weather_id").agg(pl.all().is_null().mean())
    return stations.join(
        null.filter(
            pl.all_horizontal(pl.col(needed_features) <= max_missing)
        ).select("weather_id"),
        on="weather_id",
    )


def _aggregate_data(
    quality_data: pl.DataFrame,
    weather_data: pl.DataFrame,
    *,
    max_distance: int,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    load_print("Aggregating data...", echo=echo, indent=echo_indent)
    quality = quality_data.select("station_id", "lat", "long").unique()
    weather = weather_data.select("weather_id", "lat", "long").unique()

    geod = pyproj.Geod(ellps="WGS84")
    distances = pl.DataFrame(
        [
            {
                "station_id": quality_row["station_id"],
                "weather_id": weather_row["weather_id"],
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

    distances = (
        distances.join(
            distances.group_by("station_id")
            .agg(pl.col("distance").min())
            .filter(pl.col("distance") <= max_distance * 1000)
            .select("station_id"),
            on="station_id",
        )
        .sort("station_id", "distance")
        .group_by("station_id")
        .head(3)
    )

    weather_data = (
        weather_data.drop("lat", "long")
        .rename({"local_date": "date"})
        .join(distances, on="weather_id")
        .group_by("station_id", "date")
        .agg(
            (
                pl.exclude(
                    "station_id",
                    "weather_id",
                    "date",
                    "distance",
                    "station_name",
                )
                / pl.col("distance")
            ).sum()
            / (1 / pl.col("distance")).sum()
        )
    )

    return weather_data
