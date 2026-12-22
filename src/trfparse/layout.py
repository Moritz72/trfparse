from typing import NamedTuple, Self

from trfparse.model import Result


class Column(NamedTuple):
    """First and last column (1-based, inclusive) of a field."""

    first: int
    last: int

    @property
    def width(self) -> int:
        """Return the number of characters of the field."""
        return self.last - self.first + 1

    def shifted(self, by: int) -> Self:
        """Return the same field moved by the given number of columns."""
        return type(self)(self.first + by, self.last + by)


# Tag to attribute for records that hold a single piece of free text
TEXT_FIELDS = {
    "012": "name",
    "022": "city",
    "032": "federation",
    "042": "start_date",
    "052": "end_date",
    "092": "tournament_type",
    "102": "chief_arbiter",
    "122": "time_control",
    "182": "pairing_controller",
    "192": "encoded_tournament_type",
    "202": "tie_breaks",
    "212": "standings_tie_breaks",
    "222": "encoded_time_control",
    "352": "board_colors",
}
COUNT_FIELDS = {
    "062": "player_count",
    "072": "rated_player_count",
    "082": "team_count",
}

# TRF26 scoring symbols (record 162) expressed as the finer TRF(x) XXS codes
SCORING_GROUPS = {
    "W": ("WW", "BW", "FW", "FPB"),
    "D": ("WD", "BD", "HPB"),
    "L": ("WL", "BL"),
    "A": ("ZPB", "FL"),
    "P": ("PAB",),
    "X": (),
}
# XXS shortcuts; unlike in TRF26, L also covers the zero-point bye and the forfeit loss
XXS_SHORTCUTS = {
    "W": SCORING_GROUPS["W"],
    "D": SCORING_GROUPS["D"],
    "L": ("WL", "BL", "ZPB", "FL"),
}
DEFAULT_POINTS = {
    "WW": 1.0,
    "BW": 1.0,
    "FW": 1.0,
    "FPB": 1.0,
    "WD": 0.5,
    "BD": 0.5,
    "HPB": 0.5,
    "WL": 0.0,
    "BL": 0.0,
    "ZPB": 0.0,
    "FL": 0.0,
    "PAB": 1.0,
}

# Byes that the 240 record can express
REQUESTED_BYES = (Result.FULL_POINT_BYE, Result.HALF_POINT_BYE, Result.ZERO_POINT_BYE)

TAG = Column(1, 3)

PLAYER_NUMBER = Column(5, 8)
PLAYER_SEX = Column(10, 10)
PLAYER_TITLE = Column(11, 13)
PLAYER_NAME = Column(15, 47)
PLAYER_RATING = Column(49, 52)
PLAYER_FEDERATION = Column(54, 56)
PLAYER_FIDE_ID = Column(58, 68)
PLAYER_BIRTH_DATE = Column(70, 79)
PLAYER_POINTS = Column(81, 84)
PLAYER_RANK = Column(86, 89)

# Rounds repeat every ROUND_STEP columns from FIRST_ROUND_COLUMN
# The columns below are relative to a round
FIRST_ROUND_COLUMN = 92
ROUND_STEP = 10
ROUND_OPPONENT = Column(1, 4)
ROUND_COLOR = Column(6, 6)
ROUND_RESULT = Column(8, 8)
ROUND_WIDTH = ROUND_RESULT.last
ROUND_DATE = Column(FIRST_ROUND_COLUMN, FIRST_ROUND_COLUMN + ROUND_WIDTH - 1)

TEAM_NAME_013 = Column(5, 36)
TEAM_PLAYERS_013 = 37
TEAM_NUMBER = Column(5, 7)
TEAM_NAME = Column(9, 40)
TEAM_NICKNAME = Column(42, 46)
TEAM_STRENGTH = Column(48, 53)
TEAM_MATCH_POINTS = Column(55, 60)
TEAM_GAME_POINTS = Column(62, 67)
TEAM_RANK = Column(69, 71)
TEAM_PLAYERS = 74

# Lists of player or team numbers repeat every NUMBER_STEP columns
# The first column is relative to the list
LIST_NUMBER = Column(1, 4)
NUMBER_STEP = 5

ACCELERATION_POINTS = Column(10, 13)
ACCELERATION_FIRST_ROUND = Column(15, 17)
ACCELERATION_LAST_ROUND = Column(19, 21)
ACCELERATION_FIRST_NUMBER = Column(23, 26)
ACCELERATION_LAST_NUMBER = Column(28, 31)

# XXA lists the points of the rounds every NUMBER_STEP columns
PLAYER_ACCELERATION_NUMBER = Column(5, 8)
PLAYER_ACCELERATION_POINTS = Column(10, 13)

FORBIDDEN_FIRST_ROUND = Column(5, 7)
FORBIDDEN_LAST_ROUND = Column(9, 11)
FORBIDDEN_NUMBERS = 13

BYE_TYPE = Column(5, 5)
BYE_ROUND = Column(7, 9)
BYE_NUMBERS = 11

# Scoring symbols repeat every SCORING_STEP columns
SCORING_SYMBOL = Column(6, 6)
SCORING_POINTS = Column(7, 10)
SCORING_STEP = 9
