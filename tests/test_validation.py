from collections.abc import Callable

import pytest

from trfparse import (
    Color,
    ConsistencyError,
    Player,
    Result,
    RoundResult,
    Tournament,
    TrfError,
    loads,
    validate,
)


def tournament() -> Tournament:
    """Build a consistent tournament of three players and two rounds."""
    return Tournament(
        rounds=2,
        players=[
            Player(
                1,
                "One",
                points=1.5,
                rounds=[
                    RoundResult(2, Color.WHITE, Result.WIN),
                    RoundResult(3, Color.BLACK, Result.DRAW),
                ],
            ),
            Player(
                2,
                "Two",
                points=1.0,
                rounds=[
                    RoundResult(1, Color.BLACK, Result.LOSS),
                    RoundResult(None, None, Result.PAIRING_ALLOCATED_BYE),
                ],
            ),
            Player(
                3,
                "Three",
                points=1.5,
                rounds=[
                    RoundResult(None, None, Result.PAIRING_ALLOCATED_BYE),
                    RoundResult(1, Color.WHITE, Result.DRAW),
                ],
            ),
        ],
    )


def test_consistent_tournament_is_valid() -> None:
    """A tournament without contradictions passes."""
    validate(tournament())


def test_points_follow_the_scoring_system() -> None:
    """Points are summed with the scoring system of the tournament."""
    scored = tournament()
    scored.scoring = {
        "WW": 3.0,
        "BW": 3.0,
        "FW": 3.0,
        "FPB": 3.0,
        "WD": 1.0,
        "BD": 1.0,
        "HPB": 1.0,
        "PAB": 3.0,
    }
    for player, points in zip(scored.players, (4.0, 3.0, 4.0), strict=True):
        player.points = points
    validate(scored)


def test_points_depend_on_colour() -> None:
    """A win with white can be worth more than a win with black."""
    scored = tournament()
    scored.scoring = {"WW": 2.0}
    scored.players[0].points = 2.5
    validate(scored)


def test_unopposed_forfeit_and_blank_rounds_are_valid() -> None:
    """A forfeit without opponent is not checked against anyone."""
    unopposed = Tournament(
        players=[
            Player(
                1,
                "One",
                points=1.0,
                rounds=[
                    RoundResult(None, None, Result.FORFEIT_WIN),
                    RoundResult(),
                ],
            )
        ]
    )
    validate(unopposed)


def test_double_forfeit_is_valid() -> None:
    """Both players may lose by forfeit."""
    double = Tournament(
        players=[
            Player(
                1,
                "One",
                rounds=[
                    RoundResult(2, Color.WHITE, Result.FORFEIT_LOSS),
                ],
            ),
            Player(
                2,
                "Two",
                rounds=[
                    RoundResult(1, Color.BLACK, Result.FORFEIT_LOSS),
                ],
            ),
        ],
    )
    validate(double)


def test_unknown_number_of_rounds_is_not_checked() -> None:
    """Without a round count there is nothing to compare against."""
    open_ended = tournament()
    open_ended.rounds = None
    validate(open_ended)


def too_many_results(subject: Tournament) -> None:
    """Allow only one round."""
    subject.rounds = 1


def missing_number(subject: Tournament) -> None:
    """Renumber the last player."""
    subject.players[2].number = 4


def duplicate_number(subject: Tournament) -> None:
    """Give two players the same number."""
    subject.players[2].number = 2


def wrong_points(subject: Tournament) -> None:
    """Change the points of the first player."""
    subject.players[0].points = 2.0


def incompatible_result(subject: Tournament) -> None:
    """Let both players win the first game."""
    subject.players[1].rounds[0] = RoundResult(1, Color.BLACK, Result.WIN)
    subject.players[1].points = 2.0


def incompatible_color(subject: Tournament) -> None:
    """Let both players have white in the first game."""
    subject.players[1].rounds[0] = RoundResult(1, Color.WHITE, Result.LOSS)


def missing_entry(subject: Tournament) -> None:
    """Remove the first round of the opponent."""
    subject.players[1].rounds = []
    subject.players[1].points = 0.0


def blank_opponent_entry(subject: Tournament) -> None:
    """Leave the result of the opponent blank."""
    subject.players[1].rounds[0] = RoundResult(1, Color.BLACK, None)
    subject.players[1].points = 1.0


def mismatched_opponent(subject: Tournament) -> None:
    """Let the opponent name somebody else."""
    subject.players[1].rounds[0] = RoundResult(3, Color.BLACK, Result.LOSS)


def unknown_opponent(subject: Tournament) -> None:
    """Pair the first player with nobody that exists."""
    subject.players[0].rounds[0] = RoundResult(9, Color.WHITE, Result.WIN)


def game_without_colour(subject: Tournament) -> None:
    """Remove the colour of a played game."""
    subject.players[0].rounds[0] = RoundResult(2, None, Result.WIN)


def game_without_opponent(subject: Tournament) -> None:
    """Remove the opponent of a played game."""
    subject.players[0].rounds[0] = RoundResult(None, Color.WHITE, Result.WIN)


def bye_with_colour(subject: Tournament) -> None:
    """Give a bye a colour."""
    subject.players[1].rounds[1] = RoundResult(
        None, Color.WHITE, Result.PAIRING_ALLOCATED_BYE
    )


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (too_many_results, "Starting number '1' has too many results"),
        (missing_number, "Starting number '3' is missing"),
        (duplicate_number, "Starting number '3' is missing"),
        (
            wrong_points,
            "Calculated points for starting number '1' as 1.5, expected 2.0",
        ),
        (
            incompatible_result,
            (
                "Incompatible result entries for the game between starting "
                "numbers '1' and '2' in round 1"
            ),
        ),
        (
            incompatible_color,
            (
                "Incompatible color entries for the game between starting "
                "numbers '1' and '2' in round 1"
            ),
        ),
        (
            missing_entry,
            (
                "Missing entry for the game between starting numbers "
                "'1' and '2' in round 1"
            ),
        ),
        (
            blank_opponent_entry,
            (
                "Missing entry for the game between starting numbers "
                "'1' and '2' in round 1"
            ),
        ),
        (
            mismatched_opponent,
            (
                "Mismatched opponent entries for the game between starting "
                "numbers '1' and '2' in round 1"
            ),
        ),
        (
            unknown_opponent,
            (
                "Unknown opponent for the game between starting numbers "
                "'1' and '9' in round 1"
            ),
        ),
        (
            game_without_colour,
            (
                "Invalid round 1 of starting number '1': a played game needs "
                "an opponent and a colour"
            ),
        ),
        (
            game_without_opponent,
            (
                "Invalid round 1 of starting number '1': a played game needs "
                "an opponent and a colour"
            ),
        ),
        (
            bye_with_colour,
            "Invalid round 2 of starting number '2': a bye must not have a colour",
        ),
    ],
)
def test_contradictions_are_reported(
    change: Callable[[Tournament], None], message: str
) -> None:
    """Every kind of contradiction raises a ConsistencyError."""
    subject = tournament()
    change(subject)
    with pytest.raises(ConsistencyError) as error:
        validate(subject)
    assert str(error.value) == message


def test_consistency_errors_are_trf_errors() -> None:
    """Callers that catch TrfError also catch contradictions."""
    assert issubclass(ConsistencyError, TrfError)


def test_parsed_file_can_be_validated() -> None:
    """Validation works on what loads returns."""
    line = (
        "001    1      Player 1"
        "                                                           1.0    1     0 - U"
    )
    validate(loads(line))
