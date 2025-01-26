import shutil
import sys
from typing import Any, Iterable

import tqdm


def load_print(
    text: str, symbol: str = "*", indent: int = 0, echo: bool = True
) -> None:
    symbol = f"\033[1m[{symbol}]\033[0m"
    if echo:
        print(
            f"\r{' ' * indent}{symbol} {text}".ljust(
                shutil.get_terminal_size().columns
            ),
            end="\r",
        )


def done_print(
    text: str, symbol: str = "+", indent: int = 0, echo: bool = True
) -> None:
    symbol = f"\033[1m\033[92m[{symbol}]\033[0m"
    if echo:
        print(
            f"\r{' ' * indent}{symbol} {text}".ljust(
                shutil.get_terminal_size().columns
            )
        )


def warn_print(
    text: str, symbol: str = "!", indent: int = 0, echo: bool = True
) -> None:
    symbol = f"\033[1m\033[91m[{symbol}]\033[0m"
    if echo:
        print(
            f"\r{' ' * indent}{symbol} {text}".ljust(
                shutil.get_terminal_size().columns
            )
        )


def load_progress(
    iter_: Iterable[Any],
    text: str,
    symbol: str = "*",
    echo: bool = True,
    *args: Any,
    **kwargs: Any,
) -> Iterable[Any]:
    if echo:
        return tqdm.tqdm(
            iter_,
            f"\r[{symbol}] {text}",
            *args,
            leave=False,
            position=0,
            file=sys.stdout,
            **kwargs,
        )
    else:
        return iter_


def format_number(n: float) -> str:
    return "{:,}".format(n).replace(",", " ")
