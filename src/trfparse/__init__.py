from pathlib import Path

from trfparse.model import (
    Acceleration,
    Bye,
    Color,
    ConsistencyError,
    ForbiddenGroup,
    Player,
    Result,
    RoundResult,
    Team,
    Tournament,
    TrfError,
)
from trfparse.reader import loads
from trfparse.validation import validate
from trfparse.writer import Format, dumps

__all__ = [
    "Acceleration",
    "Bye",
    "Color",
    "ConsistencyError",
    "ForbiddenGroup",
    "Format",
    "Player",
    "Result",
    "RoundResult",
    "Team",
    "Tournament",
    "TrfError",
    "dump",
    "dumps",
    "load",
    "loads",
    "validate",
]


def load(path: Path) -> Tournament:
    """Read a TRF(x) or TRF26 file."""
    return loads(path.read_text(encoding="utf-8-sig"))


def dump(
    tournament: Tournament, path: Path, file_format: Format = Format.TRF26
) -> None:
    """Write a tournament to a file in the given format."""
    path.write_bytes(dumps(tournament, file_format).encode())
