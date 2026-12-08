"""Cliente HTTP da API aberta (usado pela CLI e disponível ao SDK)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import httpx


class ApiClientError(Exception):
    def __init__(self, status: int, code: str, message: str, details: list[dict[str, Any]] | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details or []


class ServerUnavailable(Exception):
    pass


@dataclass
class SseEvent:
    event: str
    data: str
    id: int | None = None

    def json(self) -> dict[str, Any]:
        return json.loads(self.data)


def iter_sse(lines: Iterator[str]) -> Iterator[SseEvent]:
    event: str = "message"
    data: list[str] = []
    ev_id: int | None = None
    for raw in lines:
        line = raw.rstrip("\r\n")
        if line == "":
            if data:
                yield SseEvent(event, "\n".join(data), ev_id)
            event, data, ev_id = "message", [], None
        elif line.startswith(":"):
            continue
        elif line.startswith("event:"):
            event = line[6:].strip()
        elif line.startswith("data:"):
            data.append(line[5:].lstrip(" "))
        elif line.startswith("id:"):
            try:
                ev_id = int(line[3:].strip())
            except ValueError:
                ev_id = None
    if data:
        yield SseEvent(event, "\n".join(data), ev_id)


@dataclass
class ApiClient:
    base_url: str
    token: str | None = None
    timeout: float = 30.0
    _client: httpx.Client = field(init=False, repr=False)

    def __post_init__(self) -> None:
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        self._client = httpx.Client(
            base_url=self.base_url.rstrip("/") + "/api/v1", headers=headers, timeout=self.timeout
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> ApiClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    # -------------------------------------------------------------- base
    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        try:
            r = self._client.request(method, path, **kwargs)
        except httpx.ConnectError as e:
            raise ServerUnavailable(str(e)) from None
        if r.status_code >= 400:
            try:
                err = r.json()["error"]
            except (ValueError, KeyError):
                raise ApiClientError(r.status_code, "http_error", r.text[:300]) from None
            raise ApiClientError(
                r.status_code, err.get("code", "error"), err.get("message", ""), err.get("details")
            )
        return r

    def _json(self, method: str, path: str, **kwargs: Any) -> Any:
        r = self._request(method, path, **kwargs)
        return r.json() if r.content else None

    # -------------------------------------------------------------- saúde
    def health(self) -> dict[str, Any]:
        return self._json("GET", "/health")

    def info(self) -> dict[str, Any]:
        return self._json("GET", "/info")

    # -------------------------------------------------------------- pipelines
    def register(self, ir: dict[str, Any]) -> dict[str, Any]:
        return self._json("POST", "/pipelines:register", json=ir)

    def list_pipelines(self) -> list[dict[str, Any]]:
        return self._json("GET", "/pipelines")

    def get_pipeline(self, ref: str) -> dict[str, Any]:
        return self._json("GET", f"/pipelines/{ref}")

    def versions(self, ref: str) -> list[dict[str, Any]]:
        return self._json("GET", f"/pipelines/{ref}/versions")

    def version_ir(self, ref: str, number: int) -> dict[str, Any]:
        return self._json("GET", f"/pipelines/{ref}/versions/{number}")

    def export(self, ref: str, fmt: str = "yaml", version: int | None = None) -> str:
        params: dict[str, Any] = {"format": fmt}
        if version is not None:
            params["version"] = version
        return self._request("GET", f"/pipelines/{ref}/export", params=params).text

    def delete_pipeline(self, ref: str) -> None:
        self._request("DELETE", f"/pipelines/{ref}")

    # -------------------------------------------------------------- runs
    def create_run(
        self,
        pipeline: str,
        params: dict[str, Any] | None = None,
        version: int | None = None,
        trigger: str = "api",
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"pipeline": pipeline, "params": params or {}, "trigger": trigger}
        if version is not None:
            body["version"] = version
        return self._json("POST", "/runs", json=body)

    def get_run(self, run_id: str) -> dict[str, Any]:
        return self._json("GET", f"/runs/{run_id}")

    def list_runs(self, **params: Any) -> dict[str, Any]:
        return self._json("GET", "/runs", params={k: v for k, v in params.items() if v is not None})

    def tasks(self, run_id: str) -> list[dict[str, Any]]:
        return self._json("GET", f"/runs/{run_id}/tasks")

    def logs(self, run_id: str, task_id: str, attempt: int = 1, tail: int | None = None) -> str:
        params = {"tail": tail} if tail else None
        return self._request(
            "GET", f"/runs/{run_id}/tasks/{task_id}/attempts/{attempt}/logs", params=params
        ).text

    def cancel_run(self, run_id: str) -> dict[str, Any]:
        return self._json("POST", f"/runs/{run_id}:cancel")

    def prune_runs(
        self, *, days: int | None = None, keep: int | None = None, dry_run: bool = False
    ) -> dict[str, Any]:
        return self._json("POST", "/runs:prune", json={"days": days, "keep": keep, "dry_run": dry_run})

    def patch_pipeline(self, ref: str, **changes: Any) -> dict[str, Any]:
        return self._json("PATCH", f"/pipelines/{ref}", json=changes)

    # -------------------------------------------------------------- agendamentos
    def list_schedules(self, pipeline: str | None = None) -> list[dict[str, Any]]:
        return self._json("GET", "/schedules", params={"pipeline": pipeline} if pipeline else None)

    def create_schedule(self, body: dict[str, Any]) -> dict[str, Any]:
        return self._json("POST", "/schedules", json=body)

    def update_schedule(self, schedule_id: str, changes: dict[str, Any]) -> dict[str, Any]:
        return self._json("PATCH", f"/schedules/{schedule_id}", json=changes)

    def delete_schedule(self, schedule_id: str) -> None:
        self._request("DELETE", f"/schedules/{schedule_id}")

    def preview_schedule(self, cron: str, timezone: str = "local") -> dict[str, Any]:
        return self._json("GET", "/schedules:preview", params={"cron": cron, "timezone": timezone})

    # -------------------------------------------------------------- segredos e tokens
    def set_secret(self, name: str, value: str) -> bool:
        """Devolve True quando o segredo foi criado (False quando atualizado)."""
        r = self._request("PUT", f"/secrets/{name}", json={"value": value})
        return r.status_code == 201

    def list_secrets(self) -> list[dict[str, Any]]:
        return self._json("GET", "/secrets")

    def delete_secret(self, name: str) -> None:
        self._request("DELETE", f"/secrets/{name}")

    def create_token(self, label: str = "") -> dict[str, Any]:
        return self._json("POST", "/tokens", json={"label": label})

    def list_tokens(self, include_revoked: bool = False) -> list[dict[str, Any]]:
        return self._json("GET", "/tokens", params={"include_revoked": str(include_revoked).lower()})

    def revoke_token(self, token_id: str) -> dict[str, Any]:
        return self._json("POST", f"/tokens/{token_id}:revoke")

    # -------------------------------------------------------------- alertas, gatilhos e métricas
    def alert_channels(self) -> list[dict[str, Any]]:
        return self._json("GET", "/alert-channels")

    def list_alerts(self, ref: str) -> list[dict[str, Any]]:
        return self._json("GET", f"/pipelines/{ref}/alerts")

    def create_alert(self, ref: str, channel: str, target: str, enabled: bool = True) -> dict[str, Any]:
        body = {"channel": channel, "target": target, "enabled": enabled}
        return self._json("POST", f"/pipelines/{ref}/alerts", json=body)

    def delete_alert(self, ref: str, rule_id: str) -> None:
        self._request("DELETE", f"/pipelines/{ref}/alerts/{rule_id}")

    def test_alert(self, rule_id: str) -> dict[str, Any]:
        return self._json("POST", f"/alerts/{rule_id}:test")

    def run_alerts(self, run_id: str) -> list[dict[str, Any]]:
        return self._json("GET", f"/runs/{run_id}/alerts")

    def list_triggers(self, ref: str) -> list[dict[str, Any]]:
        return self._json("GET", f"/pipelines/{ref}/triggers")

    def create_trigger(self, ref: str, body: dict[str, Any]) -> dict[str, Any]:
        return self._json("POST", f"/pipelines/{ref}/triggers", json=body)

    def delete_trigger(self, ref: str, trigger_id: str) -> None:
        self._request("DELETE", f"/pipelines/{ref}/triggers/{trigger_id}")

    def metrics(self, ref: str | None = None, last: int = 50) -> dict[str, Any]:
        path = f"/pipelines/{ref}/metrics" if ref else "/metrics"
        return self._json("GET", path, params={"last": last})

    # -------------------------------------------------------------- fluxos
    def stream(
        self, path: str, params: dict[str, Any] | None = None, last_event_id: int | None = None
    ) -> Iterator[SseEvent]:
        headers = {"Last-Event-ID": str(last_event_id)} if last_event_id is not None else None
        try:
            with self._client.stream(
                "GET", path, params=params, headers=headers, timeout=httpx.Timeout(self.timeout, read=None)
            ) as r:
                if r.status_code >= 400:
                    r.read()
                    err = r.json().get("error", {})
                    raise ApiClientError(r.status_code, err.get("code", "error"), err.get("message", ""))
                yield from iter_sse(r.iter_lines())
        except httpx.ConnectError as e:
            raise ServerUnavailable(str(e)) from None

    def run_events(self, run_id: str, include_logs: bool = True, replay: bool = True) -> Iterator[SseEvent]:
        """Eventos de um run. Com replay=True pede o histórico recente desde o início (Last-Event-ID: 0),
        para não perder as transições que aconteceram antes de a conexão abrir."""
        return self.stream(
            "/events",
            {"run": run_id, "include_logs": str(include_logs).lower()},
            last_event_id=0 if replay else None,
        )

    def log_stream(self, run_id: str, task_id: str, attempt: int = 1) -> Iterator[SseEvent]:
        return self.stream(f"/runs/{run_id}/tasks/{task_id}/attempts/{attempt}/logs/stream")
