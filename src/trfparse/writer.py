from collections import defaultdict
from collections.abc import Iterator
from dataclasses import replace
from enum import StrEnum
from itertools import groupby

from trfparse.columns import decimal, left, number_list, place, right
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
    ROUND_DATE,
    ROUND_OPPONENT,
    ROUND_RESULT,
    ROUND_STEP,
    SCORING_GROUPS,
    SCORING_POINTS,
    SCORING_STEP,
    SCORING_SYMBOL,
    TAG,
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
)
from trfparse.model import (
    Player,
    Result,
    RoundResult,
    Team,
    Tournament,
    TrfError,
)
from trfparse.validation import matches_bye, points_times_ten


class Format(StrEnum):
    """Supported file formats."""

    TRFX = "trfx"
    TRF26 = "trf26"


def dumps(tournament: Tournament, file_format: Format = Format.TRF26) -> str:
    """Serialize a tournament to the text of a file in the given format."""
    if file_format is Format.TRFX:
        lines = [
            *_header(tournament, _trfx_settings(tournament)),
            *map(_player_line, _players_with_byes(tournament)),
            *map(_team_line_013, tournament.teams),
            *_trfx_references(tournament),
        ]
    else:
        lines = [
            *_header(tournament, _trf26_settings(tournament)),
            *map(_player_line, tournament.players),
            *map(_team_line_310, tournament.teams),
            *_bye_lines_240(tournament),
            *_acceleration_lines_250(tournament),
            *_forbidden_lines_260(tournament),
        ]
    return "".join(f"{line}\r\n" for line in lines)


def _header(tournament: Tournament, specific: Iterator[str]) -> list[str]:
    """Return the records before the players ordered by tag."""
    return sorted(
        [*_common_settings(tournament), *specific], key=lambda line: line[: TAG.last]
    )


def _common_settings(tournament: Tournament) -> Iterator[str]:
    """Yield the header records that both formats share."""
    for tag, attribute in TEXT_FIELDS.items():
        if text := getattr(tournament, attribute):
            yield f"{tag} {text}"
    for tag, attribute in COUNT_FIELDS.items():
        if (count := getattr(tournament, attribute)) is not None:
            yield f"{tag} {count}"
    for arbiter in tournament.deputy_arbiters:
        yield f"112 {arbiter}"
    if tournament.round_dates:
        dates = (
            left(
                ROUND_DATE.shifted(ROUND_STEP * index),
                date,
            )
            for index, date in enumerate(tournament.round_dates)
        )
        yield place((TAG.first, "132"), *dates)


def _trf26_settings(tournament: Tournament) -> Iterator[str]:
    """Yield the header records that are specific to TRF26."""
    if tournament.rounds is not None:
        yield f"142 {tournament.rounds}"
    if tournament.initial_color is not None:
        yield f"152 {tournament.initial_color.value.upper()}"
    if line := _scoring_162(tournament.scoring):
        yield line


def _trfx_settings(tournament: Tournament) -> Iterator[str]:
    """Yield the header records that are specific to TRF(x)."""
    if tournament.rounds is not None:
        yield f"XXR {tournament.rounds}"
    options = ["rank"] if tournament.use_ranking_id else []
    if tournament.initial_color is not None:
        options.append(f"{tournament.initial_color.name.lower()}1")
    if options:
        yield f"XXC {' '.join(options)}"
    if tournament.scoring:
        yield "XXS " + " ".join(
            f"{code}={points}" for code, points in tournament.scoring.items()
        )


def _scoring_162(scoring: dict[str, float]) -> str:
    """Return the 162 record, or an empty string if scoring is standard."""
    fields: list[tuple[int, str]] = []
    for symbol, codes in SCORING_GROUPS.items():
        values = {scoring.get(code, DEFAULT_POINTS[code]) for code in codes}
        if len(values) > 1:
            msg = (
                f"scoring of {codes} cannot be expressed by the single symbol {symbol}"
            )
            raise TrfError(msg)
        if values and values != {DEFAULT_POINTS[codes[0]]}:
            shift = SCORING_STEP * (len(fields) // 2)
            fields += [
                left(SCORING_SYMBOL.shifted(shift), symbol),
                decimal(SCORING_POINTS.shifted(shift), values.pop()),
            ]
    return place((TAG.first, "162"), *fields) if fields else ""


def _round_text(round_result: RoundResult) -> str:
    """Return the text of a round in a player record."""
    if round_result == RoundResult():
        return ""
    opponent = "0000" if round_result.opponent == 0 else str(round_result.opponent)
    color = round_result.color.value if round_result.color is not None else "-"
    result = round_result.result.value if round_result.result is not None else " "
    return place(
        right(ROUND_OPPONENT, opponent),
        left(ROUND_COLOR, color),
        left(ROUND_RESULT, result),
    )


def _player_line(player: Player) -> str:
    """Return the 001 record of a player."""
    rounds = (
        (FIRST_ROUND_COLUMN + ROUND_STEP * index, _round_text(round_result))
        for index, round_result in enumerate(player.rounds)
    )
    return place(
        (TAG.first, "001"),
        right(PLAYER_NUMBER, player.number),
        left(PLAYER_SEX, player.sex),
        right(PLAYER_TITLE, player.title),
        left(PLAYER_NAME, player.name),
        right(PLAYER_RATING, player.rating),
        left(PLAYER_FEDERATION, player.federation),
        right(PLAYER_FIDE_ID, player.fide_id),
        left(PLAYER_BIRTH_DATE, player.birth_date),
        decimal(PLAYER_POINTS, player.points),
        right(PLAYER_RANK, player.rank),
        *rounds,
    )


def _players_with_byes(tournament: Tournament) -> list[Player]:
    """
    Return copies of the players whose byes are part of their rounds and points.

    TRF(x) has no record for byes, so those of upcoming rounds go into the round
    results. The tournament itself is not changed.
    """
    if tournament.teams:
        _check_team_byes_recorded(tournament)
        return tournament.players
    players = {
        player.number: replace(player, rounds=list(player.rounds))
        for player in tournament.players
    }
    for bye in sorted(tournament.byes, key=lambda bye: bye.round_number):
        player = players.get(bye.number)
        if player is None or bye.round_number < 1 or bye.result not in REQUESTED_BYES:
            msg = f"cannot write the bye {bye} into the round results"
            raise TrfError(msg)
        index = bye.round_number - 1
        player.rounds += [RoundResult()] * (bye.round_number - len(player.rounds))
        if player.rounds[index] == RoundResult():
            player.rounds[index] = RoundResult(result=bye.result)
            points = points_times_ten(bye.result, None, tournament.scoring)
            player.points = (round(player.points * 10) + points) / 10
        elif not matches_bye(player.rounds[index], bye):
            msg = (
                f"the bye of starting number '{bye.number}' in round "
                f"{bye.round_number} does not match the round result"
            )
            raise TrfError(msg)
    return list(players.values())


def _check_team_byes_recorded(tournament: Tournament) -> None:
    """Refuse team byes that the round results of the members do not cover yet."""
    rounds_played = {player.number: len(player.rounds) for player in tournament.players}
    members = {team.number: team.players for team in tournament.teams}
    for bye in tournament.byes:
        if bye.number not in members or any(
            rounds_played.get(number, 0) < bye.round_number
            for number in members[bye.number]
        ):
            msg = f"TRF(x) cannot express the upcoming bye of team '{bye.number}'"
            raise TrfError(msg)


def _team_line_013(team: Team) -> str:
    """Return the 013 record of a team."""
    return place(
        (TAG.first, "013"),
        left(TEAM_NAME_013, team.name),
        *number_list(TEAM_PLAYERS_013, team.players),
    )


def _team_line_310(team: Team) -> str:
    """Return the 310 record of a team."""
    return place(
        (TAG.first, "310"),
        right(TEAM_NUMBER, team.number),
        left(TEAM_NAME, team.name),
        left(TEAM_NICKNAME, team.nickname),
        right(TEAM_STRENGTH, team.strength),
        decimal(TEAM_MATCH_POINTS, team.match_points),
        decimal(TEAM_GAME_POINTS, team.game_points),
        right(TEAM_RANK, team.rank),
        *number_list(TEAM_PLAYERS, team.players),
    )


def _bye_lines_240(tournament: Tournament) -> Iterator[str]:
    """Yield one 240 record per round and type of bye."""
    numbers_by_round_and_type: defaultdict[tuple[int, Result], list[int]] = defaultdict(
        list
    )
    for bye in tournament.byes:
        if bye.result not in REQUESTED_BYES:
            msg = f"the result {bye.result.value!r} is not a bye of the 240 record"
            raise TrfError(msg)
        numbers_by_round_and_type[bye.round_number, bye.result].append(bye.number)
    for (round_number, result), numbers in sorted(numbers_by_round_and_type.items()):
        yield place(
            (TAG.first, "240"),
            left(BYE_TYPE, result.value),
            right(BYE_ROUND, round_number),
            *number_list(BYE_NUMBERS, sorted(numbers)),
        )


def _acceleration_lines_250(tournament: Tournament) -> Iterator[str]:
    """Yield 250 records, one per run of consecutive numbers with equal points."""
    numbers_by_round_and_points: defaultdict[tuple[int, float], list[int]] = (
        defaultdict(list)
    )
    for acceleration in tournament.accelerations:
        if acceleration.points:
            numbers_by_round_and_points[
                acceleration.round_number, acceleration.points
            ].append(acceleration.number)
    for (round_number, points), numbers in sorted(numbers_by_round_and_points.items()):
        # Numbers in one run have the same difference to their position
        for _, run in groupby(
            enumerate(sorted(numbers)), key=lambda pair: pair[1] - pair[0]
        ):
            run_numbers = [number for _, number in run]
            yield place(
                (TAG.first, "250"),
                decimal(ACCELERATION_POINTS, points),
                right(ACCELERATION_FIRST_ROUND, round_number),
                right(ACCELERATION_LAST_ROUND, round_number),
                right(ACCELERATION_FIRST_NUMBER, run_numbers[0]),
                right(ACCELERATION_LAST_NUMBER, run_numbers[-1]),
            )


def _forbidden_lines_260(tournament: Tournament) -> Iterator[str]:
    """Yield a 260 record per forbidden group, using all rounds where none are given."""
    for group in tournament.forbidden_groups:
        first_round = 1 if group.first_round is None else group.first_round
        last_round = tournament.rounds if group.last_round is None else group.last_round
        if last_round is None:
            msg = "a forbidden group without rounds needs the number of rounds in TRF26"
            raise TrfError(msg)
        yield place(
            (TAG.first, "260"),
            right(FORBIDDEN_FIRST_ROUND, first_round),
            right(FORBIDDEN_LAST_ROUND, last_round),
            *number_list(FORBIDDEN_NUMBERS, group.numbers),
        )


def _trfx_references(tournament: Tournament) -> Iterator[str]:
    """Yield the XXA and XXP records, which refer to players."""
    points_by_number: defaultdict[int, dict[int, float]] = defaultdict(dict)
    for acceleration in tournament.accelerations:
        points_by_number[acceleration.number][acceleration.round_number] = (
            acceleration.points
        )
    for number, points_by_round in sorted(points_by_number.items()):
        points = (
            decimal(
                PLAYER_ACCELERATION_POINTS.shifted(NUMBER_STEP * (round_number - 1)),
                value,
            )
            for round_number, value in sorted(points_by_round.items())
        )
        yield place(
            (TAG.first, "XXA"), right(PLAYER_ACCELERATION_NUMBER, number), *points
        )
    for group in tournament.forbidden_groups:
        if group.first_round is not None or group.last_round is not None:
            msg = "TRF(x) cannot limit forbidden groups to certain rounds"
            raise TrfError(msg)
        yield "XXP " + " ".join(map(str, group.numbers))
