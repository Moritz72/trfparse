from collections.abc import Callable, Mapping

from trfparse.columns import (
    body,
    chunks,
    cut,
    numbers_from,
    optional_float,
    optional_int,
)
from trfparse.layout import (
    ACCELERATION_FIRST_NUMBER,
    ACCELERATION_FIRST_ROUND,
    ACCELERATION_LAST_NUMBER,
    ACCELERATION_LAST_ROUND,
    ACCELERATION_POINTS,
    BYE_NUMBERS,
    BYE_ROUND,
    BYE_TYPE,
    COUNT_FIELDS,
    DEFAULT_POINTS,
    FIRST_ROUND_COLUMN,
    FORBIDDEN_FIRST_ROUND,
    FORBIDDEN_LAST_ROUND,
    FORBIDDEN_NUMBERS,
    NUMBER_STEP,
    PLAYER_ACCELERATION_NUMBER,
    PLAYER_ACCELERATION_POINTS,
    PLAYER_BIRTH_DATE,
    PLAYER_FEDERATION,
    PLAYER_FIDE_ID,
    PLAYER_NAME,
    PLAYER_NUMBER,
    PLAYER_POINTS,
    PLAYER_RANK,
    PLAYER_RATING,
    PLAYER_SEX,
    PLAYER_TITLE,
    REQUESTED_BYES,
    ROUND_COLOR,
    ROUND_OPPONENT,
    ROUND_RESULT,
    ROUND_STEP,
    ROUND_WIDTH,
    SCORING_GROUPS,
    TEAM_GAME_POINTS,
    TEAM_MATCH_POINTS,
    TEAM_NAME,
    TEAM_NAME_013,
    TEAM_NICKNAME,
    TEAM_NUMBER,
    TEAM_PLAYERS,
    TEAM_PLAYERS_013,
    TEAM_RANK,
    TEAM_STRENGTH,
    TEXT_FIELDS,
    XXS_SHORTCUTS,
)
from trfparse.model import (
    Acceleration,
    Bye,
    Color,
    ForbiddenGroup,
    Player,
    Result,
    RoundResult,
    Team,
    Tournament,
    TrfError,
)

_COLORS = {"w": Color.WHITE, "b": Color.BLACK}
_XXC_COLORS = {"white1": Color.WHITE, "black1": Color.BLACK}


def loads(text: str) -> Tournament:
    """Parse the text of a TRF(x) or TRF26 file."""
    tournament = Tournament()
    absent_players: list[int] = []
    for number, line in enumerate(text.splitlines(), start=1):
        record = line.lstrip()
        try:
            if record.startswith("XXZ"):
                # The round is only known once all players have been read
                absent_players.extend(map(int, body(record).split()))
            else:
                _read_line(tournament, record)
        except ValueError as error:
            msg = f"line {number}: {error}"
            raise TrfError(msg) from error
    _add_absent_players(tournament, absent_players)
    return tournament


def _read_line(tournament: Tournament, line: str) -> None:
    """Apply one line to the tournament, skipping what is not supported."""
    tag = line[:3]
    if tag in TEXT_FIELDS:
        setattr(tournament, TEXT_FIELDS[tag], body(line))
    elif tag in COUNT_FIELDS:
        setattr(tournament, COUNT_FIELDS[tag], optional_int(body(line)))
    elif handler := _HANDLERS.get(tag):
        handler(tournament, line)
    # Comments, informative team records and unknown tags are ignored


def _read_deputy_arbiter(tournament: Tournament, line: str) -> None:
    """Read a deputy chief arbiter (112), one per line."""
    tournament.deputy_arbiters.append(body(line))


def _read_rounds(tournament: Tournament, line: str) -> None:
    """Read the number of rounds (142 or XXR)."""
    tournament.rounds = int(body(line))


def _read_round_dates(tournament: Tournament, line: str) -> None:
    """Read the dates of the rounds (132)."""
    dates = chunks(line, FIRST_ROUND_COLUMN, ROUND_WIDTH, ROUND_STEP)
    tournament.round_dates = [date.strip() for date in dates]


def _read_initial_color(tournament: Tournament, line: str) -> None:
    """Read the initial colour (152)."""
    tournament.initial_color = Color(body(line).lower())


def _read_ranking_options(tournament: Tournament, line: str) -> None:
    """Read the JaVaFo configuration options (XXC)."""
    for option in body(line).split():
        if option == "rank":
            tournament.use_ranking_id = True
        elif option in _XXC_COLORS:
            tournament.initial_color = _XXC_COLORS[option]
        else:
            msg = f"unknown XXC option {option!r}"
            raise ValueError(msg)


def _expand_scoring(
    code: str, shortcuts: Mapping[str, tuple[str, ...]]
) -> tuple[str, ...]:
    """Translate a shortcut or an XXS code to XXS codes."""
    if code in shortcuts:
        return shortcuts[code]
    if code in DEFAULT_POINTS:
        return (code,)
    msg = f"unknown scoring code {code!r}"
    raise ValueError(msg)


def _read_scoring(tournament: Tournament, line: str) -> None:
    """Read the scoring system of individuals (162)."""
    tokens = body(line).split()
    for code, points in zip(tokens[::2], tokens[1::2], strict=True):
        for expanded in _expand_scoring(code, SCORING_GROUPS):
            tournament.scoring[expanded] = float(points)


def _read_scoring_options(tournament: Tournament, line: str) -> None:
    """Read the JaVaFo scoring system (XXS)."""
    for option in body(line).split():
        code, _, points = option.partition("=")
        for expanded in _expand_scoring(code, XXS_SHORTCUTS):
            tournament.scoring[expanded] = float(points)


def _read_round(chunk: str) -> RoundResult:
    """Read the opponent, colour and result of one round."""
    result = cut(chunk, ROUND_RESULT).upper()
    return RoundResult(
        opponent=optional_int(cut(chunk, ROUND_OPPONENT)) or 0,
        color=_COLORS.get(cut(chunk, ROUND_COLOR).lower()),
        result=Result(result) if result else None,
    )


def _read_player(tournament: Tournament, line: str) -> None:
    """Read a player (001)."""
    rounds = chunks(line, FIRST_ROUND_COLUMN, ROUND_WIDTH, ROUND_STEP)
    tournament.players.append(
        Player(
            number=int(cut(line, PLAYER_NUMBER)),
            sex=cut(line, PLAYER_SEX),
            title=cut(line, PLAYER_TITLE),
            name=cut(line, PLAYER_NAME),
            rating=optional_int(cut(line, PLAYER_RATING)),
            federation=cut(line, PLAYER_FEDERATION),
            fide_id=optional_int(cut(line, PLAYER_FIDE_ID)),
            birth_date=cut(line, PLAYER_BIRTH_DATE),
            points=optional_float(cut(line, PLAYER_POINTS)) or 0.0,
            rank=optional_int(cut(line, PLAYER_RANK)),
            rounds=[_read_round(chunk) for chunk in rounds],
        ),
    )


def _read_team_013(tournament: Tournament, line: str) -> None:
    """Read a team of the older kind (013), numbered by order of appearance."""
    tournament.teams.append(
        Team(
            number=len(tournament.teams) + 1,
            name=cut(line, TEAM_NAME_013),
            players=numbers_from(line, TEAM_PLAYERS_013),
        ),
    )


def _read_team_310(tournament: Tournament, line: str) -> None:
    """Read a team (310)."""
    tournament.teams.append(
        Team(
            number=int(cut(line, TEAM_NUMBER)),
            name=cut(line, TEAM_NAME),
            nickname=cut(line, TEAM_NICKNAME),
            strength=optional_int(cut(line, TEAM_STRENGTH)),
            match_points=optional_float(cut(line, TEAM_MATCH_POINTS)),
            game_points=optional_float(cut(line, TEAM_GAME_POINTS)),
            rank=optional_int(cut(line, TEAM_RANK)),
            players=numbers_from(line, TEAM_PLAYERS),
        ),
    )


def _read_acceleration_250(tournament: Tournament, line: str) -> None:
    """Read fictitious points for ranges of rounds and players (250)."""
    points = optional_float(cut(line, ACCELERATION_POINTS)) or 0.0
    rounds = range(
        int(cut(line, ACCELERATION_FIRST_ROUND)),
        int(cut(line, ACCELERATION_LAST_ROUND)) + 1,
    )
    numbers = range(
        int(cut(line, ACCELERATION_FIRST_NUMBER)),
        int(cut(line, ACCELERATION_LAST_NUMBER)) + 1,
    )
    tournament.accelerations.extend(
        Acceleration(number, round_number, points)
        for round_number in rounds
        for number in numbers
    )


def _read_acceleration_xxa(tournament: Tournament, line: str) -> None:
    """Read the fictitious points of one player, round by round (XXA)."""
    number = int(cut(line, PLAYER_ACCELERATION_NUMBER))
    width = PLAYER_ACCELERATION_POINTS.width
    points = chunks(line, PLAYER_ACCELERATION_POINTS.first, width, NUMBER_STEP)
    tournament.accelerations.extend(
        Acceleration(number, round_number, float(text))
        for round_number, chunk in enumerate(points, start=1)
        if (text := chunk.strip())
    )


def _read_forbidden_260(tournament: Tournament, line: str) -> None:
    """Read a group that must not meet during some rounds (260)."""
    first_round = int(cut(line, FORBIDDEN_FIRST_ROUND))
    last_round = int(cut(line, FORBIDDEN_LAST_ROUND))
    numbers = tuple(numbers_from(line, FORBIDDEN_NUMBERS))
    tournament.forbidden_groups.append(ForbiddenGroup(numbers, first_round, last_round))


def _read_forbidden_xxp(tournament: Tournament, line: str) -> None:
    """Read a group that must never meet (XXP)."""
    tournament.forbidden_groups.append(
        ForbiddenGroup(tuple(map(int, body(line).split())))
    )


def _read_byes(tournament: Tournament, line: str) -> None:
    """Read the players or teams that get a bye of one type in one round (240)."""
    result = Result(cut(line, BYE_TYPE).upper())
    if result not in REQUESTED_BYES:
        msg = f"unknown bye type {result.value!r}"
        raise ValueError(msg)
    round_number = int(cut(line, BYE_ROUND))
    tournament.byes.extend(
        Bye(number, round_number, result) for number in numbers_from(line, BYE_NUMBERS)
    )


def _add_absent_players(tournament: Tournament, numbers: list[int]) -> None:
    """Add XXZ entries as zero-point byes in the next round of each player."""
    rounds_played = {player.number: len(player.rounds) for player in tournament.players}
    for number in numbers:
        bye = Bye(number, rounds_played.get(number, 0) + 1)
        if bye not in tournament.byes:
            tournament.byes.append(bye)


_HANDLERS: dict[str, Callable[[Tournament, str], None]] = {
    "001": _read_player,
    "013": _read_team_013,
    "112": _read_deputy_arbiter,
    "132": _read_round_dates,
    "142": _read_rounds,
    "152": _read_initial_color,
    "162": _read_scoring,
    "240": _read_byes,
    "250": _read_acceleration_250,
    "260": _read_forbidden_260,
    "310": _read_team_310,
    "XXA": _read_acceleration_xxa,
    "XXC": _read_ranking_options,
    "XXP": _read_forbidden_xxp,
    "XXR": _read_rounds,
    "XXS": _read_scoring_options,
}
