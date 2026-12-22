from dataclasses import replace
from pathlib import Path

import pytest

from trfparse import (
    Acceleration,
    Bye,
    Color,
    ForbiddenGroup,
    Format,
    Player,
    Result,
    RoundResult,
    Team,
    Tournament,
    TrfError,
    dump,
    dumps,
    load,
    loads,
)

PLAYER_PREFIX = (
    "001    1 m GM Mustermann, Max                   "
    "2700 GER     1234567 "
    "1990/01/01  1.5    1"
)
SAME_PLAYER = Player(
    1, "Mustermann, Max", "m", "GM", 2700, "GER", 1234567, "1990/01/01", 1.5, 1
)


def text_of(*rows: str) -> str:
    """Join rows into the text of a file."""
    return "".join(f"{row}\n" for row in rows)


def unix(text: str) -> str:
    """Convert the line endings of written files for easy comparison."""
    return text.replace("\r\n", "\n")


def player_line(*rounds: str) -> str:
    """Build a player record whose rounds are given as 8 character chunks."""
    return PLAYER_PREFIX.ljust(91) + "  ".join(rounds)


def ordered(tournament: Tournament) -> Tournament:
    """Sort the accelerations, whose order is not preserved between formats."""
    tournament.accelerations.sort(
        key=lambda acceleration: (acceleration.number, acceleration.round_number)
    )
    return tournament


def full_tournament() -> Tournament:
    """Build a tournament that uses every part both formats can represent."""
    return Tournament(
        name="Test Open",
        city="Berlin",
        federation="GER",
        start_date="2026/01/01",
        end_date="2026/01/03",
        player_count=2,
        rated_player_count=2,
        team_count=1,
        tournament_type="Swiss",
        chief_arbiter="Doe, Jane",
        deputy_arbiters=["First Deputy", "Second Deputy"],
        time_control="90 min + 30 s",
        round_dates=["26/01/01", "26/01/02", "26/01/03"],
        rounds=3,
        initial_color=Color.WHITE,
        pairing_controller="trfparse 0.1",
        encoded_tournament_type="FIDE_DUTCH_2025",
        tie_breaks="BH-C1,BH",
        standings_tie_breaks="PTS,BH",
        encoded_time_control="5400+30",
        board_colors="WBWB",
        scoring={
            "WW": 3.0,
            "BW": 3.0,
            "FW": 3.0,
            "FPB": 3.0,
            "WD": 1.0,
            "BD": 1.0,
            "HPB": 1.0,
        },
        players=[
            Player(
                1,
                "Mustermann, Max",
                "m",
                "GM",
                2700,
                "GER",
                1234567,
                "1990/01/01",
                4.0,
                1,
                [
                    RoundResult(2, Color.WHITE, Result.WIN),
                    RoundResult(0, None, Result.HALF_POINT_BYE),
                    RoundResult(3, Color.BLACK, Result.DRAW),
                ],
            ),
            Player(
                2,
                "Doe, Jane",
                "w",
                "",
                2500,
                "USA",
                None,
                "",
                0.0,
                2,
                [RoundResult(1, Color.BLACK, Result.LOSS)],
            ),
        ],
        teams=[Team(1, "Team One", [1, 2])],
        accelerations=[
            Acceleration(1, 1, 1.0),
            Acceleration(2, 1, 1.0),
            Acceleration(1, 2, 0.5),
        ],
        forbidden_groups=[ForbiddenGroup((1, 2), 1, 3)],
    )


@pytest.mark.parametrize("file_format", list(Format))
def test_round_trip(file_format: Format) -> None:
    """Writing and reading back gives the same tournament."""
    tournament = full_tournament()
    if file_format is Format.TRFX:
        tournament.forbidden_groups = [ForbiddenGroup((1, 2))]
    assert ordered(loads(dumps(tournament, file_format))) == ordered(tournament)


def test_formats_share_one_representation() -> None:
    """A file converted from one format to the other keeps its content."""
    tournament = full_tournament()
    tournament.forbidden_groups = [ForbiddenGroup((1, 2))]
    converted = loads(dumps(loads(dumps(tournament, Format.TRFX)), Format.TRF26))
    assert converted.players == tournament.players
    assert converted.scoring == tournament.scoring
    assert ordered(converted).accelerations == ordered(tournament).accelerations
    assert converted.forbidden_groups == [ForbiddenGroup((1, 2), 1, 3)]


def test_header_records() -> None:
    """Every record of the tournament section is read."""
    text = text_of(
        "012 Test Open",
        "022 Berlin",
        "032 GER",
        "042 2026/01/01",
        "052 2026/01/09",
        "062 20",
        "072 18",
        "082 4",
        "092 Swiss",
        "102 Doe, Jane",
        "112 First Deputy",
        "112 Second Deputy",
        "122 90 min + 30 s",
        "132".ljust(91) + "26/01/01  26/01/02",
        "142 9",
        "152 B",
        "182 Pairing program 1.0",
        "192 FIDE_DUTCH_2025",
        "202 BH-C1,BH",
        "212 PTS,BH",
        "222 5400+30",
        "352 WBWB",
    )
    assert loads(text) == Tournament(
        name="Test Open",
        city="Berlin",
        federation="GER",
        start_date="2026/01/01",
        end_date="2026/01/09",
        player_count=20,
        rated_player_count=18,
        team_count=4,
        tournament_type="Swiss",
        chief_arbiter="Doe, Jane",
        deputy_arbiters=["First Deputy", "Second Deputy"],
        time_control="90 min + 30 s",
        round_dates=["26/01/01", "26/01/02"],
        rounds=9,
        initial_color=Color.BLACK,
        pairing_controller="Pairing program 1.0",
        encoded_tournament_type="FIDE_DUTCH_2025",
        tie_breaks="BH-C1,BH",
        standings_tie_breaks="PTS,BH",
        encoded_time_control="5400+30",
        board_colors="WBWB",
    )


def test_player_record() -> None:
    """The static part of a player record is read by column."""
    assert loads(player_line()).players == [SAME_PLAYER]


def test_player_with_missing_values() -> None:
    """Blank rating, FIDE number and rank are None."""
    line = "001   12 w    Doe, Jane"
    assert loads(line).players == [Player(12, "Doe, Jane", "w", rank=None)]


@pytest.mark.parametrize(
    ("chunk", "expected"),
    [
        ("0002 w 1", RoundResult(2, Color.WHITE, Result.WIN)),
        ("0003 b =", RoundResult(3, Color.BLACK, Result.DRAW)),
        ("0004 w 0", RoundResult(4, Color.WHITE, Result.LOSS)),
        ("0005 b +", RoundResult(5, Color.BLACK, Result.FORFEIT_WIN)),
        ("0006 w -", RoundResult(6, Color.WHITE, Result.FORFEIT_LOSS)),
        ("0007 b W", RoundResult(7, Color.BLACK, Result.UNRATED_WIN)),
        ("0008 w d", RoundResult(8, Color.WHITE, Result.UNRATED_DRAW)),
        ("0009 b L", RoundResult(9, Color.BLACK, Result.UNRATED_LOSS)),
        ("0000 - H", RoundResult(0, None, Result.HALF_POINT_BYE)),
        ("0000 - f", RoundResult(0, None, Result.FULL_POINT_BYE)),
        ("0000 - U", RoundResult(0, None, Result.PAIRING_ALLOCATED_BYE)),
        ("0000 - Z", RoundResult(0, None, Result.ZERO_POINT_BYE)),
        ("0010 W  ", RoundResult(10, Color.WHITE, None)),
        ("     -  ", RoundResult()),
    ],
)
def test_round_codes(chunk: str, expected: RoundResult) -> None:
    """Each result code, colour and blank field has a representation."""
    assert loads(player_line(chunk)).players[0].rounds == [expected]


def test_rounds_keep_their_position() -> None:
    """An empty round between two played rounds is kept."""
    rounds = loads(player_line("0002 w 1", "     -  ", "0003 b =")).players[0].rounds
    assert rounds == [
        RoundResult(2, Color.WHITE, Result.WIN),
        RoundResult(),
        RoundResult(3, Color.BLACK, Result.DRAW),
    ]


@pytest.mark.parametrize("file_format", list(Format))
def test_player_record_is_written_by_column(file_format: Format) -> None:
    """The writer reproduces a player record exactly."""
    line = player_line("   2 w 1", "0000 - H")
    assert unix(dumps(loads(line), file_format)) == text_of(line)


def test_team_records() -> None:
    """Both team records are read and written in their own format."""
    old = text_of("013 " + "Team One".ljust(32) + "   1    2    3")
    new = text_of(
        f"310 {1:>3} {'India':<32} {'IND':<5} "
        f"{2486:>6} {15.0:>6.1f} {28.0:>6.1f} "
        f"{11:>3}  {1:>4} {5:>4}",
    )
    assert loads(old).teams == [Team(1, "Team One", [1, 2, 3])]
    assert loads(new).teams == [Team(1, "India", [1, 5], "IND", 2486, 15.0, 28.0, 11)]
    assert unix(dumps(loads(old), Format.TRFX)) == old
    assert unix(dumps(loads(new), Format.TRF26)) == new


def test_old_teams_are_numbered_by_position() -> None:
    """Records 013 have no number, so the order of appearance is used."""
    teams = loads(text_of("013 First", "013 Second")).teams
    assert [team.number for team in teams] == [1, 2]
    assert teams[1].name == "Second"


def test_scoring_options() -> None:
    """Shortcuts expand to the codes they cover."""
    expected = {
        "WW": 3.0,
        "BW": 3.0,
        "FW": 3.0,
        "FPB": 3.0,
        "WD": 1.0,
        "BD": 1.0,
        "HPB": 1.0,
        "PAB": 3.0,
    }
    assert loads("XXS PAB=3 D=1 W=3").scoring == expected


def test_scoring_options_override_in_order() -> None:
    """A later code overrides what an earlier shortcut has set."""
    scoring = loads(
        text_of("XXS W=3 D=2 WL=1 BL=1", "XXS PAB=3", "XXS FPB=0 HPB=0 ZPB=0")
    ).scoring
    assert scoring == {
        "WW": 3.0,
        "BW": 3.0,
        "FW": 3.0,
        "FPB": 0.0,
        "WD": 2.0,
        "BD": 2.0,
        "HPB": 0.0,
        "WL": 1.0,
        "BL": 1.0,
        "PAB": 3.0,
        "ZPB": 0.0,
    }


def test_scoring_symbols_of_trf26() -> None:
    """Record 162 reads and writes by symbol."""
    text = text_of("162  W 3.0    D 1.0    P 3.0")
    tournament = loads(text)
    assert tournament.scoring == loads("XXS W=3 D=1 PAB=3").scoring
    assert unix(dumps(tournament, Format.TRF26)) == text


def test_scoring_symbols_without_trfx_equivalent() -> None:
    """The unknown result symbol X is accepted but has no effect."""
    assert loads("162  X 2.0").scoring == {}


def test_standard_scoring_writes_nothing() -> None:
    """The default scoring system needs no record."""
    assert dumps(Tournament(), Format.TRF26) == ""
    assert dumps(Tournament(), Format.TRFX) == ""


def test_scoring_that_needs_several_values_per_symbol_is_refused() -> None:
    """TRF26 has no way to score a win with white differently from a win with black."""
    with pytest.raises(TrfError, match="single symbol"):
        dumps(Tournament(scoring={"WW": 3.0}), Format.TRF26)


def test_acceleration_ranges() -> None:
    """A 250 record applies to every round and player of its ranges (spec example)."""
    tournament = loads(
        text_of("250 00.0 02.0 001 003 0001 0090", "250 00.0 01.0 004 006 0001 0090")
    )
    expected = {
        Acceleration(number, round_number, 2.0)
        for round_number in range(1, 4)
        for number in range(1, 91)
    }
    expected |= {
        Acceleration(number, round_number, 1.0)
        for round_number in range(4, 7)
        for number in range(1, 91)
    }
    assert set(tournament.accelerations) == expected


def test_acceleration_per_player() -> None:
    """An XXA record lists the points of one player round by round."""
    tournament = loads(text_of("XXA    1  1.0  0.5", "XXA    2  0.0       1.0"))
    assert tournament.accelerations == [
        Acceleration(1, 1, 1.0),
        Acceleration(1, 2, 0.5),
        Acceleration(2, 1, 0.0),
        Acceleration(2, 3, 1.0),
    ]


def test_accelerations_are_written_as_ranges() -> None:
    """Consecutive players with equal points share one 250 record in TRF26."""
    tournament = Tournament(
        accelerations=[Acceleration(number, 1, 1.0) for number in (1, 2, 3, 5)]
    )
    assert unix(dumps(tournament, Format.TRF26)) == text_of(
        f"250 {'':4} {1.0:>4.1f} {1:>3} {1:>3} {1:>4} {3:>4}",
        f"250 {'':4} {1.0:>4.1f} {1:>3} {1:>3} {5:>4} {5:>4}",
    )


def test_acceleration_without_points_is_not_written_as_range() -> None:
    """A 250 record must not carry zero points, so those entries are left out."""
    assert (
        dumps(Tournament(accelerations=[Acceleration(1, 1, 0.0)]), Format.TRF26) == ""
    )


def test_forbidden_groups() -> None:
    """The groups of the spec example are read with their rounds."""
    tournament = loads(
        text_of(
            "260 001 002 125 180 184 216",
            "260 001 002 208 222 231",
            "XXP 13 68",
        ),
    )
    assert tournament.forbidden_groups == [
        ForbiddenGroup((125, 180, 184, 216), 1, 2),
        ForbiddenGroup((208, 222, 231), 1, 2),
        ForbiddenGroup((13, 68)),
    ]


def test_forbidden_group_without_rounds_uses_all_rounds_in_trf26() -> None:
    """TRF26 needs round numbers, so the whole tournament is used."""
    tournament = Tournament(rounds=9, forbidden_groups=[ForbiddenGroup((1, 2))])
    assert loads(dumps(tournament, Format.TRF26)).forbidden_groups == [
        ForbiddenGroup((1, 2), 1, 9)
    ]


def test_forbidden_group_without_rounds_needs_the_round_count() -> None:
    """Without the number of rounds there is nothing to write as last round."""
    with pytest.raises(TrfError, match="number of rounds"):
        dumps(Tournament(forbidden_groups=[ForbiddenGroup((1, 2))]), Format.TRF26)


def test_forbidden_group_with_rounds_is_refused_in_trfx() -> None:
    """TRF(x) cannot limit forbidden groups to certain rounds."""
    with pytest.raises(TrfError, match="certain rounds"):
        dumps(Tournament(forbidden_groups=[ForbiddenGroup((1, 2), 1, 3)]), Format.TRFX)


def test_trfx_options() -> None:
    """The JaVaFo records are read."""
    text = text_of("XXC rank black1", "XXR 7", "XXZ 4 9", "XXZ 12")
    tournament = loads(text)
    assert tournament == Tournament(
        rounds=7,
        initial_color=Color.BLACK,
        byes=[Bye(4, 1), Bye(9, 1), Bye(12, 1)],
        use_ranking_id=True,
    )


def test_xxz_is_a_bye_in_the_next_round_of_the_player() -> None:
    """XXZ may precede the players and is merged with the 240 records."""
    tournament = loads(text_of("XXZ 1", "240 Z 002    1", player_line("0000 - H")))
    assert tournament.byes == [Bye(1, 2)]
    assert "240 Z   2    1" in dumps(tournament, Format.TRF26)
    written = dumps(tournament, Format.TRFX)
    assert "XXZ" not in written
    assert loads(written).players[0].rounds[1] == RoundResult(
        result=Result.ZERO_POINT_BYE
    )


def test_byes_are_read_and_written() -> None:
    """240 records hold one type of bye in one round."""
    text = text_of("240 H   3   26   47", "240 F   4    5")
    tournament = loads(text)
    assert tournament.byes == [
        Bye(26, 3, Result.HALF_POINT_BYE),
        Bye(47, 3, Result.HALF_POINT_BYE),
        Bye(5, 4, Result.FULL_POINT_BYE),
    ]
    assert unix(dumps(tournament)) == text


def test_upcoming_byes_become_round_results_in_trfx() -> None:
    """Upcoming byes are written as rounds and counted in the points."""
    tournament = Tournament(
        players=[Player(1, "Doe, Jane")],
        byes=[Bye(1, 3, Result.FULL_POINT_BYE), Bye(1, 1, Result.HALF_POINT_BYE)],
    )
    player = loads(dumps(tournament, Format.TRFX)).players[0]
    assert player == replace(tournament.players[0], points=1.5, rounds=player.rounds)
    assert player.rounds == [
        RoundResult(result=Result.HALF_POINT_BYE),
        RoundResult(),
        RoundResult(result=Result.FULL_POINT_BYE),
    ]
    assert tournament.players == [Player(1, "Doe, Jane")]


def test_recorded_byes_are_not_counted_twice_in_trfx() -> None:
    """A bye that the rounds already show does not change the points."""
    player = Player(
        1, "Doe, Jane", points=0.5, rounds=[RoundResult(result=Result.HALF_POINT_BYE)]
    )
    tournament = Tournament(players=[player], byes=[Bye(1, 1, Result.HALF_POINT_BYE)])
    assert loads(dumps(tournament, Format.TRFX)).players == [player]


@pytest.mark.parametrize(
    "tournament",
    [
        Tournament(byes=[Bye(1, 1)]),
        Tournament(
            players=[Player(1, "Doe, Jane")],
            byes=[Bye(1, 1), Bye(1, 1, Result.HALF_POINT_BYE)],
        ),
        Tournament(
            players=[Player(1, "Doe, Jane")],
            teams=[Team(1, "One", [1])],
            byes=[Bye(1, 1)],
        ),
    ],
)
def test_byes_that_cannot_be_rounds_are_refused(tournament: Tournament) -> None:
    """Unknown players, contradictions and upcoming team byes raise."""
    with pytest.raises(TrfError, match="bye"):
        dumps(tournament, Format.TRFX)


def test_ranking_by_position_is_not_written_as_trf26() -> None:
    """Ranking by position has no TRF26 record."""
    tournament = Tournament(use_ranking_id=True)
    assert dumps(tournament, Format.TRF26) == ""


def test_unsupported_records_are_ignored() -> None:
    """Comments, informative team records and unknown tags do not matter."""
    text = text_of(
        "### a comment",
        "801 03 GEO 19 32.5 FFFF 16 w 11=0 1254",
        "802 3 GEO 19.0 32.5 FPB 4.0 16 w 2.5",
        "299 + 2.0 2.5",
        "",
        "ZZZ unknown",
    )
    assert loads(text) == Tournament()


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("012 Name\n001 abcd", "line 2"),
        (player_line("0001 w Q"), "line 1"),
        ("XXS WW", "line 1"),
        ("XXS XY=1", "unknown scoring code"),
        ("162  W", "line 1"),
        ("XXC fast", "unknown XXC option"),
        ("152 X", "line 1"),
        ("240 U 001    1", "unknown bye type"),
        ("062 many", "line 1"),
    ],
)
def test_invalid_files(text: str, message: str) -> None:
    """Malformed records raise a TrfError that names the line."""
    with pytest.raises(TrfError, match=message):
        loads(text)


def test_values_that_do_not_fit_are_refused() -> None:
    """A starting rank with five digits cannot be written."""
    with pytest.raises(TrfError, match="does not fit"):
        dumps(Tournament(players=[Player(12345, "Doe, Jane")]), Format.TRFX)


def test_long_names_are_cut() -> None:
    """Names are cut to their 33 columns."""
    tournament = Tournament(players=[Player(1, "x" * 40)])
    assert loads(dumps(tournament, Format.TRFX)).players[0].name == "x" * 33


@pytest.mark.parametrize("file_format", list(Format))
def test_files(tmp_path: Path, file_format: Format) -> None:
    """Files are written with CR LF line ends and read back."""
    path = tmp_path / "tournament.trf"
    tournament = full_tournament()
    tournament.forbidden_groups = []
    dump(tournament, path, file_format)
    assert path.read_bytes().endswith(b"\r\n")
    assert ordered(load(path)) == ordered(tournament)


def test_byte_order_mark_is_skipped(tmp_path: Path) -> None:
    """Files saved with a UTF-8 byte order mark can be read."""
    path = tmp_path / "tournament.trfx"
    path.write_bytes("\ufeff012 Zürich Open\r\n".encode())
    assert load(path).name == "Zürich Open"


def test_opponent_numbers_with_five_digits_are_refused() -> None:
    """A round field is four digits wide and must not spill into the colour."""
    player = Player(
        1, "Doe, Jane", rounds=[RoundResult(12345, Color.WHITE, Result.WIN)]
    )
    with pytest.raises(TrfError, match="does not fit"):
        dumps(Tournament(players=[player]), Format.TRFX)


def test_whole_number_points_are_written_with_a_decimal() -> None:
    """Points typed as integers still end up in the 11.5 format."""
    tournament = Tournament(players=[Player(1, "Doe, Jane", points=3)])
    assert " 3.0" in dumps(tournament, Format.TRFX)


def test_xxs_loss_shortcut_covers_byes_and_forfeits() -> None:
    """In XXS, L stands for WL, BL, ZPB and FL."""
    assert loads("XXS L=0.5").scoring == {"WL": 0.5, "BL": 0.5, "ZPB": 0.5, "FL": 0.5}
    assert loads("162  L 0.5").scoring == {"WL": 0.5, "BL": 0.5}


@pytest.mark.parametrize("option", ["A=1.0", "P=1.0", "X=1.0"])
def test_xxs_rejects_symbols_of_trf26(option: str) -> None:
    """Only the XXS shortcuts are accepted in XXS records."""
    with pytest.raises(TrfError, match="unknown scoring code"):
        loads(f"XXS {option}")


def test_blank_counts_are_missing() -> None:
    """A count record without a value does not make the file invalid."""
    assert loads("062 \n072\n") == Tournament()


def test_indented_records_are_read() -> None:
    """Leading whitespace in front of a record is skipped."""
    assert loads("  XXR 3\n") == loads("XXR 3\n")
