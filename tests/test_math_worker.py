from __future__ import annotations

from io import BytesIO, StringIO
import json
from pathlib import Path
import socket
import sys
from types import SimpleNamespace

import pytest
from pytest_mock import MockerFixture

from takumi_py.math import _worker

_REQUEST = {
    "op": "typeset",
    "bundle_path": "unused.js",
    "tex": "x",
    "display": False,
    "extensions": ["mhchem"],
    "font_size_px": 20,
    "ex_ratio": 0.5,
    "timeout_sec": 2,
    "memory_limit_bytes": 1024,
    "max_svg_bytes": 128,
}
_RESULT = {"svg": "<svg/>", "widthPx": 12, "heightPx": 8, "depthPx": 1.5}


def _exchange(mocker: MockerFixture, *lines: str) -> list[dict[str, object]]:
    streams = mocker.patch.object(_worker, "sys")
    streams.stdin.buffer = BytesIO("\n".join(lines).encode())
    stdout = streams.stdout = StringIO()
    assert _worker.main() == 0
    return [json.loads(line) for line in stdout.getvalue().splitlines()]


def _run(
    mocker: MockerFixture, *lines: str, **result_overrides: object
) -> list[dict[str, object]]:
    mocker.patch.object(_worker, "_ensure_runtime")
    state = mocker.patch.object(_worker, "_STATE")
    promise = state.typeset_function.return_value
    promise.get.return_value = {**_RESULT, **result_overrides}

    return _exchange(mocker, *lines)


def test_worker_reuses_runtime_updates_budget_and_closes_at_eof(
    mocker: MockerFixture, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = tmp_path / "bundle.js"
    bundle.write_text("// test bundle", encoding="utf-8")
    engine = mocker.Mock()
    runtime = engine.MiniRacer.return_value
    typeset = runtime.eval.return_value
    typeset.return_value.get.return_value = _RESULT
    monkeypatch.setitem(sys.modules, "py_mini_racer", engine)
    mocker.patch.object(_worker.metadata, "version", return_value="0.14.1")
    mocker.patch.object(_worker, "_STATE", _worker._RuntimeState())
    request = {**_REQUEST, "bundle_path": str(bundle)}

    replies = _exchange(
        mocker, json.dumps(request), json.dumps({**request, "memory_limit_bytes": 2048})
    )

    assert [reply["ok"] for reply in replies] == [True, True]
    engine.MiniRacer.assert_called_once()
    assert runtime.set_hard_memory_limit.call_args_list == [
        mocker.call(1024),
        mocker.call(2048),
    ]
    runtime.close.assert_called_once()


def test_worker_reports_missing_optional_runtime(mocker: MockerFixture) -> None:
    mocker.patch.object(_worker, "_STATE", _worker._RuntimeState())
    mocker.patch.object(
        _worker.metadata, "version", side_effect=_worker.metadata.PackageNotFoundError
    )
    (reply,) = _exchange(mocker, json.dumps(_REQUEST))
    assert reply["kind"] == "unavailable"
    assert "mini-racer" in str(reply["message"])


def test_worker_guard_allows_loopback_and_denies_external_io(
    mocker: MockerFixture,
) -> None:
    # Capture the hook without registering a permanent process-wide hook in pytest.
    streams = mocker.patch.object(_worker, "sys")
    mocker.patch.object(_worker, "_GUARD_STATE", _worker._GuardState())
    _worker.install_worker_guard()
    _worker.install_worker_guard()
    streams.addaudithook.assert_called_once()
    audit = streams.addaudithook.call_args.args[0]
    sock = SimpleNamespace(family=socket.AF_INET)
    audit("socket.bind", (sock, ("127.0.0.1", 0)))
    with pytest.raises(RuntimeError, match=r"socket\.connect"):
        audit("socket.connect", (sock, ("192.0.2.1", 443)))
    with pytest.raises(RuntimeError, match=r"socket\.getaddrinfo"):
        audit("socket.getaddrinfo", ("example.invalid", 443))
    with pytest.raises(RuntimeError, match=r"subprocess\.Popen"):
        audit("subprocess.Popen", ())


def test_typeset_then_close_stops_reading(mocker: MockerFixture) -> None:
    responses = _run(mocker, json.dumps(_REQUEST), '{"op":"close"}', "ignored")
    assert responses == [
        {
            "ok": True,
            "result": {
                "svg": "<svg/>",
                "width_px": 12,
                "height_px": 8,
                "depth_px": 1.5,
            },
        },
        {"ok": True, "result": {"closed": True}},
    ]


@pytest.mark.parametrize(
    "line",
    [
        "not json",
        "[]",
        '{"op":"unknown"}',
        json.dumps({**_REQUEST, "tex": None}),
        json.dumps({**_REQUEST, "color": 42}),
        json.dumps({**_REQUEST, "display": "false"}),
        json.dumps({**_REQUEST, "timeout_sec": 0}),
        json.dumps({**_REQUEST, "max_svg_bytes": True}),
        json.dumps({**_REQUEST, "extensions": ["unknown"]}),
    ],
)
def test_bad_request_allows_close(mocker: MockerFixture, line: str) -> None:
    error, closed = _run(mocker, line, '{"op":"close"}')
    assert error["ok"] is False
    assert error["kind"] == "runtime"
    assert error["message"]
    assert closed == {"ok": True, "result": {"closed": True}}


@pytest.mark.parametrize(
    ("overrides", "kind", "detail"),
    [
        ({"svg": None}, "runtime", "SVG"),
        ({"widthPx": 0}, "runtime", "width_px"),
        ({"depthPx": float("nan")}, "runtime", "depth_px"),
        ({"heightPx": 1e40}, "limit", "height_px"),
        ({"svg": "é" * 65}, "limit", "byte budget"),
    ],
)
def test_invalid_typeset_output(
    mocker: MockerFixture,
    overrides: dict[str, object],
    kind: str,
    detail: str,
) -> None:
    (error,) = _run(mocker, json.dumps(_REQUEST), **overrides)
    assert error["ok"] is False
    assert error["kind"] == kind
    assert detail in str(error["message"])
