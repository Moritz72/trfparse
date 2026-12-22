from collections.abc import Mapping

from trfparse.layout import DEFAULT_POINTS
from trfparse.model import (
    Bye,
    Color,
    ConsistencyError,
    Player,
    Result,
    RoundResult,
    Tournament,
)

_GAMES = frozenset(
    {
        Result.WIN,
        Result.DRAW,
        Result.LOSS,
        Result.UNRATED_WIN,
        Result.UNRATED_DRAW,
        Result.UNRATED_LOSS,
    }
)
_BYES = frozenset(
    {
        Result.HALF_POINT_BYE,
        Result.FULL_POINT_BYE,
        Result.PAIRING_ALLOCATED_BYE,
        Result.ZERO_POINT_BYE,
    }
)
# Opponent number of a round without an opponent
_NO_OPPONENT = 0
# Results that two opponents can report for the same game
_COMPATIBLE = frozenset(
    {
        (Result.FORFEIT_WIN, Result.FORFEIT_LOSS),
        (Result.FORFEIT_LOSS, Result.FORFEIT_WIN),
        (Result.FORFEIT_LOSS, Result.FORFEIT_LOSS),
        (Result.UNRATED_WIN, Result.UNRATED_LOSS),
        (Result.UNRATED_LOSS, Result.UNRATED_WIN),
        (Result.UNRATED_DRAW, Result.UNRATED_DRAW),
        (Result.WIN, Result.LOSS),
        (Result.LOSS, Result.WIN),
        (Result.DRAW, Result.DRAW),
    }
)
# Scoring codes of results that do not depend on the colour
_FIXED_CODES = {
    Result.FORFEIT_WIN: "FW",
    Result.FORFEIT_LOSS: "FL",
    Result.HALF_POINT_BYE: "HPB",
    Result.FULL_POINT_BYE: "FPB",
    Result.PAIRING_ALLOCATED_BYE: "PAB",
    Result.ZERO_POINT_BYE: "ZPB",
}
# Scoring codes of results that do depend on the colour
_GAME_CODES = {
    Result.WIN: ("WW", "BW"),
    Result.UNRATED_WIN: ("WW", "BW"),
    Result.DRAW: ("WD", "BD"),
    Result.UNRATED_DRAW: ("WD", "BD"),
    Result.LOSS: ("WL", "BL"),
    Result.UNRATED_LOSS: ("WL", "BL"),
}


def validate(tournament: Tournament) -> None:
    """Raise a ConsistencyError if the players and results contradict each other."""
    _check_round_count(tournament)
    _check_numbers(tournament.players)
    _check_round_shapes(tournament.players)
    _check_points(tournament)
    _check_games(tournament.players)
    _check_teams(tournament)
    _check_byes(tournament)
    _check_accelerations(tournament)
    _check_forbidden_groups(tournament)


def _check_round_count(tournament: Tournament) -> None:
    """Check that no player has more results than the tournament has rounds."""
    if tournament.rounds is None:
        return
    for player in tournament.players:
        if len(player.rounds) > tournament.rounds:
            msg = f"Starting number '{player.number}' has too many results"
            raise ConsistencyError(msg)


def _check_numbers(players: list[Player]) -> None:
    """Check that the starting numbers are 1 to the number of players."""
    numbers = {player.number for player in players}
    for expected in range(1, len(players) + 1):
        if expected not in numbers:
            msg = f"Starting number '{expected}' is missing"
            raise ConsistencyError(msg)


def _shape_problem(number: int, round_result: RoundResult) -> str | None:
    """Describe what is wrong with the fields of a round, if anything."""
    if round_result.opponent < 0:
        return "an opponent number must not be negative"
    if round_result.opponent == number:
        return "a player cannot play against themselves"
    if round_result.result in _GAMES and (
        round_result.opponent == _NO_OPPONENT or round_result.color is None
    ):
        return "a played game needs an opponent and a colour"
    if round_result.result in _BYES and round_result.opponent != _NO_OPPONENT:
        return "a bye must not have an opponent"
    if round_result.result in _BYES and round_result.color is not None:
        return "a bye must not have a colour"
    return None


def _check_round_shapes(players: list[Player]) -> None:
    """Check that the opponent and colour of every round fit its result."""
    for player in players:
        for index, round_result in enumerate(player.rounds, start=1):
            if (problem := _shape_problem(player.number, round_result)) is not None:
                msg = (
                    f"Invalid round {index} of starting number "
                    f"'{player.number}': {problem}"
                )
                raise ConsistencyError(msg)


def points_times_ten(
    result: Result, color: Color | None, scoring: Mapping[str, float]
) -> int:
    """Return the points awarded for a result, times ten."""
    if result in _FIXED_CODES:
        code = _FIXED_CODES[result]
    else:
        white, black = _GAME_CODES[result]
        code = white if color is Color.WHITE else black
    return round(scoring.get(code, DEFAULT_POINTS[code]) * 10)


def _format_times_ten(value: int) -> str:
    """Format points that are given times ten."""
    return f"{value // 10}.{value % 10}"


def _check_points(tournament: Tournament) -> None:
    """Check that the points of every player match the sum over their results."""
    for player in tournament.players:
        calculated = sum(
            points_times_ten(
                round_result.result, round_result.color, tournament.scoring
            )
            for round_result in player.rounds
            if round_result.result is not None
        )
        expected = round(player.points * 10)
        if calculated != expected:
            msg = (
                f"Calculated points for starting number '{player.number}' "
                f"as {_format_times_ten(calculated)}, "
                f"expected {_format_times_ten(expected)}"
            )
            raise ConsistencyError(msg)


def _check_games(players: list[Player]) -> None:
    """Check that both opponents of every game report the same game."""
    by_number = {player.number: player for player in players}
    for player in players:
        for index, round_result in enumerate(player.rounds):
            if (
                round_result.opponent == _NO_OPPONENT
                or round_result.result in _BYES
                or round_result.result is None
            ):
                continue
            suffix = (
                f"for the game between starting numbers '{player.number}' "
                f"and '{round_result.opponent}' in round {index + 1}"
            )
            opponent = by_number.get(round_result.opponent)
            if opponent is None:
                msg = f"Unknown opponent {suffix}"
                raise ConsistencyError(msg)
            if index >= len(opponent.rounds) or opponent.rounds[index].result is None:
                msg = f"Missing entry {suffix}"
                raise ConsistencyError(msg)
            _check_game(player, round_result, opponent.rounds[index], suffix)


def _check_game(
    player: Player, own: RoundResult, other: RoundResult, suffix: str
) -> None:
    """Check one game from the point of view of one of its players."""
    if other.opponent != player.number:
        msg = f"Mismatched opponent entries {suffix}"
        raise ConsistencyError(msg)
    if (own.result, other.result) not in _COMPATIBLE:
        msg = f"Incompatible result entries {suffix}"
        raise ConsistencyError(msg)
    if own.color == other.color:
        msg = f"Incompatible color entries {suffix}"
        raise ConsistencyError(msg)


def _known_numbers(tournament: Tournament) -> set[int]:
    """Return the numbers that accelerations and forbidden groups can refer to."""
    return {player.number for player in tournament.players} | {
        team.number for team in tournament.teams
    }


def _is_valid_round(round_number: int, tournament: Tournament) -> bool:
    """Check a round number against the number of rounds, if that is known."""
    return round_number >= 1 and (
        tournament.rounds is None or round_number <= tournament.rounds
    )


def _check_teams(tournament: Tournament) -> None:
    """Check that the members of every team are players of the tournament."""
    players = {player.number for player in tournament.players}
    for team in tournament.teams:
        for number in team.players:
            if number not in players:
                msg = (
                    f"Team '{team.number}' refers to unknown starting number '{number}'"
                )
                raise ConsistencyError(msg)


def matches_bye(round_result: RoundResult, bye: Bye) -> bool:
    """Check a recorded round against a bye; a blank result is a zero-point bye."""
    result = round_result.result or Result.ZERO_POINT_BYE
    return round_result.opponent == _NO_OPPONENT and result == bye.result


def _check_byes(tournament: Tournament) -> None:
    """Check that byes refer to existing entries and agree with the round results."""
    known = _known_numbers(tournament)
    # In team tournaments, the numbers of byes refer to teams
    players = (
        {}
        if tournament.teams
        else {player.number: player for player in tournament.players}
    )
    for bye in tournament.byes:
        if not _is_valid_round(bye.round_number, tournament):
            msg = (
                f"Bye for starting number '{bye.number}' "
                f"refers to invalid round {bye.round_number}"
            )
            raise ConsistencyError(msg)
        if bye.number not in known:
            msg = (
                f"Bye in round {bye.round_number} "
                f"refers to unknown starting number '{bye.number}'"
            )
            raise ConsistencyError(msg)
        player = players.get(bye.number)
        # Rounds that are not in the results yet cannot contradict a bye
        if player is None or bye.round_number > len(player.rounds):
            continue
        if not matches_bye(player.rounds[bye.round_number - 1], bye):
            msg = (
                f"Bye of starting number '{bye.number}' in round "
                f"{bye.round_number} does not match the round result"
            )
            raise ConsistencyError(msg)


def _check_accelerations(tournament: Tournament) -> None:
    """Check that accelerations refer to existing rounds and players or teams."""
    known = _known_numbers(tournament)
    for acceleration in tournament.accelerations:
        if not _is_valid_round(acceleration.round_number, tournament):
            msg = (
                f"Acceleration for starting number '{acceleration.number}' "
                f"refers to invalid round {acceleration.round_number}"
            )
            raise ConsistencyError(msg)
        if acceleration.number not in known:
            msg = (
                f"Acceleration in round {acceleration.round_number} "
                f"refers to unknown starting number '{acceleration.number}'"
            )
            raise ConsistencyError(msg)


def _check_forbidden_groups(tournament: Tournament) -> None:
    """Check that forbidden groups refer to existing rounds and players or teams."""
    known = _known_numbers(tournament)
    for group in tournament.forbidden_groups:
        for number in group.numbers:
            if number not in known:
                msg = f"Forbidden group refers to unknown starting number '{number}'"
                raise ConsistencyError(msg)
        rounds = [
            round_number
            for round_number in (group.first_round, group.last_round)
            if round_number is not None
        ]
        for round_number in rounds:
            if not _is_valid_round(round_number, tournament):
                msg = f"Forbidden group refers to invalid round {round_number}"
                raise ConsistencyError(msg)
        if (
            group.first_round is not None
            and group.last_round is not None
            and group.first_round > group.last_round
        ):
            msg = (
                f"Forbidden group has its first round {group.first_round} "
                f"after its last round {group.last_round}"
            )
            raise ConsistencyError(msg)
