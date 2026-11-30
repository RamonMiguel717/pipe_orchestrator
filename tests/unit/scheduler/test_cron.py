"""Cron e fusos (S2-01, S2-03)."""

from __future__ import annotations

from datetime import datetime

import pytest

from pipeorc.server.scheduler import cron


def test_validate_messages_in_ptbr():
    cron.validate("0 6 * * *", "UTC")
    cron.validate("*/15 8-18 * * 1-5", "America/Sao_Paulo")
    cron.validate("0 6 * * *", "local")
    with pytest.raises(cron.ScheduleError, match="Expressão cron inválida"):
        cron.validate("toda manhã", "UTC")
    with pytest.raises(cron.ScheduleError, match="5 campos"):
        cron.validate("0 0 6 * * *", "UTC")  # 6 campos não são aceitos
    with pytest.raises(cron.ScheduleError, match="Fuso horário desconhecido"):
        cron.validate("0 6 * * *", "Marte/Olimpo")
    with pytest.raises(cron.ScheduleError, match="disparos perdidos"):
        cron.validate("0 6 * * *", "UTC", missed_policy="sempre")
    with pytest.raises(cron.ScheduleError, match="sobreposição"):
        cron.validate("0 6 * * *", "UTC", overlap_policy="paralelo")


def test_next_after_respects_timezone():
    after = datetime(2026, 11, 25, 0, 0)
    assert cron.next_after("0 6 * * *", "UTC", after) == datetime(2026, 11, 25, 6, 0)
    # 06:00 em São Paulo (UTC-3) = 09:00 UTC
    assert cron.next_after("0 6 * * *", "America/Sao_Paulo", after) == datetime(2026, 11, 25, 9, 0)
    # estritamente depois
    assert cron.next_after("0 6 * * *", "UTC", datetime(2026, 11, 25, 6, 0)) == datetime(2026, 11, 26, 6, 0)


def test_fires_between_counts_all_and_keeps_latest():
    first = datetime(2026, 11, 1, 6, 0)
    fires, total = cron.fires_between("0 6 * * *", "UTC", first, datetime(2026, 11, 10, 7, 0), cap=3)
    assert total == 10
    assert fires == [datetime(2026, 11, 8, 6), datetime(2026, 11, 9, 6), datetime(2026, 11, 10, 6)]
    assert cron.fires_between("0 6 * * *", "UTC", first, datetime(2026, 11, 1, 5, 0))[1] == 0


def test_upcoming():
    out = cron.upcoming("30 12 * * 1", "UTC", datetime(2026, 11, 25, 0, 0), 2)  # segundas 12:30
    assert out == [datetime(2026, 11, 30, 12, 30), datetime(2026, 12, 7, 12, 30)]
