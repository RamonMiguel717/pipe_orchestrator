"""D-17 — a CLI mostra horários no fuso da máquina, com o deslocamento."""

from __future__ import annotations

import re
from datetime import UTC, datetime

from pipeorc.cli.main import _local


def test_api_time_shown_in_local_zone_with_offset():
    shown = _local("2026-12-07T18:04:05.123Z")
    expected = datetime(2026, 12, 7, 18, 4, 5, tzinfo=UTC).astimezone()
    assert shown.startswith(f"{expected:%d/%m/%Y %H:%M:%S} (")
    assert re.fullmatch(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2} \([+-]\d{2}:\d{2}\)", shown)


def test_naive_time_is_utc_and_empty_or_odd_values_pass_through():
    assert _local("2026-12-07T18:04:05") == _local("2026-12-07T18:04:05Z")
    assert _local(None) == "-" and _local("") == "-"
    assert _local("amanhã") == "amanhã"
