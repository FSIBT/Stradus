"""Functions to parse the answers of the laser."""

import re
from collections.abc import Sequence


def parse_output(input: str | None) -> list[str] | None:
    """Return the values of an answer of the laser, e.g. ``["50.0"]`` for
    ``?LP=50.0``.

    The first line of an answer is empty and the last one has no data. Lines
    without a value are skipped. Returns None if there is no answer.
    """
    if input is None:
        return None

    return [
        line.split("=", 1)[1].strip()
        for line in input.splitlines()[1:-1]
        if "=" in line
    ]


def verify_result(input: str, command: Sequence[str]) -> bool:
    """Check that an answer belongs to the given commands.

    Only complete names count: an answer to ``?LPS`` is not one to ``?LP``.
    """
    return all(re.search(re.escape(cmd) + r"(?![A-Za-z])", input) for cmd in command)
