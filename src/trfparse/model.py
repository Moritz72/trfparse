from dataclasses import dataclass, field
from enum import StrEnum


class TrfError(ValueError):
    """Raised when a file cannot be parsed or a tournament cannot be written."""


class ConsistencyError(TrfError):
    """Raised when the players and results of a tournament contradict each other."""


class Color(StrEnum):
    """Colour of the pieces a player has in a game."""

    WHITE = "w"
    BLACK = "b"


class Result(StrEnum):
    """Outcome of a round for a player, using the TRF result codes."""

    WIN = "1"
    DRAW = "="
    LOSS = "0"
    FORFEIT_WIN = "+"
    FORFEIT_LOSS = "-"
    UNRATED_WIN = "W"
    UNRATED_DRAW = "D"
    UNRATED_LOSS = "L"
    HALF_POINT_BYE = "H"
    FULL_POINT_BYE = "F"
    PAIRING_ALLOCATED_BYE = "U"
    ZERO_POINT_BYE = "Z"


@dataclass(frozen=True, slots=True)
class RoundResult:
    """One round of a player; an opponent of 0 means there is none (e.g. a bye)."""

    opponent: int = 0
    color: Color | None = None
    result: Result | None = None


@dataclass(slots=True)
class Player:
    """A participant, identified by the starting rank number."""

    number: int
    name: str
    sex: str = ""
    title: str = ""
    rating: int | None = None
    federation: str = ""
    fide_id: int | None = None
    birth_date: str = ""
    points: float = 0.0
    rank: int | None = None
    rounds: list[RoundResult] = field(default_factory=list)


@dataclass(slots=True)
class Team:
    """A team with its players listed in registration order."""

    number: int
    name: str
    players: list[int] = field(default_factory=list)
    nickname: str = ""
    strength: int | None = None
    match_points: float | None = None
    game_points: float | None = None
    rank: int | None = None


@dataclass(frozen=True, slots=True)
class Acceleration:
    """Fictitious points given to a player or team for one round."""

    number: int
    round_number: int
    points: float


@dataclass(frozen=True, slots=True)
class ForbiddenGroup:
    """Players or teams that must not meet each other."""

    numbers: tuple[int, ...]
    first_round: int | None = None
    last_round: int | None = None


@dataclass(frozen=True, slots=True)
class Bye:
    """A bye of a player or team for one round, or a known absence (zero points)."""

    number: int
    round_number: int
    result: Result = Result.ZERO_POINT_BYE


@dataclass(slots=True)
class Tournament:
    """A tournament, independent of the file format."""

    name: str = ""
    city: str = ""
    federation: str = ""
    start_date: str = ""
    end_date: str = ""
    player_count: int | None = None
    rated_player_count: int | None = None
    team_count: int | None = None
    tournament_type: str = ""
    chief_arbiter: str = ""
    deputy_arbiters: list[str] = field(default_factory=list)
    time_control: str = ""
    round_dates: list[str] = field(default_factory=list)
    rounds: int | None = None
    initial_color: Color | None = None
    pairing_controller: str = ""
    encoded_tournament_type: str = ""
    tie_breaks: str = ""
    standings_tie_breaks: str = ""
    encoded_time_control: str = ""
    board_colors: str = ""
    # Only explicit deviations from the standard 1/0.5/0 system, keyed by XXS code
    scoring: dict[str, float] = field(default_factory=dict)
    players: list[Player] = field(default_factory=list)
    teams: list[Team] = field(default_factory=list)
    accelerations: list[Acceleration] = field(default_factory=list)
    forbidden_groups: list[ForbiddenGroup] = field(default_factory=list)
    byes: list[Bye] = field(default_factory=list)
    # Only written by TRF(x)
    use_ranking_id: bool = False
