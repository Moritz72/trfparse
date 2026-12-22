# trfparse

[![CI](https://github.com/Moritz72/trfparse/actions/workflows/ci.yml/badge.svg)](https://github.com/Moritz72/trfparse/actions/workflows/ci.yml)
[![Python 3.11](https://img.shields.io/badge/python-3.11+-blue)](https://img.shields.io/badge/python-3.11+-blue)
[![uv](https://img.shields.io/badge/dependency%20manager-uv-blue)](https://github.com/astral-sh/uv)
[![Ruff](https://img.shields.io/badge/linting-ruff-blue)](https://github.com/astral-sh/ruff)
[![ty](https://img.shields.io/badge/type--checking-ty-blue)](https://github.com/astral-sh/ty)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A simple Python package to read and write FIDE tournament report files into one shared Python representation.
The supported formats are [TRF26](https://handbook.fide.com/files/handbook/TRF26.pdf) and [TRF(x)](https://www.rrweb.org/javafo/aum/JaVaFo2_AUM.htm).

## Usage

```python
from pathlib import Path

from trfparse import dump, load, Format

tournament_26 = load(Path("tournament.trf"))
dump(tournament_26, Path("tournament.trf"))

tournament_16 = load(Path("tournament.trfx"))
dump(tournament_16, Path("tournament.trfx"), Format.TRFX)
```

## Scope

- Header records, players with their round results, and team rosters (`013` / `310`).
- Scoring system (`XXS` / `162`), accelerations (`XXA` / `250`), forbidden pairs (`XXP` / `260`), byes and absences (`XXZ` / `240`), number of rounds (`XXR` / `142`) and initial colour (`XXC white1|black1` / `152`).
- TRF(x) only: `XXC rank`; it is ignored when writing TRF26.
- `XXZ` is read as a zero-point bye in the next round of the player, that is, the round after their last recorded one. It is never written.
- When writing TRF(x), upcoming byes go into the round results and are added to the points. Upcoming team byes cannot be written.
- Everything else is skipped on reading, including comments, `162` symbol `X`, match points of `250`, national rating records, `172`, `362`, and the other team records (`299`, `300`, `320`, `330`, `801`, `802`).
- Dates are kept as the text of the file, so TRF(x) dates in `YY/MM/DD` are not converted to the `YYYY/MM/DD` of TRF26.
- Trailing rounds without any data are not kept.
- Writing raises `TrfError` where a format cannot express the data, for example forbidden groups limited to certain rounds in TRF(x).

## Validation

`loads` only checks the syntax of a file. `validate(tournament)` additionally raises a `ConsistencyError` if the players contradict each other:

- a player has more results than the tournament has rounds (skipped if the number of rounds is unknown),
- the starting numbers are not 1 to the number of players,
- a played game has no opponent or colour, a bye has a colour or an opponent, an opponent number is negative, or a player is their own opponent,
- the points of a player differ from the sum over their results, using the scoring system of the tournament (blank results count as nothing),
- the opponents disagree on a game: the opponent is unknown, has no entry, names somebody else, reports an incompatible result, or has the same colour. Games without an opponent, such as unopposed forfeits, and byes are not checked,
- a team lists a player that does not exist,
- a bye refers to an invalid round or an unknown starting number, or differs from the result of that round (rounds without results yet are fine; in team tournaments the results are not compared),
- an acceleration refers to a round below 1 or beyond the number of rounds (the upper limit is skipped if the number of rounds is unknown), or to a starting number that is neither a player nor a team,
- a forbidden group refers to an unknown starting number or an invalid round, or its first round is after its last round.
