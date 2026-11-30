"""Cron e fusos. No banco os horários ficam em UTC sem fuso; o cálculo é feito no fuso do agendamento."""

from __future__ import annotations

from datetime import UTC, datetime, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from croniter import croniter

from pipeorc.i18n import t

MISSED_POLICIES = ("skip", "run_once", "run_all")
OVERLAP_POLICIES = ("skip", "queue")
LOCAL_TZ = "local"


class ScheduleError(ValueError):
    pass


def resolve_tz(name: str) -> tzinfo:
    if name == LOCAL_TZ:
        local = datetime.now().astimezone().tzinfo
        assert local is not None
        return local
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise ScheduleError(t("schedule.bad_tz", tz=name)) from None


def validate(cron: str, tz: str, missed_policy: str = "skip", overlap_policy: str = "skip") -> None:
    if len(cron.split()) != 5 or not croniter.is_valid(cron):
        raise ScheduleError(t("schedule.bad_cron", cron=cron))
    resolve_tz(tz)
    if missed_policy not in MISSED_POLICIES:
        raise ScheduleError(
            t("schedule.bad_missed", value=missed_policy, accepted=", ".join(MISSED_POLICIES))
        )
    if overlap_policy not in OVERLAP_POLICIES:
        raise ScheduleError(
            t("schedule.bad_overlap", value=overlap_policy, accepted=", ".join(OVERLAP_POLICIES))
        )


def to_naive_utc(dt: datetime) -> datetime:
    return dt.astimezone(UTC).replace(tzinfo=None)


def from_naive_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC)


def next_after(cron: str, tz: str, after: datetime) -> datetime:
    """Próximo disparo estritamente depois de `after` (UTC sem fuso)."""
    base = from_naive_utc(after).astimezone(resolve_tz(tz))
    nxt: datetime = croniter(cron, base).get_next(datetime)
    return to_naive_utc(nxt)


def fires_between(
    cron: str, tz: str, first: datetime, until: datetime, cap: int = 10_000
) -> tuple[list[datetime], int]:
    """Disparos de `first` (inclusive, já é um disparo) até `until` (inclusive). Devolve (lista, total).

    A lista guarda no máximo `cap` itens, sempre os mais recentes; `total` conta todos.
    """
    fires: list[datetime] = []
    total = 0
    current = first
    while current <= until:
        total += 1
        fires.append(current)
        if len(fires) > cap:
            fires.pop(0)
        current = next_after(cron, tz, current)
        if total > 1_000_000:  # proteção contra laços patológicos
            break
    return fires, total


def upcoming(cron: str, tz: str, now: datetime, count: int = 3) -> list[datetime]:
    out: list[datetime] = []
    current = now
    for _ in range(count):
        current = next_after(cron, tz, current)
        out.append(current)
    return out
