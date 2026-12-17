from collections.abc import Iterable

from trfparse.layout import LIST_NUMBER, NUMBER_STEP, Column
from trfparse.model import TrfError


def cut(line: str, column: Column) -> str:
    """Return the stripped text of a column of a line."""
    return line[column.first - 1 : column.last].strip()


def body(line: str) -> str:
    """Return the free text that follows the tag."""
    return line[4:].strip()


def chunks(line: str, first_column: int, width: int, step: int) -> list[str]:
    """Split the repeated fields of a line into padded chunks."""
    starts = range(first_column - 1, len(line.rstrip()), step)
    return [line[start : start + width].ljust(width) for start in starts]


def numbers_from(line: str, first_column: int) -> list[int]:
    """Read the whitespace separated numbers that follow a fixed part of a line."""
    return [int(text) for text in line[first_column - 1 :].split()]


def optional_int(text: str) -> int | None:
    """Convert text to an int, treating blank as missing."""
    return int(text) if text else None


def optional_float(text: str) -> float | None:
    """Convert text to a float, treating blank as missing."""
    return float(text) if text else None


def left(column: Column, text: str) -> tuple[int, str]:
    """Place text at the start of a column, cutting it if it is too long."""
    return column.first, f"{text:<{column.width}.{column.width}}"


def right(column: Column, value: int | str | None) -> tuple[int, str]:
    """Place a value at the end of a column; None stays blank."""
    text = "" if value is None else str(value)
    if len(text) > column.width:
        msg = f"{text!r} does not fit into {column.width} columns"
        raise TrfError(msg)
    return column.first, f"{text:>{column.width}}"


def decimal(column: Column, value: float | None) -> tuple[int, str]:
    """Place a number with one decimal at the end of a column; None stays blank."""
    return right(column, None if value is None else f"{value:.1f}")


def number_list(first_column: int, numbers: Iterable[int]) -> list[tuple[int, str]]:
    """Place player or team numbers one after the other from the given column."""
    return [
        right(LIST_NUMBER.shifted(first_column - 1 + NUMBER_STEP * index), number)
        for index, number in enumerate(numbers)
    ]


def place(*fields: tuple[int, str]) -> str:
    """Build a line from (first column, text) pairs given in ascending order."""
    line = ""
    for first, text in fields:
        if len(line) >= first:
            msg = f"{text!r} overlaps the previous field at column {first}"
            raise TrfError(msg)
        line = line.ljust(first - 1) + text
    return line.rstrip()
