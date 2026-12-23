from __future__ import annotations

from collections.abc import Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor
from importlib.util import find_spec
from itertools import repeat
import json
from pathlib import Path
import subprocess
import sys
from threading import Event
from time import monotonic, sleep
from typing import Callable

import pytest
from pytest_mock import MockerFixture

from takumi_py.math._process import ProcessRuntime
from takumi_py.math.errors import (
    MathLimitError,
    MathRuntimeError,
    MathRuntimeUnavailableError,
    MathSyntaxError,
)


def request(
    runtime: ProcessRuntime, tex: str, timeout: float = 2.0
) -> Mapping[str, object]:
    return runtime.typeset(
        tex,
        display=False,
        font_size_px=20,
        ex_ratio=0.5,
        color=None,
        extensions=(),
        timeout_sec=timeout,
        memory_limit_bytes=128 * 1024 * 1024,
        max_svg_bytes=1024,
    )


class FaultyRuntime(ProcessRuntime):
    def __init__(self, worker_dir: Path, mocker: MockerFixture) -> None:
        super().__init__("unused")
        self.worker_dir = worker_dir
        self.start_gate: Event | None = None
        self.ready_gate: Event | None = None
        self.start_entered = Event()
        self.ready_entered = Event()
        self.spawned: list[subprocess.Popen[bytes]] = []
        self.start_spy = mocker.patch.object(
            self, "_start", side_effect=self.start_worker
        )

    def start_worker(self) -> subprocess.Popen[bytes]:
        self.start_entered.set()
        if self.start_gate is not None and not self.start_gate.wait(timeout=5):
            raise TimeoutError("test start gate was not released")
        process = subprocess.Popen(
            [sys.executable, "-I", "-u", "faulty_worker.py"],
            cwd=self.worker_dir,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        self.spawned.append(process)
        self.ready_entered.set()
        if self.ready_gate is not None and not self.ready_gate.wait(timeout=5):
            raise TimeoutError("test ready gate was not released")
        return process

    def wait_for_reclamation(self) -> None:
        _wait_until(lambda: bool(self.spawned), timeout=2)
        late_process = self.spawned[0]
        _wait_until(lambda: late_process.poll() is not None, timeout=2)


@pytest.fixture
def runtime(tmp_path: Path, mocker: MockerFixture) -> Iterator[FaultyRuntime]:
    # Reuse the real process/pipe transport with a deliberately faulty worker.
    worker = tmp_path / "faulty_worker.py"
    worker.write_text(
        """
import json
import os
import sys
import time

for line in sys.stdin:
    request = json.loads(line)
    tex = request['tex']
    if tex == 'hang':
        while True:
            pass
    if tex == 'microtask':
        from py_mini_racer import MiniRacer
        context = MiniRacer()
        promise = context.eval('Promise.resolve().then(() => {while (true) {}})', timeout_sec=0.1)
        promise.get(timeout=0.1)
    if tex == 'exit':
        sys.exit(1)
    if tex == 'crash':
        os._exit(1)
    if tex == 'invalid':
        print('not-json', flush=True)
    elif tex.startswith('reply:'):
        print(tex.removeprefix('reply:'), flush=True)
    elif tex == 'large':
        print('x' * 100000, flush=True)
    elif tex == 'syntax':
        print(json.dumps({'ok': False, 'kind': 'syntax', 'message': 'bad TeX'}), flush=True)
    else:
        print(json.dumps({'ok': True, 'result': {
            'svg': '<svg/>', 'width_px': 20, 'height_px': 10, 'depth_px': 2,
            'pid': os.getpid(),
        }}), flush=True)
""",
        encoding="utf-8",
    )

    instance = FaultyRuntime(tmp_path, mocker)
    yield instance
    instance.close()


def test_worker_is_reused_only_after_success(runtime: ProcessRuntime) -> None:
    first = request(runtime, "ok")
    second = request(runtime, "ok")
    assert first["pid"] == second["pid"]


@pytest.mark.parametrize("fault", ["exit", "crash", "invalid", "large", "syntax"])
def test_worker_failure_discards_process(runtime: ProcessRuntime, fault: str) -> None:
    first = request(runtime, "ok")
    error = MathSyntaxError if fault == "syntax" else MathRuntimeError
    with pytest.raises(error):
        request(runtime, fault)
    assert request(runtime, "ok")["pid"] != first["pid"]


@pytest.mark.parametrize(
    ("reply", "detail"),
    [
        ({"ok": 1}, "invalid response"),
        ({"ok": False, "kind": "unknown", "message": "oops"}, "invalid error"),
        ({"ok": True, "result": {"svg": 42}}, "invalid formula"),
        (
            {"ok": True, "result": {"svg": "<svg/>", "width_px": True}},
            "invalid geometry",
        ),
    ],
)
def test_transport_rejects_malformed_worker_replies(
    runtime: ProcessRuntime, reply: dict[str, object], detail: str
) -> None:
    with pytest.raises(MathRuntimeError, match=detail):
        request(runtime, "reply:" + json.dumps(reply))


def test_transport_enforces_svg_bytes_independently_of_worker(
    runtime: ProcessRuntime,
) -> None:
    reply = {"ok": True, "result": {"svg": "é" * 513}}
    with pytest.raises(MathLimitError, match="byte budget"):
        request(runtime, "reply:" + json.dumps(reply))


def test_failed_launch_can_be_retried(tmp_path: Path) -> None:
    runtime = ProcessRuntime("unused", executable=str(tmp_path / "missing-python"))
    try:
        for _ in range(2):
            with pytest.raises(MathRuntimeUnavailableError) as caught:
                request(runtime, "ok")
            assert isinstance(caught.value.__cause__, OSError)
    finally:
        runtime.close()


def test_worker_cpu_timeout_is_hard_and_recoverable(runtime: ProcessRuntime) -> None:
    request(runtime, "ok")
    started = monotonic()
    with pytest.raises(MathLimitError, match="deadline"):
        request(runtime, "hang", timeout=0.1)
    assert monotonic() - started < 2
    assert request(runtime, "ok")["width_px"] == 20


@pytest.mark.skipif(
    find_spec("py_mini_racer") is None, reason="math extra not installed"
)
def test_worker_recovers_from_runaway_javascript_microtask(
    runtime: ProcessRuntime,
) -> None:
    request(runtime, "ok")
    started = monotonic()
    with pytest.raises(MathLimitError, match="deadline"):
        request(runtime, "microtask", timeout=0.75)
    assert monotonic() - started < 3
    assert request(runtime, "ok")["width_px"] == 20


def test_close_interrupts_inflight_worker(runtime: ProcessRuntime) -> None:
    request(runtime, "ok")
    ready = Event()
    original_start = runtime._process

    def call() -> None:
        ready.set()
        request(runtime, "hang", timeout=10)

    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(call)
        assert ready.wait(timeout=1)
        started = monotonic()
        runtime.close()
        with pytest.raises(MathRuntimeError):
            result.result(timeout=2)
        assert monotonic() - started < 2
    assert original_start is not None and original_start.poll() is not None
    runtime.close()
    with pytest.raises(MathRuntimeError, match="closed"):
        request(runtime, "ok")


def test_queued_timeout_does_not_cancel_active_request(runtime: FaultyRuntime) -> None:
    gate = runtime.start_gate = Event()
    with ThreadPoolExecutor(max_workers=1) as pool:
        active = pool.submit(request, runtime, "ok", 5)
        try:
            assert runtime.start_entered.wait(timeout=2)
            with pytest.raises(MathLimitError, match="waiting for another call"):
                request(runtime, "ok", timeout=0.05)
        finally:
            gate.set()
        first = active.result(timeout=5)
    assert request(runtime, "ok")["pid"] == first["pid"]


def test_deadlines_share_and_cancel_one_delayed_start_attempt(
    runtime: FaultyRuntime,
) -> None:
    runtime.start_gate = Event()
    try:
        for _ in range(2):
            started = monotonic()
            with pytest.raises(MathLimitError, match=r"deadline|being cancelled"):
                request(runtime, "ok", timeout=0.1)
            assert monotonic() - started < 1

        assert runtime.start_entered.wait(timeout=1)
        assert runtime.start_spy.call_count == 1

        runtime.start_gate.set()
        _assert_start_recovers(runtime)
    finally:
        runtime.start_gate.set()


def _assert_start_recovers(runtime: FaultyRuntime) -> None:
    runtime.wait_for_reclamation()
    _wait_until(lambda: runtime._starting is None, timeout=2)
    assert request(runtime, "ok")["width_px"] == 20
    assert runtime.start_spy.call_count == 2


def test_close_interrupts_delayed_start_and_reclaims_the_late_process(
    runtime: FaultyRuntime,
) -> None:
    runtime.start_gate = Event()
    _close_during_start(runtime, runtime.start_entered, runtime.start_gate)


def test_close_during_ready_start_reclaims_the_unaccepted_process(
    runtime: FaultyRuntime,
) -> None:
    runtime.ready_gate = Event()
    _close_during_start(runtime, runtime.ready_entered, runtime.ready_gate)


def _close_during_start(runtime: FaultyRuntime, entered: Event, gate: Event) -> None:
    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(request, runtime, "ok", 10)
        assert entered.wait(timeout=1)
        started = monotonic()
        runtime.close()
        with pytest.raises(MathRuntimeError, match="closed"):
            result.result(timeout=2)
        assert monotonic() - started < 2

        gate.set()
        runtime.wait_for_reclamation()


def test_keyboard_interrupt_abandons_a_pending_start(
    runtime: FaultyRuntime,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from takumi_py.math import _process

    runtime.start_gate = Event()
    original_wait = _process._StartAttempt.wait

    def interrupt(_attempt: object, _deadline: float) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(_process._StartAttempt, "wait", interrupt)
    try:
        with pytest.raises(KeyboardInterrupt):
            request(runtime, "ok", timeout=2)
        assert runtime.start_entered.wait(timeout=1)
        assert runtime._starting is not None

        monkeypatch.setattr(_process._StartAttempt, "wait", original_wait)
        with pytest.raises(MathLimitError, match="being cancelled"):
            request(runtime, "ok", timeout=2)
        assert runtime.start_spy.call_count == 1

        runtime.start_gate.set()
        _assert_start_recovers(runtime)
    finally:
        runtime.start_gate.set()


def test_abandon_start_cannot_leave_a_finished_attempt_as_a_tombstone(
    runtime: ProcessRuntime,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from takumi_py.math import _process

    attempt = _process._StartAttempt()
    runtime._starting = attempt
    original_cancel = attempt.cancel

    def cancel_then_finish_launch() -> subprocess.Popen[bytes] | None:
        result = original_cancel()
        attempt.finish_launch()
        return result

    monkeypatch.setattr(attempt, "cancel", cancel_then_finish_launch)

    assert runtime._abandon_start(attempt) is None
    assert runtime._starting is None


@pytest.mark.parametrize(
    ("platform", "preload", "expected_preload"),
    [
        pytest.param(
            "linux",
            "/lib/libgcompat.so.0",
            "/lib/libgcompat.so.0",
            id="linux-gcompat",
        ),
        pytest.param("linux", "/opt/libgcompat.so.0", None, id="linux-other-path"),
        pytest.param(
            "linux",
            "/lib/libgcompat.so.0:/tmp/libother.so.0 /tmp/libspace.so.0",
            None,
            id="linux-list-or-space",
        ),
        pytest.param("linux", "libgcompat.so.0", None, id="linux-relative"),
        pytest.param(
            "darwin",
            "/lib/libgcompat.so.0",
            None,
            id="darwin-gcompat-path",
        ),
        pytest.param(
            "win32",
            "/lib/libgcompat.so.0",
            None,
            id="windows-gcompat-path",
        ),
        pytest.param("linux", None, None, id="linux-absent"),
    ],
)
def test_start_scrubs_process_environment_except_linux_gcompat(
    monkeypatch: pytest.MonkeyPatch,
    mocker: MockerFixture,
    platform: str,
    preload: str | None,
    expected_preload: str | None,
) -> None:
    from takumi_py.math import _process

    if preload is None:
        monkeypatch.delenv("LD_PRELOAD", raising=False)
    else:
        monkeypatch.setenv("LD_PRELOAD", preload)
    for name in (
        "DYLD_INSERT_LIBRARIES",
        "PYTHONHOME",
        "PYTHONPATH",
        "PYTHONSTARTUP",
        "PYTHONINSPECT",
    ):
        monkeypatch.setenv(name, f"unsafe-{name.lower()}")
    monkeypatch.setenv("TAKUMI_MATH_ORDINARY_ENV", "inherited")
    monkeypatch.setattr(_process.sys, "platform", platform)
    popen = mocker.patch.object(_process.subprocess, "Popen")

    ProcessRuntime("unused")._start()

    popen.assert_called_once()
    environment = popen.call_args.kwargs["env"]
    assert isinstance(environment, dict)
    if expected_preload is None:
        assert "LD_PRELOAD" not in environment
    else:
        assert environment["LD_PRELOAD"] == expected_preload
    for name in (
        "DYLD_INSERT_LIBRARIES",
        "PYTHONHOME",
        "PYTHONPATH",
        "PYTHONSTARTUP",
        "PYTHONINSPECT",
    ):
        assert name not in environment
    assert environment["TAKUMI_MATH_ORDINARY_ENV"] == "inherited"


def test_stopping_a_process_is_idempotent_under_concurrency() -> None:
    from takumi_py.math._process import _stop

    process = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(10)"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(_stop, repeat(process, 4)))

    assert process.poll() is not None
    assert process.stdin is not None and process.stdin.closed
    assert process.stdout is not None and process.stdout.closed


def test_null_promise_reason_uses_the_runtime_memory_marker() -> None:
    pytest.importorskip("py_mini_racer")
    from py_mini_racer import JSPromiseError

    from takumi_py.math import _worker

    class MemoryLimitedRuntime:
        @staticmethod
        def was_hard_memory_limit_reached() -> bool:
            return True

    failure = _worker._classify_runtime_error(
        JSPromiseError(None),
        MemoryLimitedRuntime(),
    )

    assert failure.kind == "limit"
    assert failure.args == ("JavaScript memory limit reached",)


def test_geometry_limit_error_is_not_misclassified_as_syntax() -> None:
    pytest.importorskip("py_mini_racer")
    from py_mini_racer import JSPromiseError

    from takumi_py.math import _worker

    failure = _worker._classify_runtime_error(
        JSPromiseError("GeometryLimit: height exceeds the finite f32 range")
    )

    assert failure.kind == "limit"


def _wait_until(predicate: Callable[[], bool], *, timeout: float) -> None:
    deadline = monotonic() + timeout
    while monotonic() < deadline:
        if predicate():
            return
        sleep(0.01)
    raise AssertionError("condition was not satisfied before the test deadline")
