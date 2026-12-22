from collections.abc import Callable

import pytest

from trfparse import (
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
                    RoundResult(0, None, Result.PAIRING_ALLOCATED_BYE),
                ],
            ),
            Player(
                3,
                "Three",
                points=1.5,
                rounds=[
                    RoundResult(0, None, Result.PAIRING_ALLOCATED_BYE),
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
                    RoundResult(0, None, Result.FORFEIT_WIN),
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


def test_accelerations_without_round_count_only_need_positive_rounds() -> None:
    """Without a round count there is no upper limit for round numbers."""
    open_ended = tournament()
    open_ended.rounds = None
    open_ended.accelerations = [Acceleration(1, 50, 1.0)]
    validate(open_ended)
    open_ended.accelerations = [Acceleration(1, 0, 1.0)]
    with pytest.raises(ConsistencyError, match="invalid round 0"):
        validate(open_ended)


def test_references_to_players_and_teams_are_valid() -> None:
    """Accelerations and forbidden groups may refer to teams or players."""
    referenced = tournament()
    referenced.teams = [Team(1, "Team One", [1, 2])]
    referenced.accelerations = [Acceleration(1, 1, 1.0), Acceleration(3, 2, 0.5)]
    referenced.forbidden_groups = [
        ForbiddenGroup((1, 2)),
        ForbiddenGroup((1, 3), 1, 2),
    ]
    validate(referenced)


def test_missing_opponent_is_zero() -> None:
    """A round without opponent uses 0 rather than None."""
    assert RoundResult().opponent == 0
    assert loads(
        "001    1      Player 1"
        "                                                           1.0    1     0 - U"
    ).players[0].rounds == [RoundResult(0, None, Result.PAIRING_ALLOCATED_BYE)]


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
    subject.players[0].rounds[0] = RoundResult(0, Color.WHITE, Result.WIN)


def bye_with_colour(subject: Tournament) -> None:
    """Give a bye a colour."""
    subject.players[1].rounds[1] = RoundResult(
        0, Color.WHITE, Result.PAIRING_ALLOCATED_BYE
    )


def bye_with_opponent(subject: Tournament) -> None:
    """Give a bye an opponent."""
    subject.players[1].rounds[1] = RoundResult(3, None, Result.PAIRING_ALLOCATED_BYE)


def negative_opponent(subject: Tournament) -> None:
    """Give a player a negative opponent number."""
    subject.players[0].rounds[0] = RoundResult(-2, Color.WHITE, Result.WIN)


def self_opponent(subject: Tournament) -> None:
    """Let a player play against themselves."""
    subject.players[0].rounds[0] = RoundResult(1, Color.WHITE, Result.WIN)


def team_with_unknown_player(subject: Tournament) -> None:
    """Add a team that has a member nobody registered."""
    subject.teams = [Team(1, "Team One", [1, 2, 7])]


def acceleration_round_zero(subject: Tournament) -> None:
    """Accelerate a player in round 0."""
    subject.accelerations = [Acceleration(1, 0, 1.0)]


def acceleration_after_last_round(subject: Tournament) -> None:
    """Accelerate a player in a round that does not exist."""
    subject.accelerations = [Acceleration(1, 3, 1.0)]


def acceleration_unknown_number(subject: Tournament) -> None:
    """Accelerate somebody who does not exist."""
    subject.accelerations = [Acceleration(9, 1, 1.0)]


def forbidden_unknown_number(subject: Tournament) -> None:
    """Forbid a pairing with somebody who does not exist."""
    subject.forbidden_groups = [ForbiddenGroup((1, 9))]


def forbidden_first_round_zero(subject: Tournament) -> None:
    """Start a forbidden group before the first round."""
    subject.forbidden_groups = [ForbiddenGroup((1, 2), 0, 2)]


def forbidden_after_last_round(subject: Tournament) -> None:
    """End a forbidden group after the last round."""
    subject.forbidden_groups = [ForbiddenGroup((1, 2), 1, 3)]


def forbidden_reversed_rounds(subject: Tournament) -> None:
    """Let a forbidden group end before it starts."""
    subject.forbidden_groups = [ForbiddenGroup((1, 2), 2, 1)]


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
        (
            bye_with_opponent,
            "Invalid round 2 of starting number '2': a bye must not have an opponent",
        ),
        (
            negative_opponent,
            (
                "Invalid round 1 of starting number '1': "
                "an opponent number must not be negative"
            ),
        ),
        (
            self_opponent,
            (
                "Invalid round 1 of starting number '1': "
                "a player cannot play against themselves"
            ),
        ),
        (
            team_with_unknown_player,
            "Team '1' refers to unknown starting number '7'",
        ),
        (
            acceleration_round_zero,
            "Acceleration for starting number '1' refers to invalid round 0",
        ),
        (
            acceleration_after_last_round,
            "Acceleration for starting number '1' refers to invalid round 3",
        ),
        (
            acceleration_unknown_number,
            "Acceleration in round 1 refers to unknown starting number '9'",
        ),
        (
            forbidden_unknown_number,
            "Forbidden group refers to unknown starting number '9'",
        ),
        (
            forbidden_first_round_zero,
            "Forbidden group refers to invalid round 0",
        ),
        (
            forbidden_after_last_round,
            "Forbidden group refers to invalid round 3",
        ),
        (
            forbidden_reversed_rounds,
            "Forbidden group has its first round 2 after its last round 1",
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


def test_matching_and_future_byes_are_valid() -> None:
    """Byes may repeat a result or refer to a round without results."""
    subject = tournament()
    subject.rounds = 3
    subject.players[1].rounds[1] = RoundResult(0, None, Result.HALF_POINT_BYE)
    subject.players[1].points = 0.5
    subject.byes = [Bye(2, 2, Result.HALF_POINT_BYE), Bye(1, 3)]
    validate(subject)


@pytest.mark.parametrize(
    ("bye", "message"),
    [
        (Bye(1, 1), "does not match the round result"),
        (Bye(2, 2, Result.HALF_POINT_BYE), "does not match the round result"),
        (Bye(1, 3), "refers to invalid round 3"),
        (Bye(9, 1), "refers to unknown starting number '9'"),
    ],
)
def test_wrong_byes_are_reported(bye: Bye, message: str) -> None:
    """Byes must agree with the players and their results."""
    subject = tournament()
    subject.byes = [bye]
    with pytest.raises(ConsistencyError, match=message):
        validate(subject)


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
