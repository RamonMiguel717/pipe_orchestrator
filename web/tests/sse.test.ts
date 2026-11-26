import { describe, expect, it } from "vitest";
import { SseParser } from "../src/api/sse";

describe("SseParser", () => {
  it("reassembles an event split across arbitrary chunks", () => {
    const parser = new SseParser();
    const chunks = ["id: 7\nev", "ent: run.st", 'ate\ndata: {"run_id":"r1","st', 'ate":"RUNNING"}\n', "\n"];
    const events = chunks.flatMap((chunk) => parser.feed(chunk));
    expect(events).toHaveLength(1);
    expect(events[0]).toEqual({ id: "7", event: "run.state", data: '{"run_id":"r1","state":"RUNNING"}' });
  });

  it("ignores comment lines such as heartbeat pings", () => {
    const parser = new SseParser();
    expect(parser.feed(": ping\n\n")).toEqual([]);
    expect(parser.feed(": ping\n: ping\n\n")).toEqual([]);
    const events = parser.feed(": ping\nevent: end\ndata: SUCCESS\n\n");
    expect(events).toEqual([{ id: null, event: "end", data: "SUCCESS" }]);
  });

  it("joins multi-line data with newlines (log.snapshot)", () => {
    const parser = new SseParser();
    const events = parser.feed("event: log.snapshot\ndata: linha 1\ndata: linha 2\ndata: \ndata: linha 4\n\n");
    expect(events).toHaveLength(1);
    expect(events[0]?.event).toBe("log.snapshot");
    expect(events[0]?.data).toBe("linha 1\nlinha 2\n\nlinha 4");
  });

  it("parses several events in one chunk and keeps the last event id", () => {
    const parser = new SseParser();
    const events = parser.feed(
      "id: 1\nevent: task.state\ndata: a\n\nid: 2\nevent: attempt.state\ndata: b\n\nevent: end\ndata: SUCCESS\n\n",
    );
    expect(events.map((e) => e.event)).toEqual(["task.state", "attempt.state", "end"]);
    expect(events.map((e) => e.id)).toEqual(["1", "2", "2"]);
  });

  it("accepts CRLF line endings and a field without a value", () => {
    const parser = new SseParser();
    const events = parser.feed("event: end\r\ndata\r\n\r\n");
    expect(events).toEqual([{ id: null, event: "end", data: "" }]);
  });

  it("defaults the event name to message and strips one leading space only", () => {
    const parser = new SseParser();
    const events = parser.feed("data:  two spaces\n\n");
    expect(events).toEqual([{ id: null, event: "message", data: " two spaces" }]);
  });

  it("does not dispatch an incomplete trailing event", () => {
    const parser = new SseParser();
    expect(parser.feed("event: log\ndata: partial")).toEqual([]);
    expect(parser.end()).toEqual([]);
  });

  it("dispatches an event that has only a name (end without data)", () => {
    const parser = new SseParser();
    expect(parser.feed("event: end\n\n")).toEqual([{ id: null, event: "end", data: "" }]);
  });

  it("handles the real server format for log events", () => {
    const parser = new SseParser();
    const payload = JSON.stringify({ id: 12, kind: "log", run_id: "r", task_id: "t", attempt: 1, line: "olá" });
    const events = parser.feed(`id: 12\nevent: log\ndata: ${payload}\n\n`);
    expect(events).toHaveLength(1);
    expect(JSON.parse(events[0]!.data)).toMatchObject({ kind: "log", line: "olá" });
  });
});
