"""S0-08 — canonicalização determinística e hash estável."""

from __future__ import annotations

import json

from pipeorc.ir import PipelineIR, canonical_json, ir_hash


def _ir(tasks_order):
    tasks = {
        "b": {
            "id": "b",
            "type": "step",
            "inputs": {"x": "a"},
            "after": ["c", "a"],
            "code": {"entrypoint": "b", "kind": "inline", "source": "def b(x): pass"},
        },
        "a": {
            "id": "a",
            "type": "extract",
            "code": {"kind": "inline", "source": "def a(): pass", "entrypoint": "a"},
        },
        "c": {
            "id": "c",
            "type": "test",
            "code": {"kind": "inline", "source": "def c(): pass", "entrypoint": "c"},
        },
    }
    return PipelineIR.model_validate(
        {
            "tasks": [tasks[k] for k in tasks_order],
            "pipeline": {"source": {"kind": "builder"}, "name": "p"},
            "ir_version": "0.1",
        }
    )


def test_same_hash_regardless_of_order():
    a, b = _ir(["b", "a", "c"]), _ir(["a", "c", "b"])
    assert canonical_json(a) == canonical_json(b)
    assert ir_hash(a) == ir_hash(b)
    assert len(ir_hash(a)) == 64


def test_canonical_json_sorted_and_compact():
    text = canonical_json(_ir(["a", "b", "c"]))
    data = json.loads(text)
    assert [t["id"] for t in data["tasks"]] == ["a", "b", "c"]
    assert data["tasks"][1]["after"] == ["a", "c"]
    assert text == json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    assert list(data.keys()) == sorted(data.keys())


def test_defaults_are_materialized():
    data = json.loads(canonical_json(_ir(["a"])))
    t = data["tasks"][0]
    assert (
        t["retries"] == 0
        and t["timeout_s"] is None
        and t["executor"] == {"kind": "local"}
        and t["params"] == {}
    )


def test_hash_changes_with_content():
    base = _ir(["a", "b", "c"])
    changed = base.model_copy(deep=True)
    changed.tasks[0].retries = 3
    assert ir_hash(base) != ir_hash(changed)
