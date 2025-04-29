import logging
import urllib.request
import zipfile
from pathlib import Path

import polars as pl

from src.utils.data import NumericType
from src.utils.print import done_print, load_print, load_progress

logging.getLogger("fastexcel.types.dtype").setLevel(logging.ERROR)

############
# external #
############


def read_quality_data(
    *,
    data_dir: Path,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    """
    Read water quality data from source or cache.
    
    Parameters
    ----------
    data_dir : Path
        Directory to store the data
    echo : bool, default=True
        Whether to print progress messages
    echo_indent : int, default=0
        Indentation level for progress messages
        
    Returns
    -------
    pl.DataFrame
        Water quality data DataFrame
    """
    data_dir = data_dir / "quality"
    data_dir.mkdir(exist_ok=True)

    path = data_dir / "quality.ipc"

    if path.exists():
        data = pl.read_ipc(path)

    else:
        data = _read_data(
            data_dir=data_dir, echo=echo, echo_indent=echo_indent
        )
        load_print("Writing data...", echo=echo, indent=echo_indent)
        data.write_ipc(path)
        data.write_csv(path.parent / f"{path.stem}.csv")

    done_print("Read quality data.", echo=echo, indent=echo_indent)

    return data


############
# internal #
############


def _read_data(
    *,
    data_dir: Path,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    """
    Read and process water quality data from source files.
    
    Parameters
    ----------
    data_dir : Path
        Directory to store the data
    echo : bool, default=True
        Whether to print progress messages
    echo_indent : int, default=0
        Indentation level for progress messages
        
    Returns
    -------
    pl.DataFrame
        Processed water quality data
    """
    stationary_data = _read_stationary_data(
        data_dir=data_dir, echo=echo, echo_indent=echo_indent
    )
    _download_temporal_data_files(
        stationary_data, data_dir=data_dir, echo=echo, echo_indent=echo_indent
    )
    temporal_data = _read_temporal_data_files(
        data_dir=data_dir, echo=echo, echo_indent=echo_indent
    )
    data = _join_data(
        stationary_data, temporal_data, echo=echo, echo_indent=echo_indent
    )
    data = _select_columns(data)
    data = _clean_data(data)
    return data


def _read_stationary_data(
    *,
    data_dir: Path,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    """
    Read stationary data about sampling stations.
    
    Downloads and processes station metadata information.
    
    Parameters
    ----------
    data_dir : Path
        Directory to store the data
    echo : bool, default=True
        Whether to print progress messages
    echo_indent : int, default=0
        Indentation level for progress messages
        
    Returns
    -------
    pl.DataFrame
        DataFrame containing station metadata
    """
    url = "https://www.donneesquebec.ca/recherche/dataset/bf2ca474-b331-4d35-ad09-351ca8f89b27/resource/7e0dfa92-7480-425a-8dab-5eb52a4d9b94/download/physicochimie_bacteriologie_csv.zip"

    data_dir.mkdir(exist_ok=True)

    zip_file = data_dir / "stations.zip"
    if not zip_file.exists():
        load_print(
            "Downloading station zip file...", echo=echo, indent=echo_indent
        )
        urllib.request.urlretrieve(url, zip_file)

    stations_csv = "physico_bacterio_p.csv"
    if not (data_dir / stations_csv).exists():
        load_print(
            "Extracting stations csv file...", echo=echo, indent=echo_indent
        )
        with zipfile.ZipFile(zip_file) as f:
            f.extract(stations_csv, data_dir)

    stations_path = data_dir / "stationary_data.ipc"
    if stations_path.exists():
        stations = pl.read_ipc(stations_path)
    else:
        stations = pl.read_csv(
            data_dir / stations_csv, separator=";", infer_schema_length=100_000
        )
        stations.columns = [col.lower() for col in stations.columns]
        stations = stations.with_columns(
            pl.col("data_deb").str.to_date().dt.year().alias("année_deb"),
            pl.col("data_fin").str.to_date().dt.year().alias("année_fin"),
        )
        stations.write_ipc(stations_path)

    return stations


def _download_temporal_data_files(
    stationary_data: pl.DataFrame,
    *,
    data_dir: Path,
    echo: bool = True,
    echo_indent: int = 0,
) -> None:
    """
    Downloads the excel files containing the temporal data for each station
    and period available in the stationary data.

    Parameters
    ----------
    stationary_data : pl.DataFrame
        Data containing the `url_zgiesl` column with the url for the
        corresponding temporal data for that station and time period
    data_dir : Path
        Folder where to save the data
    """
    data_dir = data_dir / "temporal_data"
    data_dir.mkdir(exist_ok=True)

    urls = (
        stationary_data.select(
            pl.when(~pl.col("url_zgiesl").is_null())
            .then(pl.col("url_zgiesl"))
            .otherwise("url_zgiebv")
            .alias("url")
        )["url"]
        .unique()
        .drop_nulls()
    )

    for url in load_progress(
        urls, "Downloading excel files...", echo=echo, indent=echo_indent
    ):
        if not (data_dir / url.split("/")[-1]).exists():
            urllib.request.urlretrieve(url, data_dir / url.split("/")[-1])


def _read_temporal_data_files(
    *, data_dir: Path, echo: bool = True, echo_indent: int = 0
) -> pl.DataFrame:
    """
    Read temporal water quality data from Excel files.
    
    Parameters
    ----------
    data_dir : Path
        Directory containing the temporal data files
    echo : bool, default=True
        Whether to print progress messages
    echo_indent : int, default=0
        Indentation level for progress messages
        
    Returns
    -------
    pl.DataFrame
        Combined temporal water quality data
    """
    path = data_dir / "temporal_data.ipc"
    if path.exists():
        data = pl.read_ipc(path)
    else:
        data = pl.concat(
            [
                _read_temporal_data(file)
                for file in load_progress(
                    list(data_dir.glob("temporal_data/*.xlsx")),
                    "Reading temporal data files...",
                    echo=echo,
                    indent=echo_indent,
                )
            ],
            how="diagonal_relaxed",
        )
        load_print("Caching temporal data...", echo=echo, indent=echo_indent)
        data.write_ipc(path)

    return data


def _read_temporal_data(path: Path) -> pl.DataFrame:
    """
    Read temporal water quality data from a single Excel file.
    
    Parameters
    ----------
    path : Path
        Path to the Excel file
        
    Returns
    -------
    pl.DataFrame
        Temporal water quality data from the file
    """
    *name_, years = path.stem.split("_")
    name = " ".join(name_)
    year_start = int(years.split("-")[0])
    year_end = int(years.split("-")[1])
    data = pl.read_excel(
        path,
        sheet_name="Données transposées",
        read_options={"dtype_coercion": "strict"},
    )
    data.columns = [col.lower().replace("°", "o") for col in data.columns]
    data = data.with_columns(
        pl.lit(name).alias("zgiesl"),
        pl.lit(year_start).alias("année_deb"),
        pl.lit(year_end).alias("année_fin"),
    )
    return data


def _join_data(
    stationary_data: pl.DataFrame,
    temporal_data: pl.DataFrame,
    *,
    echo: bool = True,
    echo_indent: int = 0,
) -> pl.DataFrame:
    """
    Joins the temporal data to the stationary one.

    Parameters
    ----------
    stationary_data : pl.DataFrame
        Stationary data
    temporal_data : pl.DataFrame
        Temporal data

    Returns
    -------
    pl.DataFrame
        Joined data
    """
    load_print("Joining data...", echo=echo, indent=echo_indent)
    data = (
        stationary_data.join(
            temporal_data.drop("zgiesl"),
            left_on=["no_station", "année_deb", "année_fin"],
            right_on=["no station", "année_deb", "année_fin"],
        )
        .with_columns(
            pl.col("data_deb").str.to_date(),
            pl.col("data_fin").str.to_date(),
            pl.col("stat_deb").str.to_date(),
            pl.col("stat_fin").str.to_date(),
        )
        .sort("no_station", "date")
    )
    return data


def _select_columns(data: pl.DataFrame) -> pl.DataFrame:
    """
    Select and rename relevant columns from the water quality data.
    
    Parameters
    ----------
    data : pl.DataFrame
        Raw water quality data
        
    Returns
    -------
    pl.DataFrame
        DataFrame with selected and renamed columns
    """
    return data.select(
        pl.col("no_station").alias("station_id"),
        "lat",
        "long",
        "date",
        "ca (mg/l)",
        "cf (ufc/100 ml)",
        "chl-aa (µg/l)",
        "cod (mg/l)",
        "cond (µs/cm)",
        "dur (mg/l)",
        "nh3 (mg n/l)",
        "nox (mg n/l)",
        "ntot (mg n/l)",
        "od (mg/l)",
        "odsat (%)",
        "p-t-per (mg/l)",
        "ph (ph)",
        "ss (mg/l)",
        "temp (oc)",
        "turb (utn)",
    ).with_columns(
        pl.exclude("station_id", "lat", "long", "date").cast(pl.Float64)
    )


def _clean_data(data: pl.DataFrame) -> pl.DataFrame:
    """
    Clean water quality data by aggregating multiple measurements per station/date.
    
    Parameters
    ----------
    data : pl.DataFrame
        Water quality data with potentially multiple measurements
        
    Returns
    -------
    pl.DataFrame
        Cleaned data with one row per station/date
    """
    return data.group_by("station_id", "date").agg(
        pl.col(NumericType).mean(), pl.col(pl.String).first()
    )
