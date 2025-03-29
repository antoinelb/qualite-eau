import shutil
import sys
from typing import Any, Iterable

import tqdm


def load_print(
    text: str,
    symbol: str = "*",
    indent: int = 0,
    echo: bool = True,
    end: str = "\r",
) -> None:
    symbol = f"\033[1m[{symbol}]\033[0m"
    if echo:
        print(
            f"\r{' ' * indent}{symbol} {text}".ljust(
                shutil.get_terminal_size().columns
            ),
            end=end,
        )


def done_print(
    text: str,
    symbol: str = "+",
    indent: int = 0,
    echo: bool = True,
    overwrite_n_extra_lines: int = 0,
) -> None:
    symbol = f"\033[1m\033[92m[{symbol}]\033[0m"
    if echo:
        if overwrite_n_extra_lines:
            cursor_up(overwrite_n_extra_lines + 1)
            for _ in range(overwrite_n_extra_lines):
                print(" ".ljust(shutil.get_terminal_size().columns))
            cursor_up(overwrite_n_extra_lines + 1)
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
    indent: int = 0,
    echo: bool = True,
    *args: Any,
    **kwargs: Any,
) -> Iterable[Any]:
    if echo:
        return tqdm.tqdm(
            iter_,
            f"{' ' * indent}[{symbol}] {text}",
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


def cursor_up(n: int) -> None:
    print(f"\x1b[{n}A")
