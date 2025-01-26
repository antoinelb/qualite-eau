from pathlib import Path

import httpx
import polars as pl
import pyproj

from src.utils.config import hash_config
from src.utils.print import done_print, load_print, load_progress

############
# external #
############


def read_weather_data(
    quality_data: pl.DataFrame,
    *,
    data_dir: str | Path,
    s3: tuple[str, dict[str, str]] | None = None,
    needed_features: list[str] = [
        "max_temperature",
        "min_temperature",
        "mean_temperature",
        "total_precipitation",
    ],
    max_missing: float = 0.2,
    lat_diff: float = 1,
    long_diff: float = 2,
) -> pl.DataFrame:
    if isinstance(data_dir, str):
        data_dir = Path(data_dir)

    hash_ = hash_config(
        {
            "needed_features": needed_features,
            "max_missing": max_missing,
            "lat_diff": lat_diff,
            "long_diff": long_diff,
        }
    )

    data_dir = data_dir / "weather"

    path = data_dir / f"weather_{hash_}.ipc"
    s3_path = f"data/weather_{hash_}.ipc"

    if path.exists():
        data = pl.read_ipc(path)

    elif s3 is not None:
        try:
            load_print("Reading data from s3...")
            data = pl.read_ipc(s3[0].format(s3_path), storage_options=s3[1])
        except TypeError:
            data = _read_data(
                quality_data,
                data_dir=data_dir,
                needed_features=needed_features,
                max_missing=max_missing,
                lat_diff=lat_diff,
                long_diff=long_diff,
            )
            load_print("Writing data to s3...")
            data.write_ipc(s3[0].format(s3_path), storage_options=s3[1])
        load_print("Writing data...")
        data.write_ipc(path)
        data.write_csv(path.parent / f"{path.stem}.csv")

    else:
        data = _read_data(
            quality_data,
            data_dir=data_dir,
            needed_features=needed_features,
            max_missing=max_missing,
            lat_diff=lat_diff,
            long_diff=long_diff,
        )
        load_print("Writing data...")
        data.write_ipc(path)
        data.write_csv(path.parent / f"{path.stem}.csv")

    done_print("Read weather data.")

    return data


############
# internal #
############


def _read_data(
    quality_data: pl.DataFrame,
    *,
    data_dir: Path,
    needed_features: list[str],
    max_missing: float,
    lat_diff: float,
    long_diff: float,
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
        quality_data["lat"].min() - lat_diff,  # type: ignore
        quality_data["lat"].max() + lat_diff,  # type: ignore
    )
    long_range = (
        quality_data["long"].min() - long_diff,  # type: ignore
        quality_data["long"].max() + long_diff,  # type: ignore
    )

    stations, hash_ = _get_stations(
        data_dir=data_dir,
        date_range=date_range,
        lat_range=lat_range,
        long_range=long_range,
    )
    data = _get_temporal_data(
        stations,
        date_range,
        data_dir=data_dir,
        prev_hash=hash_,
    )
    data = _select_stations(
        data,
        needed_features=needed_features,
        max_missing=max_missing,
    )
    return data


def _get_stations(
    *,
    data_dir: Path,
    date_range: tuple[str, str],
    lat_range: tuple[float, float],
    long_range: tuple[float, float],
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
        load_print("Reading stations...")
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
                pl.col("STN_ID").alias("station_id"),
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
) -> pl.DataFrame:
    path = data_dir / f"temporal_data_{prev_hash}.ipc"
    if path.exists():
        return pl.read_ipc(path)
    else:
        data = pl.concat(
            [
                _get_station_temporal_data(station, date_range)
                for station in load_progress(
                    stations["station_name"], "Reading station data..."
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
    null = stations.group_by("station_id").agg(pl.all().is_null().mean())
    return stations.join(
        null.filter(
            pl.all_horizontal(pl.col(needed_features) <= max_missing)
        ).select("station_id"),
        on="station_id",
    )
